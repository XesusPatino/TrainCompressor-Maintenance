"""Reproducción de junio-julio de 2020 sobre la base de datos (fase 9, bloque 1).

Los datos de MetroPT-3 son de 2020, así que el sistema no puede enseñarse en
tiempo real: se enseña reproduciéndolos. Este módulo hace el trabajo del
sistema en ese periodo y lo deja trazado en la base, que es lo que se
defiende como sistema MES:

1. Lee la telemetría de `Telemetria_MES`, no del CSV.
2. Calcula las variables con `build_feature_table()`, igual que al entrenar.
3. Pasa cada minuto por el modelo activo de la tabla `Modelos` (el
   supervisado de referencia, `SUPERVISED_MODEL_FILE`; XGBoost desde el
   13/10/2026) y guarda la predicción en `Predicciones_ML`.
4. En los minutos que pasan el umbral, guarda en `Explicaciones_SHAP` los
   motivos por señal física, con el criterio de `notebooks/05_shap.ipynb`.
5. Evalúa el resultado por episodio, que tiene que ser el del notebook 03.

Se calcula todo de una vez, no minuto a minuto: las variables solo miran
hacia atrás (`src/data/features.py`), así que cada minuto sale igual que
habría salido en directo. La sensación de «en directo» la pone el dashboard,
que avanza un reloj simulado sobre lo ya guardado.

`clase_predicha` es la decisión de cada minuto (probabilidad >= umbral). Una
alarma es otra cosa: la política común de 60 y 15 minutos aplicada sobre esas
decisiones (`supervised.to_alarms()`). No se guarda aparte: se deduce de las
predicciones. Las respuestas del asistente tampoco se guardan, porque
dependen del minuto que se mire: se piden a la API.

Uso, desde la raíz del proyecto, en PowerShell o en un terminal normal:

    python -m src.models.replay
"""

from __future__ import annotations

import os
import time
from contextlib import closing

import pandas as pd
import pyodbc

from src.config import (
    EXPERT_COVERAGE,
    EXPERT_FAILURE_WINDOWS,
    PROJECT_ROOT,
    SUPERVISED_SPLIT_DATE,
    TARGET_COL,
    TIMESTAMP_COL,
)
from src.data.features import build_feature_table
from src.data.ingest_sql import conectar, id_equipo, leer_telemetria
from src.data.loader import label_failures
from src.models.registry import load_model
from src.models.supervised import evaluate_test, summary_row
from src.xai.explain import supervised_shap, top_contributions

# Periodo reproducido: la evaluación del modelo, [1 de junio, 1 de agosto).
PERIODO = (SUPERVISED_SPLIT_DATE, EXPERT_COVERAGE[1])


def modelo_activo(con: pyodbc.Connection) -> tuple[int, dict]:
    """El modelo supervisado marcado como activo en `Modelos`, cargado de su `.joblib`.

    Returns:
        (modelo_id, diccionario de `registry.load_model`).
    """
    filas = con.execute("SELECT modelo_id, ruta_artefacto FROM dbo.Modelos "
                        "WHERE activo = 1 AND tipo_modelo = 'supervisado'").fetchall()
    if len(filas) != 1:
        raise RuntimeError(f"Tiene que haber un modelo supervisado activo en Modelos, y hay {len(filas)}")
    modelo_id, ruta = filas[0]
    return modelo_id, load_model(PROJECT_ROOT / ruta)


def tabla_del_periodo(con: pyodbc.Connection, inicio=PERIODO[0], fin=PERIODO[1],
                      etiqueta=None, datos: pd.DataFrame | None = None) -> pd.DataFrame:
    """Variables a un minuto del periodo, calculadas desde la base.

    Se lee toda la telemetría anterior a `fin`, no solo la del periodo: la
    referencia de siete días y las ventanas de hasta seis horas necesitan la
    historia previa, y así cada minuto sale como al entrenar.

    Args:
        etiqueta: ventanas de avería con las que etiquetar cada lectura, como
            en `supervised.build_dataset()`. Solo sirve para evaluar
            (`evaluar`): la predicción no la usa, porque ninguna columna
            `failure` puede ser variable del modelo (`feature_columns`).
        datos: la telemetría ya leída de la base, si se tiene (la API la
            necesita también para localizar los tramos congelados); si no,
            se lee aquí.
    """
    if datos is None:
        datos = leer_telemetria(con, hasta=fin)
    if etiqueta is not None:
        datos = label_failures(datos, etiqueta)
    tabla = build_feature_table(datos)
    ts = tabla[TIMESTAMP_COL]
    return tabla[(ts >= pd.Timestamp(inicio)) & (ts < pd.Timestamp(fin))].reset_index(drop=True)


