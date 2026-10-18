"""Lo que sabe el sistema en un minuto dado: la lógica de la API (fase 9, bloque 2).

La API (`api/main.py`) solo traduce peticiones web a los métodos de
`Sistema`. Separarlos permite probar la lógica sin servidor.

Los datos son de 2020, así que el sistema se enseña con un **reloj
simulado**: cada consulta lleva un `momento`, y la respuesta usa solo lo que
el sistema sabía en ese minuto. Nunca mira datos posteriores.

- **Las predicciones y sus motivos por minuto se leen de la base**, donde los
  dejó la reproducción (`src/models/replay.py`). Las predicciones se leen una
  vez, al arrancar: no cambian mientras la API está en marcha, y leerlas en
  cada consulta hacía que la reproducción del dashboard fuera a la mitad de
  velocidad. **Si se repite la reproducción, hay que reiniciar la API.** En un
  sistema real, el código de la reproducción correría cada minuto sobre la
  lectura nueva: cambia cuándo se ejecuta, no cómo.
- **Una alarma** es la política común de 60 y 15 minutos aplicada a las
  decisiones guardadas hasta ese momento (`clase_predicha`). Se confirma a
  los 15 minutos y sigue activa hasta que pasa una hora sin superar el
  umbral.
- **Los motivos de una alarma se recalculan** con `explain_alarm()`: SHAP
  medio de sus 15 primeros minutos, igual que en los notebooks 05 y 07. Son
  15 filas y tarda menos de un segundo; se guardan en memoria, porque no
  cambian una vez confirmada.
- **La respuesta del asistente** usa las fichas guardadas en la base, que
  son el texto auditado, y se actualiza con los minutos que lleva la alarma:
  la firma B tarda en verse (`notebooks/07_asistente.ipynb`).
- **El estado de cada pieza del equipo** (`equipo()`), para el esquema del
  dashboard: lo que se ve en el minuto y, si hay alarma, la pieza que señala
  el asistente, en rojo o en naranja según la gravedad de su ficha.
- **La decisión del operario** (`confirmar()`) es lo único que escribe: la
  alarma confirmada o descartada queda en `Historico_Incidencias`. Es el
  bucle de retroalimentación de la arquitectura.
- **El registro congelado** (`estado()`, desde el 13/10/2026, a petición del
  autor): si en ese minuto el registro lleva al menos 30 lecturas repitiendo
  la misma, se avisa de que los datos no son fiables. Los tramos se
  localizan al arrancar, en la telemetría de la base, con la misma función
  que el EDA y el cálculo de variables (`frozen_stretches()`), y el aviso
  solo sale desde que el tramo se puede detectar: el sistema no mira el
  futuro. Esos minutos no tienen predicción, porque el cálculo de variables
  los quita (ficha F6).

Al crearse, `Sistema` carga el modelo activo, la tabla de variables del
periodo reproducido (calculada desde la base), los tramos congelados, las
predicciones y las fichas. Tarda unos 15 segundos, una sola vez; con lo que tardan en
importarse las librerías, la API arranca en unos 25 (medido el 01/10/2026).
"""

from __future__ import annotations

import math
import re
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
from src.data.ingest_sql import conectar, id_equipo, leer_telemetria
from src.data.loader import frozen_stretches
from src.models.evaluation import mask_to_episodes
from src.models.replay import PERIODO, modelo_activo, tabla_del_periodo
from src.models.supervised import SIGNATURE_DV_PRESSURE
from src.rag.alarm import (
    CORRIENTE_CARGA,
    CORRIENTE_PARADO,
    FICHAS_POR_PATRON,
    PRESION_LPS,
    estado_senales,
    patron,
)
from src.rag.answer import como_texto, responder_alarma, responder_pregunta
from src.rag.knowledge import fragmentos, fuentes_del_catalogo
from src.rag.retrieval import BuscadorTFIDF
from src.rag.to_sql import leer_fichas_sql
from src.xai.explain import explain_alarm, supervised_shap

# Columnas que se sirven para las gráficas: las 15 señales y el % en carga
# de la última hora, la variable que mejor resume el ciclo.
COLUMNAS_SERIE = SENSOR_COLS + ["pct_carga_60min"]

# Tramo máximo que devuelve `serie()`: una semana son 10.080 minutos.
DIAS_MAX_SERIE = 7

# % de la última hora en carga a partir del cual el compresor «casi no para»:
# el mismo 50 de la regla de la línea base (`pct_carga_60min >= 50`,
# experimento 03) y de `alarm.estado_senales()`.
CARGA_CONTINUA_PCT = 50

