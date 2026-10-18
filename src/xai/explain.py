"""Explicabilidad con SHAP de los dos modelos del sistema.

Fase 5 del plan. Un operario no actúa sobre un número opaco, y un tribunal
preguntará qué ha aprendido de verdad el modelo. SHAP responde a las dos
cosas con la misma herramienta: reparte la salida de cada predicción entre
las variables de entrada, de modo que la suma de las contribuciones más un
valor base reproduce exactamente la salida del modelo.

Decisiones de método:

- **TreeSHAP exacto** (`shap.TreeExplainer`, modo *path-dependent*; en XGBoost, el
  de la propia librería, ver `supervised_shap`). Los dos
  modelos son conjuntos de árboles, y para ellos SHAP se calcula de forma
  exacta y rápida, sin muestreo ni conjunto de referencia que elegir.
- **Modelo supervisado (XGBoost): se explica el logit** de la probabilidad
  de avería, que es la salida de sus árboles: valor base + suma de las
  contribuciones = logit, y la probabilidad es su sigmoide. Es TreeSHAP
  exacto, sin muestra de referencia que elegir. Explicar la probabilidad
  exigiría SHAP con una muestra de referencia, más lento y con una decisión
  más que justificar (decidido por el autor el 13/10/2026). Los motivos de
  cada alarma se eligen por su parte del empuje (`top_contributions`), que
  no depende de la escala. Con el Random Forest, el modelo de referencia
  hasta esa fecha, la misma función daba la probabilidad, porque sus
  árboles promedian probabilidades.
- **Isolation Forest: se explica la profundidad de aislamiento** (lo que
  SHAP admite para este algoritmo), con el signo cambiado: una contribución
  positiva acorta el aislamiento, es decir, empuja hacia «anómalo». La
  puntuación del detector es una transformación monótona de esa profundidad
  (`anomaly_score = 2^(-profundidad / c)`), así que el orden de las
  contribuciones es el mismo; solo la escala es distinta.
- **Las variables se agrupan por la señal física de la que salen**
  (`FEATURE_GROUPS`). Varias están casi perfectamente correlacionadas —
  `TP3` y `Reservoirs` (r = 1,00), o `DV_eletric`, `COMP` y `MPG`, que son
  las tres válvulas del mismo ciclo (|r| >= 0,97)—, y SHAP reparte el mérito
  entre variables redundantes de forma arbitraria: que un árbol corte por
  una u otra es cuestión de azar. La suma de las contribuciones de un grupo
  sí es estable, y es la que se interpreta. Sumar dentro de un grupo es
  legítimo porque SHAP es aditivo.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import shap
from joblib import Parallel, delayed

from src.config import ALARM_MIN_DURATION_MINUTES, DIGITAL_COLS

# ---------------------------------------------------------------------------
# Grupos de variables por señal física
# ---------------------------------------------------------------------------
# Reglas en orden: gana la primera que encaja. El orden importa: la regla del
# ciclo va antes que las de presión porque sus variables no llevan el nombre
# del sensor, y `dif_H1_TP2` va con H1 antes de que la capture la de TP2.
_GROUP_RULES = (
    ("Ciclo de trabajo",
     r"^(DV_eletric|COMP|MPG|racha_carga)$"
     r"|^(pct_carga|arranques|racha_max|duracion_media_ciclo)_\d+min$"),
    ("Corriente del motor", r"Motor_current|corriente"),
    ("DV_pressure", r"DV_pressure"),
    ("TP3 / Reservoirs", r"TP3|Reservoirs"),
    ("H1", r"H1"),
    ("TP2", r"TP2"),
    ("Temperatura del aceite", r"Oil_temperature"),
    ("LPS", r"^LPS$"),
)

# Orden de presentación: el ciclo primero, luego el circuito de aire de la
# aspiración al panel, y las digitales restantes al final.
GROUP_ORDER = [
    "Ciclo de trabajo",
    "Corriente del motor",
    "TP2",
    "Temperatura del aceite",
    "H1",
    "DV_pressure",
    "TP3 / Reservoirs",
    "LPS",
    "Otras digitales",
]

# Digitales sin grupo propio: su papel en el diagnóstico es secundario.
_OTHER_DIGITALS = set(DIGITAL_COLS) - {"DV_eletric", "COMP", "MPG", "LPS"}


def feature_group(feature: str) -> str:
    """Grupo físico al que pertenece una variable.

    Raises:
        ValueError: si la variable no encaja en ningún grupo. Es preferible
            fallar a dejar una variable nueva fuera de las explicaciones sin
            que nadie lo note.
    """
    for grupo, patron in _GROUP_RULES:
        if re.search(patron, feature):
            return grupo
    if feature in _OTHER_DIGITALS:
        return "Otras digitales"
    raise ValueError(f"Variable sin grupo físico asignado: {feature}")


def feature_groups(features) -> dict:
    """{grupo: [variables]} en el orden de `GROUP_ORDER`, sin grupos vacíos."""
    grupos = {g: [] for g in GROUP_ORDER}
    for f in features:
        grupos[feature_group(f)].append(f)
    return {g: fs for g, fs in grupos.items() if fs}


# ---------------------------------------------------------------------------
# Cálculo de SHAP
# ---------------------------------------------------------------------------
def _shap_chunk(model, X: pd.DataFrame) -> np.ndarray:
    return np.asarray(shap.TreeExplainer(model).shap_values(X))


def _tree_shap(model, X: pd.DataFrame, n_jobs: int, chunk: int):
    """TreeSHAP por bloques, en paralelo. Devuelve (valores, valor base)."""
    bloques = [X.iloc[i:i + chunk] for i in range(0, len(X), chunk)]
    partes = Parallel(n_jobs=n_jobs)(delayed(_shap_chunk)(model, b) for b in bloques)
    base = shap.TreeExplainer(model).expected_value
    return np.concatenate(partes, axis=0), base


def supervised_shap(model, X: pd.DataFrame, n_jobs: int = -1, chunk: int = 2000):
    """Contribuciones SHAP a la salida de un clasificador de árboles.

    Con XGBoost, la salida es el logit de la probabilidad de avería; con un
    Random Forest de scikit-learn, la probabilidad misma.

    En XGBoost se usa el TreeSHAP que trae la propia librería
    (`pred_contribs=True`): es el mismo algoritmo y da las mismas
    contribuciones que `shap.TreeExplainer`, pero el valor base correcto.
    Con xgboost 2.1 y shap 0.46, `TreeExplainer` lee como base 0 el término
    de partida que XGBoost estima de los datos (0,22 en el modelo de
    referencia), y la suma no cuadra con la salida (comprobado el 13/10/2026).

    Returns:
        (DataFrame con una columna por variable y el índice de `X`,
        valor base). Para cada fila, base + suma de la fila = salida.
    """
    if hasattr(model, "get_booster"):          # XGBoost
        import xgboost as xgb               # import diferido: dependencia pesada
        contrib = model.get_booster().predict(xgb.DMatrix(X), pred_contribs=True)
        return (pd.DataFrame(contrib[:, :-1], index=X.index, columns=X.columns),
                float(contrib[0, -1]))
    valores, base = _tree_shap(model, X, n_jobs, chunk)
    if valores.ndim == 3:            # (filas, variables, clases)
        valores = valores[:, :, 1]
    base = float(np.atleast_1d(base)[-1])
    return pd.DataFrame(valores, index=X.index, columns=X.columns), base


def if_shap(model, X: pd.DataFrame, n_jobs: int = -1, chunk: int = 2000):
    """Contribuciones a la anomalía de un Isolation Forest.

    SHAP explica la profundidad media de aislamiento. Se le cambia el signo
    para que una contribución positiva signifique «más anómalo», como en el
    modelo supervisado significa «más probable que sea avería».

    Returns:
        (DataFrame de contribuciones, profundidad base). Para cada fila,
        base - suma de la fila = profundidad media de aislamiento.
    """
    valores, base = _tree_shap(model, X, n_jobs, chunk)
    return (pd.DataFrame(-valores, index=X.index, columns=X.columns),
            float(np.atleast_1d(base)[0]))


def group_shap(shap_df: pd.DataFrame) -> pd.DataFrame:
    """Suma las contribuciones de cada grupo físico, fila a fila."""
    grupos = feature_groups(shap_df.columns)
    return pd.DataFrame({g: shap_df[fs].sum(axis=1) for g, fs in grupos.items()})


# ---------------------------------------------------------------------------
# Explicación de una alarma
# ---------------------------------------------------------------------------
def top_contributions(shap_row: pd.Series, x_row: pd.Series, k: int = 3,
                      level: str = "grupo", min_share: float = 0.10) -> pd.DataFrame:
    """Lo que más empuja hacia la alarma, por grupo físico o por variable.

    Solo cuentan las contribuciones positivas: la explicación que recibe el
    operario es «por qué salta», no «qué la frena». Y solo las que aportan
    al menos `min_share` del empuje positivo total: un tercer motivo que
    apenas suma no explica nada y confunde. Como el criterio es una
    proporción, vale igual en logit que en probabilidad.

    - `level="grupo"` (por defecto): las `k` señales físicas que más suman,
      cada una con su variable principal y el valor de esa variable. Es la
      explicación útil para el operario y para el asistente (fases 6 y 7). Por
      variable sueltas, la misma información sale repetida: `DV_pressure` y
      `DV_pressure_vs_base` ocupan dos de los cinco primeros puestos diciendo
      lo mismo.
    - `level="variable"`: las `k` variables sueltas, para el análisis.

    Las columnas son las de la tabla `Explicaciones_SHAP` del esquema SQL
    (`grupo`, `senal`, `valor_shap`, `peso`, `valor_senal`, `orden`). En el
    nivel de grupo, `valor_shap` es la suma del grupo y `senal` su variable
    principal. `peso` es la parte del empuje total hacia la alarma que aporta
    cada motivo, de 0 a 1: es lo que se enseña al operario, porque no depende
    de la escala en que se explique el modelo (decisión del autor del
    13/10/2026, al pasar a XGBoost, que se explica en logit).
    """
    grupos_de = feature_groups(shap_row.index)
    if level == "variable":
        aporte = shap_row
    elif level == "grupo":
        aporte = pd.Series({g: shap_row[fs].sum() for g, fs in grupos_de.items()})
    else:
        raise ValueError("level debe ser 'grupo' o 'variable'")

    positivas = aporte[aporte > 0]
    top = positivas[positivas >= min_share * positivas.sum()]
    top = top.sort_values(ascending=False).head(k)
    valores = top.to_numpy()
    if level == "variable":
        principales = list(top.index)
        grupos = [feature_group(f) for f in principales]
    else:
        grupos = list(top.index)
        principales = [shap_row[grupos_de[g]].idxmax() for g in grupos]

    return pd.DataFrame({
        "orden": np.arange(1, len(grupos) + 1),
        "grupo": grupos,
        "valor_shap": valores,
        "peso": valores / positivas.sum(),
        "senal": principales,
        "valor_senal": x_row[principales].to_numpy(),
    })


def explain_alarm(shap_df: pd.DataFrame, X: pd.DataFrame, timestamps,
                  alarm, minutes: int = ALARM_MIN_DURATION_MINUTES,
                  k: int = 3, level: str = "grupo",
                  min_share: float = 0.10) -> pd.DataFrame:
    """Explicación de una alarma: SHAP medio de sus primeros minutos.

    Se promedian los primeros `minutes` minutos, los que la política de
    alarma necesita para confirmarla (`ALARM_MIN_DURATION_MINUTES`). Es lo
    que sabe el sistema en el momento de avisar, y promediar evita que la
    explicación dependa del ruido de un minuto concreto.

    Args:
        shap_df: contribuciones por minuto (`supervised_shap`), alineadas con `X`.
        X: variables de entrada.
        timestamps: marcas temporales alineadas con `X`.
        alarm: tupla (inicio, fin).
        minutes: minutos iniciales que se promedian.
        k: número de grupos (o variables) de la explicación.
        level: "grupo" o "variable" (ver `top_contributions`).
        min_share: fracción mínima del empuje positivo para aparecer.
    """
    ts = pd.Series(pd.DatetimeIndex(timestamps), index=X.index)
    inicio = pd.Timestamp(alarm[0])
    ventana = ((ts >= inicio) & (ts < inicio + pd.Timedelta(minutes=minutes))).to_numpy()
    return top_contributions(shap_df[ventana].mean(), X[ventana].mean(), k, level, min_share)


def explain_alarms(shap_df: pd.DataFrame, X: pd.DataFrame, timestamps,
                   alarms: list, **kwargs) -> pd.DataFrame:
    """`explain_alarm` para una lista de alarmas, en una sola tabla."""
    filas = []
    for i, alarma in enumerate(alarms, 1):
        exp = explain_alarm(shap_df, X, timestamps, alarma, **kwargs)
        exp.insert(0, "alarma", i)
        exp.insert(1, "inicio", pd.Timestamp(alarma[0]))
        filas.append(exp)
    return pd.concat(filas, ignore_index=True) if filas else pd.DataFrame()
