"""Montaje de la base de datos y carga de la telemetría (fase 8).

Crea la base en SQL Server, ejecuta los tres scripts de `sql/`, carga las
1,5 millones de lecturas del CSV en `Telemetria_MES` y da de alta en
`Modelos` los dos modelos guardados en `artifacts/models/`. Todo es
regenerable: la fuente de verdad son el CSV y el código, nunca la base.

Uso, desde la raíz del proyecto:

    python -m src.data.ingest_sql

`leer_telemetria()` hace el camino inverso, para la reproducción de
junio-julio (`src/models/replay.py`) y la API.

Las fichas del asistente se cargan después con `python -m src.rag.to_sql`.
Van aparte porque, en Windows, el asistente tiene que importarse antes que
pandas (ver `src/rag/__init__.py`).

El servidor y el driver ODBC se leen de `src/config.py`, porque cambian
entre los dos portátiles del autor. La conexión usa la autenticación de
Windows: no hay contraseñas que guardar.
"""

from __future__ import annotations

import json
import re
import time
from contextlib import closing
from datetime import datetime

import numpy as np
import pandas as pd
import pyodbc

from src.config import (
    ANALOG_COLS,
    DB_DRIVER,
    DB_NAME,
    DB_SERVER,
    DIGITAL_COLS,
    EQUIPO_CODIGO,
    MODELS_DIR,
    PROJECT_ROOT,
    SQL_DIR,
    SUPERVISED_MODEL_FILE,
    TIMESTAMP_COL,
)
from src.data.loader import load_data, mask_digital_dropouts
from src.models.registry import load_model

SCRIPTS = ("01_schema.sql", "02_datos_maestros.sql", "03_vistas.sql")

# Filas por lote de inserción: cada lote se confirma por separado.
FILAS_POR_LOTE = 50_000

# El modelo supervisado de referencia es el detector del sistema; el
# Isolation Forest se guarda para comparar, pero no da alarmas
# (notebooks/04_isolation_forest.ipynb).
MODELO_ACTIVO = SUPERVISED_MODEL_FILE


def conectar(base: str = DB_NAME, autocommit: bool = False) -> pyodbc.Connection:
    """Conexión a SQL Server con la autenticación de Windows.

    `TrustServerCertificate`: la instancia local usa un certificado propio, y
    el driver ODBC 18 cifra la conexión por defecto y lo rechazaría. Solo es
    aceptable porque el servidor es el propio portátil.
    """
    return pyodbc.connect(
        f"DRIVER={{{DB_DRIVER}}};SERVER={DB_SERVER};DATABASE={base};"
        "Trusted_Connection=yes;TrustServerCertificate=yes;",
        autocommit=autocommit,
    )


def crear_base() -> None:
    """Crea la base si no existe. Sus ficheros van a la carpeta de SQL Server, fuera de OneDrive."""
    with closing(conectar("master", autocommit=True)) as con:
        con.execute(f"IF DB_ID(N'{DB_NAME}') IS NULL CREATE DATABASE {DB_NAME}")


def _sin_comentarios(lote: str) -> str:
    return re.sub(r"/\*.*?\*/|--[^\n]*", "", lote, flags=re.DOTALL).strip()


def ejecutar_script(con: pyodbc.Connection, ruta) -> int:
    """Ejecuta un script de `sql/` lote a lote: `GO` los separa, como en `sqlcmd` o SSMS.

    Returns:
        Número de lotes ejecutados.
    """
    lotes = re.split(r"^\s*GO\s*$", ruta.read_text(encoding="utf-8"), flags=re.MULTILINE | re.IGNORECASE)
    ejecutados = 0
    for lote in lotes:
        if not _sin_comentarios(lote):
            continue
        cursor = con.cursor()
        cursor.execute(lote)
        while cursor.nextset():  # recorre todos los resultados, para que salga cualquier error
            pass
        ejecutados += 1
    return ejecutados


def montar_esquema() -> None:
    """Crea la base y ejecuta los tres scripts. Borra y recrea las tablas: la telemetría hay que volver a cargarla."""
    crear_base()
    with closing(conectar(autocommit=True)) as con:
        for nombre in SCRIPTS:
            print(f"   {nombre}: {ejecutar_script(con, SQL_DIR / nombre)} lotes")


