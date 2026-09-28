"""Lo que sabe el sistema en un minuto dado: la lógica de la API (paso 10, bloque 2).

La API (`api/main.py`) solo traduce peticiones web a los métodos de
`Sistema`. Separarlos permite probar la lógica sin servidor.

Los datos son de 2020, así que el sistema se enseña con un **reloj
simulado**: cada consulta lleva un `momento`, y la respuesta usa solo lo que
el sistema sabía en ese minuto. Nunca mira datos posteriores.

- **Las predicciones y sus motivos por minuto se leen de la base**, donde los
  dejó la reproducción (`src/models/replay.py`). En un sistema real, ese
  mismo código correría cada minuto sobre la lectura nueva: cambia cuándo se
  ejecuta, no cómo.
- **Una alarma** es la política común de 60 y 15 minutos aplicada a las
  decisiones guardadas hasta ese momento (`clase_predicha`). Se confirma a
  los 15 minutos y sigue activa hasta que pasa una hora sin superar el
  umbral.
- **Los motivos de una alarma se recalculan** con `explain_alarm()`: SHAP
  medio de sus 15 primeros minutos, igual que en los notebooks 06 y 08. Son
  15 filas y tarda menos de un segundo; se guardan en memoria, porque no
  cambian una vez confirmada.
- **La respuesta del asistente** usa las fichas guardadas en la base, que
  son el texto auditado, y se actualiza con los minutos que lleva la alarma:
  la firma B tarda en verse (`notebooks/08_asistente.ipynb`).

Al crearse, `Sistema` carga el modelo activo, la tabla de variables del
periodo reproducido (calculada desde la base) y las fichas. Tarda unos 30
segundos, una sola vez.
"""

from __future__ import annotations

import math
from contextlib import closing

import numpy as np
import pandas as pd

from src.config import (
    ALARM_MERGE_GAP_MINUTES,
    ALARM_MIN_DURATION_MINUTES,
    SENSOR_COLS,
    SIGNAL_INFO,
    SUBSYSTEM_ORDER,
    TIMESTAMP_COL,
)
from src.data.ingest_sql import conectar, id_equipo
from src.models.evaluation import mask_to_episodes
from src.models.replay import PERIODO, modelo_activo, tabla_del_periodo
from src.models.supervised import SIGNATURE_DV_PRESSURE
from src.rag.alarm import CORRIENTE_CARGA, CORRIENTE_PARADO, PRESION_LPS
from src.rag.answer import como_texto, responder_alarma, responder_pregunta
from src.rag.knowledge import fragmentos, fuentes_del_catalogo
from src.rag.retrieval import BuscadorTFIDF
from src.rag.to_sql import leer_fichas_sql
from src.xai.explain import explain_alarm, rf_shap

# Columnas que se sirven para las gráficas: las 15 señales y el % en carga
# de la última hora, la variable que mejor resume el ciclo.
COLUMNAS_SERIE = SENSOR_COLS + ["pct_carga_60min"]

# Tramo máximo que devuelve `serie()`: una semana son 10.080 minutos.
DIAS_MAX_SERIE = 7

# % de la última hora en carga a partir del cual el compresor «casi no para»:
# el mismo 50 de la regla de la línea base (`pct_carga_60min >= 50`,
# experimento 03) y de `alarm.estado_senales()`.
CARGA_CONTINUA_PCT = 50

# La señal que se enseña en cada tramo del circuito de aire, en el orden en
# que circula el aire (`SUBSYSTEM_ORDER`). En el compresor, el % en carga de
# la última hora, que resume el ciclo mejor que `TP2`.
SENAL_DEL_TRAMO = {
    "Motor": "Motor_current",
    "Compresor": "pct_carga_60min",
    "Separador ciclónico": "H1",
    "Torres secadoras": "DV_pressure",
    "Depósitos": "Reservoirs",
    "Panel neumático": "TP3",
}