# Las piezas del equipo, en el orden en que circula el aire, con la señal que
# se enseña en cada una. Las seis primeras son los subsistemas de la ficha
# del dataset (`SUBSYSTEM_ORDER`); en el compresor, el % en carga de la
# última hora, que resume el ciclo mejor que `TP2`. La última es la tubería
# que lleva el aire de los depósitos a frenos, suspensión y puertas: no tiene
# sensor, y solo cambia de color cuando una alarma apunta a ella (F2).
TUBERIA = "Tubería de consumidores"
SENAL_DE_LA_PIEZA = {
    "Motor": "Motor_current",
    "Compresor": "pct_carga_60min",
    "Separador ciclónico": "H1",
    "Torres secadoras": "DV_pressure",
    "Panel neumático": "TP3",
    "Depósitos": "Reservoirs",
    TUBERIA: None,
}
PIEZAS = SUBSYSTEM_ORDER + [TUBERIA]

# En qué pieza se ve cada ficha del asistente, según su título. F6 (registro
# congelado) es un fallo del registro de datos, no del equipo, y F8 es el
# glosario.
FICHA_EN_PIEZA = {
    "F1": "Torres secadoras",   # fuga de aire por las purgas del secador
    "F2": TUBERIA,              # fuga de aire en la tubería de los consumidores
    "F3": "Compresor",          # fuga de aceite del compresor
    "F4": "Compresor",          # arranque tras una parada
    "F5": "Motor",              # «en carga» con el motor parado
    "F7": "Compresor",          # carga casi permanente sin firma
}

# Niveles de cada pieza, de menos a más grave. «Parado» es el motor sin
# corriente: no es un fallo, pero se distingue del funcionamiento normal.
RANGO = {"normal": 0, "parado": 0, "aviso": 1, "alarma": 2}

# La gravedad de una ficha es la palabra con la que empieza la primera viñeta
# de su sección «Gravedad» (docs/rag/fichas/): Alta (F1-F3), Baja (F4-F6) o
# Sin determinar (F7).
_GRAVEDAD = re.compile(r"^(Alta|Media|Baja|Sin determinar)")

# Historico_Incidencias solo admite baja, media o alta en `severidad`: una
# avería de gravedad «sin determinar» se guarda como media.
SEVERIDAD_SQL = {"Alta": "alta", "Media": "media", "Baja": "baja"}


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


def gravedad(ficha: dict) -> str | None:
    """«Alta», «Baja» o «Sin determinar», tal como lo dice la ficha."""
    for texto, _ in ficha["secciones"].get("Gravedad", []):
        encontrada = _GRAVEDAD.match(texto)
        if encontrada:
            return encontrada.group(1)
    return None