def id_equipo(con: pyodbc.Connection) -> int:
    equipo = con.execute("SELECT equipo_id FROM dbo.Equipos WHERE codigo = ?", EQUIPO_CODIGO).fetchval()
    if equipo is None:
        raise RuntimeError(f"Falta el equipo {EQUIPO_CODIGO}: ejecutar antes sql/02_datos_maestros.sql")
    return equipo


def cargar_telemetria(con: pyodbc.Connection, datos: pd.DataFrame | None = None) -> int:
    """Carga el CSV en `Telemetria_MES`, sustituyendo lo que hubiera del equipo.

    Las caídas del bloque digital (las ocho digitales a 0 a la vez) se cargan
    como nulas, con `mask_digital_dropouts()`: no son un estado del compresor,
    y así las vistas no las cuentan como «en vacío».

    Returns:
        Filas cargadas.
    """
    datos = mask_digital_dropouts(load_data() if datos is None else datos)
    equipo = id_equipo(con)
    con.execute("DELETE FROM dbo.Telemetria_MES WHERE equipo_id = ?", equipo)
    con.commit()

    n = len(datos)
    columnas = [[equipo] * n, list(pd.DatetimeIndex(datos[TIMESTAMP_COL]).to_pydatetime())]
    columnas += [datos[c].round(4).tolist() for c in ANALOG_COLS]
    columnas += [[None if np.isnan(v) else int(v) for v in datos[c]] for c in DIGITAL_COLS]
    filas = list(zip(*columnas))

    nombres = ["equipo_id", "fecha_hora"] + ANALOG_COLS + DIGITAL_COLS
    sql = (f"INSERT INTO dbo.Telemetria_MES ({', '.join(nombres)}) "
           f"VALUES ({', '.join('?' * len(nombres))})")
    cursor = con.cursor()
    cursor.fast_executemany = True
    # Tipos fijados de antemano: si la primera fila de un lote trae una
    # digital nula, pyodbc no puede deducir su tipo.
    cursor.setinputsizes([(pyodbc.SQL_INTEGER, 0, 0), (pyodbc.SQL_TYPE_TIMESTAMP, 19, 0)]
                         + [(pyodbc.SQL_DOUBLE, 0, 0)] * len(ANALOG_COLS)
                         + [(pyodbc.SQL_BIT, 0, 0)] * len(DIGITAL_COLS))
    for inicio in range(0, n, FILAS_POR_LOTE):
        cursor.executemany(sql, filas[inicio:inicio + FILAS_POR_LOTE])
        con.commit()
    return n


def leer_telemetria(con: pyodbc.Connection, hasta=None) -> pd.DataFrame:
    """Lee la telemetría del equipo desde `Telemetria_MES`, con el formato de `load_data()`.

    Es el camino inverso de `cargar_telemetria`: devuelve las columnas del
    CSV (`timestamp` y las 15 señales), para que el resto del código no
    dependa de dónde vienen los datos. Dos diferencias: las analógicas
    vuelven redondeadas a cuatro decimales, como se guardan, y las caídas
    del bloque digital vuelven ya como nulas.

    Args:
        con: conexión a la base.
        hasta: si se indica, solo las lecturas anteriores a ese instante.

    Returns:
        DataFrame ordenado por timestamp.
    """
    analogicas = ", ".join(f"CAST({c} AS FLOAT) AS {c}" for c in ANALOG_COLS)
    sql = (f"SELECT fecha_hora, {analogicas}, {', '.join(DIGITAL_COLS)} "
           "FROM dbo.Telemetria_MES WHERE equipo_id = ?")
    parametros = [id_equipo(con)]
    if hasta is not None:
        sql += " AND fecha_hora < ?"
        parametros.append(pd.Timestamp(hasta).to_pydatetime())
    filas = con.execute(sql + " ORDER BY fecha_hora", *parametros).fetchall()

    datos = pd.DataFrame.from_records([tuple(f) for f in filas],
                                      columns=[TIMESTAMP_COL] + ANALOG_COLS + DIGITAL_COLS)
    datos[TIMESTAMP_COL] = pd.to_datetime(datos[TIMESTAMP_COL])
    datos[DIGITAL_COLS] = datos[DIGITAL_COLS].astype(float)  # BIT nulo -> NaN
    return datos