def _python(valor):
    """Convierte los tipos de numpy y pandas en tipos de Python, para servirlos como JSON."""
    if isinstance(valor, dict):
        return {k: _python(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_python(v) for v in valor]
    if isinstance(valor, pd.Timestamp):
        return valor.isoformat()
    if isinstance(valor, np.generic):
        valor = valor.item()
    if isinstance(valor, float) and math.isnan(valor):
        return None
    return valor


def circuito(fila: pd.Series) -> list:
    """Estado de cada tramo del circuito de aire en un minuto, para el dashboard.

    Se juzga con los mismos umbrales que el asistente (`src/rag/alarm.py`), y
    se marca como alerta lo que puede delatar una avería:
    - el compresor que casi no para (lo común a todas las averías);
    - `DV_pressure` alta con el compresor en carga (en las torres);
    - `TP3` por debajo de 7 bar o `LPS` activo (en el panel).

    **Describe, no diagnostica.** Un minuto no basta para decir «firma A» o
    «firma B»: eso lo hace el asistente con el patrón de los minutos de la
    alarma. El 8 de junio, por ejemplo, `LPS` sigue activo mientras se
    recargan los depósitos y `DV_pressure` está alta: la alarma es de firma
    A, no de B. El motor no es alerta por sí mismo: parado, en vacío o en
    carga son estados normales.
    """
    en_carga = fila["DV_eletric"] > 0.5
    corriente = fila["Motor_current"]
    tp3_baja, lps = fila["TP3"] < PRESION_LPS, fila["LPS"] >= 0.5
    estados = {
        "Motor": ("parado" if corriente < CORRIENTE_PARADO
                  else "vacío" if corriente < CORRIENTE_CARGA else "carga", False),
        "Compresor": (("casi no para", True) if fila["pct_carga_60min"] >= CARGA_CONTINUA_PCT
                      else ("alterna carga y vacío", False)),
        "Separador ciclónico": ("", False),
        "Torres secadoras": (("alta en carga", True)
                             if en_carga and fila["DV_pressure"] > SIGNATURE_DV_PRESSURE
                             else ("normal", False) if en_carga else ("compresor en vacío", False)),
        "Depósitos": ("", False),
        "Panel neumático": (f"{'baja' if tp3_baja else 'normal'}, LPS {'activo' if lps else 'inactivo'}",
                            bool(tp3_baja or lps)),
    }
    tramos = []
    for tramo in SUBSYSTEM_ORDER:
        senal = SENAL_DEL_TRAMO[tramo]
        estado, alerta = estados[tramo]
        tramos.append({
            "tramo": tramo,
            "senal": senal,
            "valor": fila[senal],
            "unidad": "%" if senal == "pct_carga_60min" else SIGNAL_INFO[senal]["unidad"],
            "estado": estado,
            "alerta": alerta,
        })
    return tramos


class Sistema:
    """El sistema cargado en memoria: modelo activo, variables del periodo, fichas y buscador."""

    def __init__(self):
        with closing(conectar()) as con:
            self.equipo = id_equipo(con)
            self.modelo_id, guardado = modelo_activo(con)
            self.tabla = tabla_del_periodo(con)
            fichas = leer_fichas_sql(con)
        self.modelo = guardado["modelo"]
        self.variables = guardado["variables"]
        self.umbral = float(guardado["umbral"])
        self.metadatos = guardado["metadatos"]
        self.fichas = {f["id"]: f for f in fichas}
        self.buscador = BuscadorTFIDF().ajustar(fragmentos(fichas))
        # El catálogo de fuentes (docs/rag/fuentes.md) solo da el nombre
        # largo de cada cita en el texto de la respuesta.
        self.catalogo = fuentes_del_catalogo()
        ts = self.tabla[TIMESTAMP_COL]
        self.inicio, self.fin = ts.min(), ts.max()
        self._motivos = {}  # motivos de cada alarma, por su inicio

    # -----------------------------------------------------------------------
    # Acceso a la base
    # -----------------------------------------------------------------------
    def _consulta(self, sql: str, *parametros) -> list:
        """Una conexión por consulta: la API atiende peticiones en varios hilos."""
        with closing(conectar()) as con:
            return con.execute(sql, *parametros).fetchall()

    def _momento(self, momento) -> pd.Timestamp:
        """El minuto del reloj simulado, comprobado contra el periodo reproducido."""
        momento = pd.Timestamp(momento).floor("min")
        inicio, fin = (pd.Timestamp(t) for t in PERIODO)
        if not inicio <= momento < fin:
            raise ValueError(f"El momento tiene que estar en el periodo reproducido, "
                             f"desde {inicio:%Y-%m-%d} hasta antes de {fin:%Y-%m-%d}")
        return momento

    def _predicciones(self, momento: pd.Timestamp, desde=None) -> pd.DataFrame:
        """Las predicciones guardadas del modelo activo hasta `momento`, incluido."""
        sql = ("SELECT timestamp_dato, CAST(probabilidad AS FLOAT), clase_predicha "
               "FROM dbo.Predicciones_ML WHERE equipo_id = ? AND modelo_id = ? AND timestamp_dato <= ?")
        parametros = [self.equipo, self.modelo_id, momento.to_pydatetime()]
        if desde is not None:
            sql += " AND timestamp_dato >= ?"
            parametros.append(pd.Timestamp(desde).to_pydatetime())
        filas = self._consulta(sql + " ORDER BY timestamp_dato", *parametros)
        p = pd.DataFrame.from_records([tuple(f) for f in filas],
                                      columns=[TIMESTAMP_COL, "probabilidad", "clase"])
        p[TIMESTAMP_COL] = pd.to_datetime(p[TIMESTAMP_COL])
        p["clase"] = p["clase"].astype(bool)
        return p

    # -----------------------------------------------------------------------
    # Alarmas
    # -----------------------------------------------------------------------
    def _alarmas(self, momento: pd.Timestamp, predicciones: pd.DataFrame) -> list:
        """Alarmas confirmadas hasta `momento`, con la política común de 60 y 15 minutos."""
        episodios = mask_to_episodes(predicciones[TIMESTAMP_COL], predicciones["clase"])
        hueco = pd.Timedelta(minutes=ALARM_MERGE_GAP_MINUTES)
        return [{
            "inicio": inicio,
            "ultimo_minuto_sobre_umbral": fin,
            # Sigue activa mientras un minuto nuevo sobre el umbral pueda
            # fundirse con ella: hasta una hora después del último.
            "activa": bool(momento - fin <= hueco),
            "minutos": int((momento - inicio).total_seconds() // 60) + 1,
        } for inicio, fin in episodios]

    def _alarma_activa(self, momento: pd.Timestamp, predicciones: pd.DataFrame) -> dict | None:
        alarmas = self._alarmas(momento, predicciones)
        return alarmas[-1] if alarmas and alarmas[-1]["activa"] else None

    def _motivos_alarma(self, alarma: dict) -> pd.DataFrame:
        """Motivos SHAP de una alarma: sus 15 primeros minutos, por señal física (notebook 06)."""
        inicio = alarma["inicio"]
        if inicio not in self._motivos:
            ts = self.tabla[TIMESTAMP_COL]
            ventana = ((ts >= inicio) & (ts < inicio + pd.Timedelta(minutes=ALARM_MIN_DURATION_MINUTES))).to_numpy()
            X = self.tabla.loc[ventana, self.variables]
            # Un solo hilo: son 15 filas, y la API ya corre en un hilo propio.
            shap_df, _ = rf_shap(self.modelo, X, n_jobs=1)
            self._motivos[inicio] = explain_alarm(shap_df, X, ts[ventana],
                                                  (inicio, alarma["ultimo_minuto_sobre_umbral"]))
        return self._motivos[inicio]

    # -----------------------------------------------------------------------
    # Lo que sirve la API
    # -----------------------------------------------------------------------
    def resumen(self) -> dict:
        """Qué hay cargado: modelo, periodo reproducido y base de conocimiento."""
        return _python({
            "modelo": {"id": self.modelo_id, "nombre": self.metadatos["nombre"],
                       "version": self.metadatos["version"], "algoritmo": self.metadatos["algoritmo"],
                       "umbral": self.umbral},
            "periodo": {"inicio": self.inicio, "fin": self.fin, "minutos": len(self.tabla)},
            "politica_alarma": {"hueco_min": ALARM_MERGE_GAP_MINUTES,
                                "duracion_min": ALARM_MIN_DURATION_MINUTES},
            "fichas": len(self.fichas),
            "fragmentos": len(self.buscador.fichas),
            # Umbrales físicos del proyecto, para las líneas de referencia de
            # las gráficas: el dashboard no tiene que copiarlos.
            "referencias": {
                "corriente_parado_A": CORRIENTE_PARADO,
                "corriente_carga_A": CORRIENTE_CARGA,
                "presion_lps_bar": PRESION_LPS,
                "dv_pressure_firma_a_bar": SIGNATURE_DV_PRESSURE,
                "carga_continua_pct": CARGA_CONTINUA_PCT,
            },
        })

    def estado(self, momento) -> dict:
        """`/predict`: la predicción del último minuto con datos, la alarma activa, si la hay,
        y el estado de cada tramo del circuito de aire en ese minuto."""
        momento = self._momento(momento)
        p = self._predicciones(momento)
        if p.empty:
            raise ValueError(f"No hay predicciones hasta {momento:%Y-%m-%d %H:%M}")
        ultima = p.iloc[-1]
        ts = self.tabla[TIMESTAMP_COL]
        fila = self.tabla.iloc[ts.searchsorted(ultima[TIMESTAMP_COL], side="right") - 1]
        return _python({
            "momento": momento,
            "minuto": ultima[TIMESTAMP_COL],
            "probabilidad": ultima["probabilidad"],
            "umbral": self.umbral,
            "supera_umbral": bool(ultima["clase"]),
            "modelo": {"id": self.modelo_id, "nombre": self.metadatos["nombre"],
                       "version": self.metadatos["version"]},
            "alarma": self._alarma_activa(momento, p),
            "circuito": circuito(fila),
        })

    def alarmas(self, momento) -> list:
        """`/alarmas`: todas las alarmas confirmadas hasta `momento`."""
        momento = self._momento(momento)
        return _python(self._alarmas(momento, self._predicciones(momento)))

    def explicar(self, momento) -> dict:
        """`/explain`: los motivos de la alarma activa y los del último minuto con datos."""
        momento = self._momento(momento)
        p = self._predicciones(momento)
        alarma = self._alarma_activa(momento, p)
        minuto = p[TIMESTAMP_COL].iloc[-1] if not p.empty else None
        del_minuto = [] if minuto is None else self._consulta(
            "SELECT s.orden, s.grupo, s.senal, CAST(s.valor_senal AS FLOAT), CAST(s.valor_shap AS FLOAT) "
            "FROM dbo.Explicaciones_SHAP s JOIN dbo.Predicciones_ML p ON p.prediccion_id = s.prediccion_id "
            "WHERE p.equipo_id = ? AND p.modelo_id = ? AND p.timestamp_dato = ? ORDER BY s.orden",
            self.equipo, self.modelo_id, minuto.to_pydatetime())
        claves = ("orden", "grupo", "senal", "valor_senal", "valor_shap")
        return _python({
            "momento": momento,
            "alarma": alarma,
            "motivos_alarma": ([] if alarma is None else
                               self._motivos_alarma(alarma)[list(claves)].to_dict("records")),
            "minuto": minuto,
            "motivos_minuto": [dict(zip(claves, f)) for f in del_minuto],
        })

    def respuesta_alarma(self, momento) -> dict:
        """`/prescribe` ante una alarma: la respuesta con plantilla, con los minutos que lleva."""
        momento = self._momento(momento)
        alarma = self._alarma_activa(momento, self._predicciones(momento))
        if alarma is None:
            return _python({"tipo": "sin_alarma", "momento": momento,
                            "texto": "No hay ninguna alarma activa en este momento."})
        respuesta = responder_alarma(self.tabla, (alarma["inicio"], alarma["ultimo_minuto_sobre_umbral"]),
                                     self.fichas, self._motivos_alarma(alarma), minutos=alarma["minutos"])
        respuesta["momento"] = momento
        respuesta["texto"] = como_texto(respuesta, self.catalogo)
        return _python(respuesta)

    def respuesta_pregunta(self, pregunta: str) -> dict:
        """`/prescribe` ante una pregunta escrita: TF-IDF, o «no lo sé»."""
        respuesta = responder_pregunta(pregunta, self.buscador, self.fichas)
        respuesta["texto"] = como_texto(respuesta, self.catalogo)
        return _python(respuesta)

    def serie(self, desde, hasta) -> list:
        """`/serie`: señales y probabilidad minuto a minuto, para las gráficas."""
        desde, hasta = self._momento(desde), self._momento(hasta)
        if hasta < desde:
            raise ValueError("`hasta` tiene que ser posterior a `desde`")
        if hasta - desde > pd.Timedelta(days=DIAS_MAX_SERIE):
            raise ValueError(f"Como mucho {DIAS_MAX_SERIE} días por petición")
        ts = self.tabla[TIMESTAMP_COL]
        senales = self.tabla.loc[(ts >= desde) & (ts <= hasta), [TIMESTAMP_COL] + COLUMNAS_SERIE]
        serie = senales.merge(self._predicciones(hasta, desde=desde), on=TIMESTAMP_COL, how="left")
        return _python(serie.to_dict("records"))