def equipo(fila: pd.Series, fichas_alarma: list = ()) -> list:
    """Estado de cada pieza del equipo en un minuto, para el esquema del dashboard.

    **Lo que se ve en el minuto** se juzga con los mismos umbrales que el
    asistente (`src/rag/alarm.py`), y es un **aviso** (naranja) si puede
    delatar una avería:
    - el compresor que casi no para (lo común a todas las averías);
    - `DV_pressure` alta con el compresor en carga (en las torres);
    - `TP3` por debajo de 7 bar o `LPS` activo (en el panel);
    - `Reservoirs` por debajo de 7 bar (en los depósitos). Sigue a `TP3`
      casi exactamente, así que el panel y los depósitos se avisan juntos.

    Describe, no diagnostica: el 8 de junio `LPS` sigue activo mientras se
    recargan los depósitos, y la avería es de firma A.

    **Si hay una alarma confirmada**, el diagnóstico es el del asistente: la
    pieza de la primera ficha compatible pasa a **alarma** (rojo) si su
    ficha dice gravedad «Alta», y a aviso si dice «Baja» o «Sin
    determinar»; las demás fichas compatibles, a aviso. Así la firma A
    enciende las torres (F1), y la B la tubería de consumidores (F2), con
    las torres en naranja porque F1 también es compatible.

    Args:
        fila: el minuto de la tabla de variables.
        fichas_alarma: fichas compatibles con la alarma activa, en orden,
            cada una con `ficha`, `titulo` y `gravedad` (`Sistema._diagnostico`).
    """
    en_carga = fila["DV_eletric"] > 0.5
    corriente = fila["Motor_current"]
    motor = ("parado" if corriente < CORRIENTE_PARADO
             else "vacío" if corriente < CORRIENTE_CARGA else "carga")
    tp3_baja, lps = fila["TP3"] < PRESION_LPS, fila["LPS"] >= 0.5
    lecturas = {
        "Motor": (motor, "parado" if motor == "parado" else "normal"),
        "Compresor": (("casi no para", "aviso") if fila["pct_carga_60min"] >= CARGA_CONTINUA_PCT
                      else ("alterna carga y vacío", "normal")),
        "Separador ciclónico": ("", "normal"),
        "Torres secadoras": (("alta en carga", "aviso")
                             if en_carga and fila["DV_pressure"] > SIGNATURE_DV_PRESSURE
                             else ("normal", "normal") if en_carga
                             else ("compresor parado" if motor == "parado" else "compresor en vacío", "normal")),
        "Panel neumático": (f"{'baja' if tp3_baja else 'normal'}, LPS {'activo' if lps else 'inactivo'}",
                            "aviso" if tp3_baja or lps else "normal"),
        "Depósitos": (("baja", "aviso") if fila["Reservoirs"] < PRESION_LPS else ("normal", "normal")),
        TUBERIA: ("sin sensor", "normal"),
    }
    piezas = {}
    for nombre in PIEZAS:
        senal = SENAL_DE_LA_PIEZA[nombre]
        lectura, nivel = lecturas[nombre]
        piezas[nombre] = {
            "pieza": nombre,
            "senal": senal,
            "valor": None if senal is None else fila[senal],
            "unidad": ("" if senal is None else "%" if senal == "pct_carga_60min"
                       else SIGNAL_INFO[senal]["unidad"]),
            "lectura": lectura,
            "nivel": nivel,
            "ficha": None,
        }
    # Dos lecturas más, para el dibujo: el aceite, en el compresor, y el
    # presostato de baja, en el panel.
    piezas["Compresor"]["aceite"] = fila["Oil_temperature"]
    piezas["Panel neumático"]["lps"] = bool(lps)

    for i, ficha in enumerate(fichas_alarma):
        pieza = piezas.get(FICHA_EN_PIEZA.get(ficha["ficha"]))
        if pieza is None:
            continue
        nivel = "alarma" if i == 0 and ficha["gravedad"] == "Alta" else "aviso"
        if RANGO[nivel] >= RANGO[pieza["nivel"]]:
            pieza["nivel"] = nivel
        pieza["ficha"] = {**ficha, "principal": i == 0}
    return list(piezas.values())