def registrar_modelo(con: pyodbc.Connection, ruta, activo: bool = False) -> None:
    """Da de alta un modelo guardado en `Modelos`, con los metadatos de su `.joblib`.

    Si ya existe (mismo nombre y versión), actualiza sus datos: no se borra,
    porque puede tener predicciones asociadas.
    """
    guardado = load_model(ruta)
    meta = guardado["metadatos"]
    campos_propios = set(meta) - {"nombre", "version", "tipo_modelo", "algoritmo", "fecha_entrenamiento",
                                  "split_tipo", "split_fecha_corte", "etiqueta", "periodo_entrenamiento",
                                  "politica_alarma", "metricas"}
    # Las notas propias de cada tipo de modelo (p. ej. cómo se calcula la
    # puntuación del Isolation Forest) viajan con las métricas.
    metricas = {**meta["metricas"], **{k: meta[k] for k in sorted(campos_propios)}}
    valores = {
        "tipo_modelo": meta["tipo_modelo"],
        "algoritmo": meta["algoritmo"],
        "fecha_entrenamiento": datetime.fromisoformat(meta["fecha_entrenamiento"]),
        "split_tipo": meta["split_tipo"],
        "split_fecha_corte": datetime.fromisoformat(meta["split_fecha_corte"]),
        "etiqueta": meta["etiqueta"],
        "periodo_inicio": datetime.fromisoformat(meta["periodo_entrenamiento"][0]),
        "periodo_fin": datetime.fromisoformat(meta["periodo_entrenamiento"][1]),
        "umbral": float(guardado["umbral"]),
        "alarma_hueco_min": meta["politica_alarma"]["merge_gap_minutes"],
        "alarma_duracion_min": meta["politica_alarma"]["min_duration_minutes"],
        "variables": json.dumps(guardado["variables"], ensure_ascii=False),
        "metricas": json.dumps(metricas, ensure_ascii=False, default=float),
        "ruta_artefacto": ruta.relative_to(PROJECT_ROOT).as_posix(),
        "activo": int(activo),
    }
    existente = con.execute("SELECT modelo_id FROM dbo.Modelos WHERE nombre = ? AND version = ?",
                            meta["nombre"], meta["version"]).fetchval()
    if existente is None:
        columnas = ["nombre", "version", *valores]
        con.execute(f"INSERT INTO dbo.Modelos ({', '.join(columnas)}) VALUES ({', '.join('?' * len(columnas))})",
                    meta["nombre"], meta["version"], *valores.values())
    else:
        asignaciones = ", ".join(f"{c} = ?" for c in valores)
        con.execute(f"UPDATE dbo.Modelos SET {asignaciones} WHERE modelo_id = ?", *valores.values(), existente)
    con.commit()


def registrar_modelos(con: pyodbc.Connection) -> list:
    """Da de alta todos los modelos de `artifacts/models/`; solo el supervisado de referencia queda activo."""
    rutas = sorted(MODELS_DIR.glob("*.joblib"))
    for ruta in rutas:
        registrar_modelo(con, ruta, activo=(ruta.name == MODELO_ACTIVO))
    return [r.name for r in rutas]


if __name__ == "__main__":
    t0 = time.time()
    print(f"Servidor {DB_SERVER}, base {DB_NAME}, driver «{DB_DRIVER}»")
    print("1. Esquema, datos maestros y vistas")
    montar_esquema()
    with closing(conectar()) as con:
        print("2. Telemetría")
        print(f"   {cargar_telemetria(con):,} filas en {time.time() - t0:.0f} s")
        print("3. Modelos")
        for nombre in registrar_modelos(con):
            print(f"   {nombre}")
    print(f"Hecho en {time.time() - t0:.0f} s. Siguiente: python -m src.rag.to_sql (las fichas del asistente)")