def predecir(tabla: pd.DataFrame, guardado: dict) -> pd.DataFrame:
    """Probabilidad de avería y decisión de cada minuto, con el umbral del modelo."""
    proba = guardado["modelo"].predict_proba(tabla[guardado["variables"]])[:, 1]
    return pd.DataFrame({
        TIMESTAMP_COL: tabla[TIMESTAMP_COL],
        "probabilidad": proba,
        "clase": proba >= guardado["umbral"],
    })


def explicar(tabla: pd.DataFrame, guardado: dict, predicciones: pd.DataFrame) -> pd.DataFrame:
    """Motivos SHAP de cada minuto que pasa el umbral, por señal física.

    El criterio es el de la explicación de una alarma (`top_contributions`):
    hasta tres grupos físicos que empujan hacia la alarma, cada uno con al
    menos el 10 % del empuje, con su variable principal y su valor.

    Returns:
        Una fila por minuto y motivo, con las columnas de `Explicaciones_SHAP`.
    """
    X = tabla.loc[predicciones["clase"].to_numpy(), guardado["variables"]]
    if X.empty:
        return pd.DataFrame()
    shap_df, _ = supervised_shap(guardado["modelo"], X)
    motivos = []
    for i in X.index:
        m = top_contributions(shap_df.loc[i], X.loc[i])
        m.insert(0, TIMESTAMP_COL, tabla.at[i, TIMESTAMP_COL])
        motivos.append(m)
    return pd.concat(motivos, ignore_index=True)


def guardar(con: pyodbc.Connection, modelo_id: int, umbral: float, predicciones: pd.DataFrame,
            explicaciones: pd.DataFrame, inicio=PERIODO[0], fin=PERIODO[1]) -> None:
    """Sustituye en la base las predicciones del periodo y sus explicaciones.

    Borra antes las de ese modelo en el periodo, así que se puede repetir.
    Las explicaciones se borran en cascada con sus predicciones. Todo va en
    una transacción: o se guarda entero o no se guarda nada.

    Las decisiones del operario (`Historico_Incidencias`, desde el
    dashboard) apuntan a la predicción del primer minuto de su alarma. Se
    desenganchan antes de borrar y se vuelven a enganchar al final, por la
    fecha de inicio: la decisión no se pierde al repetir la reproducción.
    """
    equipo = id_equipo(con)
    periodo = [pd.Timestamp(inicio).to_pydatetime(), pd.Timestamp(fin).to_pydatetime()]
    filtro = "equipo_id = ? AND modelo_id = ? AND timestamp_dato >= ? AND timestamp_dato < ?"
    con.execute(f"UPDATE dbo.Historico_Incidencias SET prediccion_id = NULL WHERE prediccion_id IN "
                f"(SELECT prediccion_id FROM dbo.Predicciones_ML WHERE {filtro})",
                equipo, modelo_id, *periodo)
    con.execute(f"DELETE FROM dbo.Predicciones_ML WHERE {filtro}", equipo, modelo_id, *periodo)

    cursor = con.cursor()
    cursor.fast_executemany = True
    cursor.setinputsizes([(pyodbc.SQL_INTEGER, 0, 0), (pyodbc.SQL_INTEGER, 0, 0),
                          (pyodbc.SQL_TYPE_TIMESTAMP, 19, 0), (pyodbc.SQL_BIT, 0, 0),
                          (pyodbc.SQL_DOUBLE, 0, 0), (pyodbc.SQL_DOUBLE, 0, 0)])
    filas = [(equipo, modelo_id, ts.to_pydatetime(), bool(c), round(float(p), 6), float(umbral))
             for ts, p, c in zip(predicciones[TIMESTAMP_COL], predicciones["probabilidad"],
                                 predicciones["clase"])]
    cursor.executemany("INSERT INTO dbo.Predicciones_ML (equipo_id, modelo_id, timestamp_dato, "
                       "clase_predicha, probabilidad, umbral_aplicado) VALUES (?, ?, ?, ?, ?, ?)", filas)

    if not explicaciones.empty:
        ids = {pd.Timestamp(ts): pid for ts, pid in con.execute(
            f"SELECT timestamp_dato, prediccion_id FROM dbo.Predicciones_ML "
            f"WHERE {filtro} AND clase_predicha = 1", equipo, modelo_id, *periodo).fetchall()}
        cursor = con.cursor()
        cursor.fast_executemany = True
        cursor.setinputsizes([(pyodbc.SQL_BIGINT, 0, 0), (pyodbc.SQL_WVARCHAR, 50, 0),
                              (pyodbc.SQL_WVARCHAR, 50, 0), (pyodbc.SQL_DOUBLE, 0, 0),
                              (pyodbc.SQL_DOUBLE, 0, 0), (pyodbc.SQL_DOUBLE, 0, 0),
                              (pyodbc.SQL_TINYINT, 0, 0)])
        filas = [(ids[pd.Timestamp(e[TIMESTAMP_COL])], e["grupo"], e["senal"],
                  round(float(e["valor_shap"]), 8), round(float(e["peso"]), 4),
                  round(float(e["valor_senal"]), 4), int(e["orden"]))
                 for e in explicaciones.to_dict("records")]
        cursor.executemany("INSERT INTO dbo.Explicaciones_SHAP (prediccion_id, grupo, senal, "
                           "valor_shap, peso, valor_senal, orden) VALUES (?, ?, ?, ?, ?, ?, ?)", filas)
    con.execute("UPDATE h SET prediccion_id = p.prediccion_id FROM dbo.Historico_Incidencias h "
                "JOIN dbo.Predicciones_ML p ON p.equipo_id = h.equipo_id AND p.timestamp_dato = h.fecha_inicio "
                "WHERE h.origen = N'confirmacion_operario' AND h.prediccion_id IS NULL AND p.modelo_id = ?",
                modelo_id)
    con.commit()