class Sistema:
    """El sistema cargado en memoria: modelo activo, variables del periodo, fichas y buscador."""

    def __init__(self):
        with closing(conectar()) as con:
            self.equipo = id_equipo(con)
            self.modelo_id, guardado = modelo_activo(con)
            datos = leer_telemetria(con, hasta=PERIODO[1])
            self.tabla = tabla_del_periodo(con, datos=datos)
            fichas = leer_fichas_sql(con)
        # Los tramos congelados, con el mismo criterio que el cálculo de variables.
        self.congelados = frozen_stretches(datos)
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
        self._todas = self._leer_predicciones()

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

    def _leer_predicciones(self) -> pd.DataFrame:
        """Todas las predicciones guardadas del modelo activo, una sola vez, al arrancar."""
        filas = self._consulta(
            "SELECT timestamp_dato, CAST(probabilidad AS FLOAT), clase_predicha FROM dbo.Predicciones_ML "
            "WHERE equipo_id = ? AND modelo_id = ? ORDER BY timestamp_dato", self.equipo, self.modelo_id)
        p = pd.DataFrame.from_records([tuple(f) for f in filas],
                                      columns=[TIMESTAMP_COL, "probabilidad", "clase"])
        p[TIMESTAMP_COL] = pd.to_datetime(p[TIMESTAMP_COL])
        p["clase"] = p["clase"].astype(bool)
        return p

    def _predicciones(self, momento: pd.Timestamp, desde=None) -> pd.DataFrame:
        """Las predicciones guardadas del modelo activo hasta `momento`, incluido."""
        ts = self._todas[TIMESTAMP_COL]
        dentro = ts <= momento
        if desde is not None:
            dentro &= ts >= pd.Timestamp(desde)
        return self._todas[dentro].reset_index(drop=True)

    def _congelado(self, momento: pd.Timestamp) -> dict | None:
        """El tramo congelado en curso en `momento`, si ya se puede detectar."""
        t = self.congelados
        dentro = t[(t["detectable"] <= momento) & (t["fin"] >= momento)]
        if dentro.empty:
            return None
        return {"desde": dentro["inicio"].iloc[0], "detectado": dentro["detectable"].iloc[0]}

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
        """Motivos SHAP de una alarma: sus 15 primeros minutos, por señal física (notebook 05)."""
        inicio = alarma["inicio"]
        if inicio not in self._motivos:
            ts = self.tabla[TIMESTAMP_COL]
            ventana = ((ts >= inicio) & (ts < inicio + pd.Timedelta(minutes=ALARM_MIN_DURATION_MINUTES))).to_numpy()
            X = self.tabla.loc[ventana, self.variables]
            # Un solo hilo: son 15 filas, y la API ya corre en un hilo propio.
            shap_df, _ = supervised_shap(self.modelo, X, n_jobs=1)
            self._motivos[inicio] = explain_alarm(shap_df, X, ts[ventana],
                                                  (inicio, alarma["ultimo_minuto_sobre_umbral"]))
        return self._motivos[inicio]

    def _diagnostico(self, alarma: dict, minutos: int) -> tuple[str, list]:
        """Patrón de señales de una alarma y sus fichas compatibles, como el asistente.

        Con los `minutos` que se han visto de la alarma: para una alarma
        activa, los que lleva; para una cerrada, su duración.

        Returns:
            (patrón, [{ficha, titulo, gravedad}, ...]).
        """
        estado = estado_senales(self.tabla, (alarma["inicio"], alarma["ultimo_minuto_sobre_umbral"]),
                                minutos)
        patron_senales = patron(estado)
        fichas = [{"ficha": f, "titulo": self.fichas[f]["titulo"], "gravedad": gravedad(self.fichas[f])}
                  for f in FICHAS_POR_PATRON[patron_senales]]
        return patron_senales, fichas

    def _decisiones(self) -> dict:
        """Las decisiones del operario, por el inicio de la alarma."""
        filas = self._consulta(
            "SELECT fecha_inicio, confirmada, severidad, fecha_registro FROM dbo.Historico_Incidencias "
            "WHERE equipo_id = ? AND origen = N'confirmacion_operario'", self.equipo)
        return {pd.Timestamp(f[0]): {"averia": bool(f[1]), "severidad": f[2],
                                     "registrada": pd.Timestamp(f[3])} for f in filas}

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
        con su diagnóstico, el estado de cada pieza del equipo en ese minuto y, si el registro
        está congelado, desde cuándo."""
        momento = self._momento(momento)
        p = self._predicciones(momento)
        if p.empty:
            raise ValueError(f"No hay predicciones hasta {momento:%Y-%m-%d %H:%M}")
        ultima = p.iloc[-1]
        ts = self.tabla[TIMESTAMP_COL]
        fila = self.tabla.iloc[ts.searchsorted(ultima[TIMESTAMP_COL], side="right") - 1]
        alarma = self._alarma_activa(momento, p)
        fichas = []
        if alarma is not None:
            alarma["patron"], fichas = self._diagnostico(alarma, alarma["minutos"])
            alarma["fichas"] = fichas
            alarma["decision"] = self._decisiones().get(alarma["inicio"])
        return _python({
            "momento": momento,
            "minuto": ultima[TIMESTAMP_COL],
            "probabilidad": ultima["probabilidad"],
            "umbral": self.umbral,
            "supera_umbral": bool(ultima["clase"]),
            "modelo": {"id": self.modelo_id, "nombre": self.metadatos["nombre"],
                       "version": self.metadatos["version"]},
            "alarma": alarma,
            "equipo": equipo(fila, fichas),
            "registro_congelado": self._congelado(momento),
        })

    def alarmas(self, momento) -> list:
        """`/alarmas`: todas las alarmas confirmadas hasta `momento`, cada una con su
        duración, su probabilidad máxima, su diagnóstico y la decisión del operario."""
        momento = self._momento(momento)
        p = self._predicciones(momento)
        decisiones = self._decisiones()
        lista = []
        for alarma in self._alarmas(momento, p):
            inicio, fin = alarma["inicio"], alarma["ultimo_minuto_sobre_umbral"]
            duracion = int((fin - inicio).total_seconds() // 60) + 1
            alarma["patron"], alarma["fichas"] = self._diagnostico(
                alarma, alarma["minutos"] if alarma["activa"] else duracion)
            alarma["duracion_min"] = duracion
            dentro = p[(p[TIMESTAMP_COL] >= inicio) & (p[TIMESTAMP_COL] <= fin)]
            alarma["prob_max"] = dentro["probabilidad"].max()
            alarma["decision"] = decisiones.get(inicio)
            lista.append(alarma)
        return _python(lista)

    def explicar(self, momento) -> dict:
        """`/explain`: los motivos de la alarma activa y los del último minuto con datos."""
        momento = self._momento(momento)
        p = self._predicciones(momento)
        alarma = self._alarma_activa(momento, p)
        minuto = p[TIMESTAMP_COL].iloc[-1] if not p.empty else None
        del_minuto = [] if minuto is None else self._consulta(
            "SELECT s.orden, s.grupo, s.senal, CAST(s.valor_senal AS FLOAT), CAST(s.valor_shap AS FLOAT), "
            "CAST(s.peso AS FLOAT) "
            "FROM dbo.Explicaciones_SHAP s JOIN dbo.Predicciones_ML p ON p.prediccion_id = s.prediccion_id "
            "WHERE p.equipo_id = ? AND p.modelo_id = ? AND p.timestamp_dato = ? ORDER BY s.orden",
            self.equipo, self.modelo_id, minuto.to_pydatetime())
        claves = ("orden", "grupo", "senal", "valor_senal", "valor_shap", "peso")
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

    def confirmar(self, momento, averia: bool) -> dict:
        """`/confirmar`: el operario confirma o descarta la alarma activa en `momento`.

        Es lo único que escribe la API, y cierra el bucle de retroalimentación:
        - **Avería confirmada:** una fila de `Historico_Incidencias` con
          `origen = 'confirmacion_operario'` y `confirmada = 1`. La vista
          `vw_TelemetriaEtiquetada` la cuenta ya en su etiqueta `failure`, así
          que un reentrenamiento la vería.
        - **Falsa alarma:** la misma fila con `confirmada = 0` y tipo
          `falsa_alarma`. Queda constancia, pero no entra en ninguna etiqueta.

        El tipo es el patrón del asistente, y la severidad, la gravedad de la
        primera ficha compatible. Si el operario cambia de opinión, se
        actualiza la misma fila: una decisión por alarma.

        Raises:
            ValueError: si no hay ninguna alarma activa en ese momento.
        """
        momento = self._momento(momento)
        alarma = self._alarma_activa(momento, self._predicciones(momento))
        if alarma is None:
            raise ValueError(f"No hay ninguna alarma activa el {momento:%d/%m/%Y a las %H:%M}")
        inicio, fin = alarma["inicio"], alarma["ultimo_minuto_sobre_umbral"]
        patron_senales, fichas = self._diagnostico(alarma, alarma["minutos"])
        compatibles = ", ".join(f"{f['ficha']} ({f['titulo']})" for f in fichas) or "ninguna ficha"
        if averia:
            tipo = patron_senales
            severidad = SEVERIDAD_SQL.get(fichas[0]["gravedad"], "media") if fichas else "media"
            descripcion = (f"Avería confirmada por el operario desde el dashboard. Patrón de señales "
                           f"«{patron_senales}», compatible con {compatibles}.")
        else:
            tipo, severidad = "falsa_alarma", "baja"
            descripcion = (f"Falsa alarma, según el operario desde el dashboard. Patrón de señales "
                           f"«{patron_senales}».")
        valores = {
            "fecha_fin": fin.to_pydatetime(),
            "tipo_fallo": tipo,
            "severidad": severidad,
            "descripcion": descripcion[:500],
            "confirmada": int(averia),
            "confirmada_por": "operario (dashboard)",
        }
        with closing(conectar()) as con:
            prediccion = con.execute(
                "SELECT prediccion_id FROM dbo.Predicciones_ML "
                "WHERE equipo_id = ? AND modelo_id = ? AND timestamp_dato = ?",
                self.equipo, self.modelo_id, inicio.to_pydatetime()).fetchval()
            existente = con.execute(
                "SELECT incidencia_id FROM dbo.Historico_Incidencias "
                "WHERE equipo_id = ? AND origen = N'confirmacion_operario' AND fecha_inicio = ?",
                self.equipo, inicio.to_pydatetime()).fetchval()
            if existente is None:
                columnas = ["equipo_id", "fecha_inicio", "origen", "prediccion_id", *valores]
                con.execute(
                    f"INSERT INTO dbo.Historico_Incidencias ({', '.join(columnas)}) "
                    f"VALUES ({', '.join('?' * len(columnas))})",
                    self.equipo, inicio.to_pydatetime(), "confirmacion_operario", prediccion,
                    *valores.values())
            else:
                asignaciones = ", ".join(f"{c} = ?" for c in valores)
                con.execute(
                    f"UPDATE dbo.Historico_Incidencias SET {asignaciones}, prediccion_id = ?, "
                    "fecha_registro = SYSUTCDATETIME() WHERE incidencia_id = ?",
                    *valores.values(), prediccion, existente)
            con.commit()
        return _python({"inicio": inicio, "fin": fin, "averia": averia, "tipo_fallo": tipo,
                        "severidad": severidad, "decision": self._decisiones().get(inicio)})