def evaluar(tabla: pd.DataFrame, predicciones: pd.DataFrame, umbral: float) -> dict:
    """Evaluación por episodio del periodo, con la misma función que el notebook 03.

    La tabla tiene que venir etiquetada (`tabla_del_periodo(etiqueta=...)`).
    Se etiqueta cada lectura y no cada minuto, como en el notebook: en los
    bordes de las ventanas no es lo mismo (4 minutos en junio-julio), y
    cambiaría la PR-AUC por muestra en la tercera cifra.
    """
    if TARGET_COL not in tabla.columns:
        raise ValueError("Para evaluar, la tabla tiene que venir etiquetada: tabla_del_periodo(etiqueta=...)")
    return evaluate_test(tabla, predicciones["probabilidad"].to_numpy(), umbral)


if __name__ == "__main__":
    # joblib (SHAP en paralelo) intenta contar los núcleos físicos con wmic,
    # que Windows 11 ya no trae, y avisa con una traza. Con esto no lo intenta.
    os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(max(1, (os.cpu_count() or 2) // 2)))

    t0 = time.time()
    with closing(conectar()) as con:
        modelo_id, guardado = modelo_activo(con)
        print(f"Modelo activo: {guardado['metadatos']['nombre']} (modelo_id {modelo_id}, "
              f"umbral {guardado['umbral']:.2f})")
        print(f"1. Variables desde la base, {PERIODO[0]} a {PERIODO[1]}")
        # La etiqueta del experto (de src/config.py, no de la base) viaja en
        # la tabla solo para el paso 5.
        tabla = tabla_del_periodo(con, etiqueta=EXPERT_FAILURE_WINDOWS)
        print(f"   {len(tabla):,} minutos en {time.time() - t0:.0f} s")
        print("2. Predicciones")
        predicciones = predecir(tabla, guardado)
        print(f"   {int(predicciones['clase'].sum()):,} minutos sobre el umbral")
        print("3. Motivos SHAP de esos minutos")
        explicaciones = explicar(tabla, guardado, predicciones)
        print(f"   {len(explicaciones):,} motivos en {time.time() - t0:.0f} s")
        print("4. Guardado en Predicciones_ML y Explicaciones_SHAP")
        guardar(con, modelo_id, guardado["umbral"], predicciones, explicaciones)

    print("5. Resultado por episodio (tiene que ser el del notebook 03)")
    r = evaluar(tabla, predicciones, guardado["umbral"])
    for clave, valor in summary_row(f"{guardado['metadatos']['algoritmo']}, desde la base", r).items():
        print(f"   {clave}: {valor}")
    for inicio, fin in r["alarmas"]:
        tipo = next(k for k, v in r["clases"].items() if (inicio, fin) in v)
        print(f"   alarma {inicio:%d/%m %H:%M} -> {fin:%d/%m %H:%M}  {tipo}")
    julio17 = predicciones[predicciones[TIMESTAMP_COL].dt.strftime("%m-%d") == "07-17"]
    print(f"   Máximo del 17 de julio: {julio17['probabilidad'].max():.2f}")
    print(f"Hecho en {time.time() - t0:.0f} s")
