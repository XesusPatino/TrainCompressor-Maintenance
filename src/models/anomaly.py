"""Detector de anomalías no supervisado: Isolation Forest.

Fase 4 del plan. El modelo supervisado de la fase 3 aprendió las averías que
vio al entrenar, que eran todas de firma A, y se le escapa una de las tres de
firma B de julio (`notebooks/03_modelo_supervisado.ipynb`). Un detector de
anomalías no aprende averías: aprende cómo es la operación normal y marca lo
que se aparta de ella. No necesita haber visto la firma B para señalarla.

Diseño, fijado antes de mirar la evaluación. En un detector no supervisado no
hay datos de validación etiquetados, así que cualquier decisión tomada viendo
abril-julio sería ajustarse al test:

- **Entrenamiento: febrero** (`ANOMALY_TRAIN_END`), sin etiquetas. Es el mes
  sin incidencias documentadas en ninguna fuente, y deja todo abril-julio
  como evaluación fuera de muestra: 16 episodios, frente a los 6 del
  supervisado.
- **Umbral: Q3 + 3·IQR** de las puntuaciones de entrenamiento, el criterio de
  anomalía extrema que usan Davari et al. (DSAA 2021). No usa etiquetas.
- **Variables:** las del modelo supervisado menos `Oil_temperature` cruda.
  Deriva con la estación (correlación +0,46 con la fecha, `02_features.ipynb`)
  y un detector que aprende febrero vería todo el verano como anómalo. Su
  versión destendenciada (`Oil_temperature_vs_base`) sí entra.
- **Sin búsqueda de hiperparámetros.** No hay etiquetas con las que buscarlos
  sin hacer trampa. Se usan los valores estándar del algoritmo (Liu et al.,
  2008): 256 muestras por árbol.
- **Misma política de alarma y misma evaluación por episodio** que el modelo
  supervisado, para que la comparación sea directa.

Lo que cambió al evaluar (detalle en `notebooks/04_isolation_forest.ipynb`).
La lista de arriba es el diseño de partida y se conserva para poder
reproducirlo, pero dos de sus puntos no sobrevivieron:

- **Variables:** por minuto (`anomaly_features()`) el detector confunde el
  estado en carga con una anomalía. El diseño final describe la última hora
  (`hourly_features()`).
- **Umbral:** con Q3 + 3·IQR a priori, el detector fijo ve 1 de 16 episodios
  y el deslizante 16 de 16 con 15 falsas alarmas al mes. El umbral final se
  calibra en abril-mayo con las etiquetas del experto (`calibrate_threshold()`):
  el detector sigue sin ver averías al entrenar, pero **el umbral sí usa
  etiquetas**, y así debe declararse.

Resultado: el Isolation Forest no se usa como alarma; el detector principal
del sistema es el supervisado.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from src.config import (
    ALARM_MERGE_GAP_MINUTES,
    ALARM_MIN_DURATION_MINUTES,
    ANALOG_COLS,
    ANOMALY_TRAIN_END,
    EXPERT_COVERAGE,
    EXPERT_FAILURE_WINDOWS,
    RANDOM_SEED,
    SUPERVISED_SPLIT_DATE,
    TIMESTAMP_COL,
    UNLABELED_ANOMALIES,
)
from src.data.features import add_window_means, build_feature_table, feature_columns
from src.data.loader import label_failures, load_data
from src.models.evaluation import mask_to_episodes
from src.models.supervised import (
    choose_threshold,
    expert_episodes,
    in_windows,
    threshold_curve,
)

# Señales crudas con deriva estacional documentada: fuera del detector.
DRIFTING_RAW = ("Oil_temperature",)

# Parámetros estándar del algoritmo. `max_samples="auto"` son 256 muestras
# por árbol, el valor que proponen sus autores: submuestras pequeñas aíslan
# mejor las anomalías porque no las tapan con la masa de puntos normales.
IF_PARAMS = {
    "n_estimators": 300,
    "max_samples": "auto",
    "random_state": RANDOM_SEED,
    "n_jobs": -1,
}

# Criterio de anomalía extrema del diagrama de caja (Q3 + 3·IQR).
IQR_K = 3.0

# Rejilla de múltiplos k de la valla para calibrar el umbral con abril-mayo
# (`calibrate_threshold`). Centrada en 1, que es la valla a priori.
CALIBRATION_GRID = np.round(np.arange(0.80, 1.31, 0.01), 2)


# ---------------------------------------------------------------------------
# Variables
# ---------------------------------------------------------------------------
def anomaly_features(tabla: pd.DataFrame) -> list:
    """Variables por minuto: las del supervisado sin las que derivan.

    Es el diseño inicial, y no funciona: ver `hourly_features()`.
    """
    return [c for c in feature_columns(tabla) if c not in DRIFTING_RAW]


def analog_features() -> list:
    """Las siete señales analógicas crudas: el planteamiento literal del plan."""
    return list(ANALOG_COLS)


# Variables de la tabla que ya describen la última hora.
HOURLY_TABLE_FEATURES = (
    "pct_carga_60min",
    "arranques_60min",
    "racha_max_60min",
    "duracion_media_ciclo_60min",
    "caida_max_TP3_60min",
    "std_TP2_60min",
    "media_corriente_60min",
)

# Señales analógicas que se describen por su media horaria. `Reservoirs`
# queda fuera por ser idéntica a `TP3` (r = 1,00): el Isolation Forest elige
# al azar la variable de cada corte, y duplicarla daría doble peso a esa
# presión. `Motor_current` ya está como `media_corriente_60min`, y la
# temperatura del aceite entra destendenciada.
HOURLY_MEAN_SIGNALS = ("TP2", "TP3", "H1", "DV_pressure", "Oil_temperature_vs_base")


def build_dataset() -> pd.DataFrame:
    """Tabla del detector: la del supervisado más las medias horarias.

    `failure` es la etiqueta del experto y **solo se usa para evaluar**: el
    detector no la ve nunca al entrenar.

    Las medias horarias se calculan ANTES de descartar las filas
    incompletas. La tabla ya filtrada ha perdido los primeros minutos de
    cada tramo, y una ventana móvil calculada sobre ella arrancaría sin esa
    historia: los primeros minutos de cada tramo quedarían sin valor y se
    perderían en silencio, que es como desapareció una avería entera antes
    de `MAX_MIN_PERIODS`.
    """
    tabla = build_feature_table(
        label_failures(load_data(), EXPERT_FAILURE_WINDOWS), dropna=False
    )
    tabla = add_window_means(tabla, HOURLY_MEAN_SIGNALS, window=60)
    return tabla.dropna().reset_index(drop=True)


def hourly_features() -> list:
    """Variables del detector: cada fila describe la última hora de operación.

    Las señales instantáneas son multimodales: el compresor está parado,
    en vacío o en carga. Entrenado con ellas, el Isolation Forest aprende
    que lo normal es el estado mayoritario (parado) y marca como anómalo
    cualquier minuto en carga, que en febrero es solo el 6 % del tiempo: el
    8 % de su propio entrenamiento queda por encima del umbral. Una hora
    normal, en cambio, mezcla los tres estados; una hora de avería es carga
    continua. Davari et al. resuelven el mismo problema segmentando por
    ciclo completo del compresor.
    """
    return list(HOURLY_TABLE_FEATURES) + [f"media_{s}_60min" for s in HOURLY_MEAN_SIGNALS]


# ---------------------------------------------------------------------------
# Modelo, puntuación y umbral
# ---------------------------------------------------------------------------
def make_isolation_forest() -> IsolationForest:
    """Isolation Forest con los parámetros fijos del proyecto."""
    return IsolationForest(**IF_PARAMS)


def anomaly_score(model: IsolationForest, X: pd.DataFrame) -> np.ndarray:
    """Puntuación de anomalía: más alta, más anómala.

    `score_samples` de scikit-learn devuelve lo contrario (más bajo, más
    anómalo). Se le cambia el signo para que se lea igual que una
    probabilidad de avería y encaje con el resto de la evaluación.
    """
    return -model.score_samples(X)


def iqr_threshold(scores, k: float = IQR_K) -> float:
    """Umbral de anomalía extrema: Q3 + k·IQR de las puntuaciones.

    Se calcula siempre sobre las puntuaciones de ENTRENAMIENTO, que son
    operación normal. No usa ninguna etiqueta.
    """
    q1, q3 = np.percentile(scores, [25, 75])
    return float(q3 + k * (q3 - q1))


def calibrate_threshold(tabla: pd.DataFrame, relative_score,
                        grid=CALIBRATION_GRID):
    """Múltiplo k de la valla con mejor F1 por episodio en abril-mayo.

    Mismo criterio que el umbral del modelo supervisado: F1 por episodio
    frente a la etiqueta del experto, sobre el periodo de entrenamiento del
    supervisado y sin las zonas grises. El detector sigue sin ver averías al
    entrenar, pero el umbral sí usa etiquetas: hay que declararlo así.

    Returns:
        (k elegido, curva de F1, recall y precisión para cada k).
    """
    ts = tabla[TIMESTAMP_COL]
    inicio, corte = pd.Timestamp(EXPERT_COVERAGE[0]), pd.Timestamp(SUPERVISED_SPLIT_DATE)
    calibracion = (((ts >= inicio) & (ts < corte)).to_numpy()
                   & ~in_windows(ts, UNLABELED_ANOMALIES))
    curva = threshold_curve(ts[calibracion], np.asarray(relative_score)[calibracion],
                            expert_episodes(inicio, corte), grid)
    return choose_threshold(curva), curva


def to_alarms(timestamps, relative_score) -> list:
    """Alarmas con la política común: puntuación relativa >= 1."""
    return mask_to_episodes(
        timestamps, np.asarray(relative_score) >= 1.0,
        merge_gap_minutes=ALARM_MERGE_GAP_MINUTES,
        min_duration_minutes=ALARM_MIN_DURATION_MINUTES,
    )


# ---------------------------------------------------------------------------
# Regímenes de entrenamiento
# ---------------------------------------------------------------------------
def fit_fixed(tabla: pd.DataFrame, features: list,
              train_end=ANOMALY_TRAIN_END) -> dict:
    """Entrena una sola vez con todo lo anterior a `train_end` (febrero).

    Returns:
        Diccionario con el modelo, el umbral, la puntuación de cada fila,
        la puntuación relativa al umbral (alarma si >= 1) y la máscara de
        entrenamiento.
    """
    ts = tabla[TIMESTAMP_COL]
    en_train = (ts < pd.Timestamp(train_end)).to_numpy()

    modelo = make_isolation_forest().fit(tabla.loc[en_train, features])
    umbral = iqr_threshold(anomaly_score(modelo, tabla.loc[en_train, features]))
    puntuacion = anomaly_score(modelo, tabla[features])

    return {
        "modelo": modelo,
        "umbral": umbral,
        "puntuacion": puntuacion,
        "relativa": puntuacion / umbral,
        "en_train": en_train,
    }


def fit_sliding(tabla: pd.DataFrame, features: list, window_weeks: int = 4,
                first_train_end=ANOMALY_TRAIN_END, step_days: int = 7,
                keep_models: bool = False) -> dict:
    """Reentrenamiento semanal deslizante, con el protocolo de DSAA 2021.

    Se entrena con las últimas `window_weeks` semanas, se puntúa la semana
    siguiente con su propio umbral, y se avanza una semana. Los minutos que
    el detector marcó como alarma **se excluyen** de los entrenamientos
    posteriores, para no aprender la avería como si fuera normal.

    Es un detector puramente no supervisado: solo excluye lo que él mismo
    detecta, nunca lo que dicen las etiquetas. Por eso tiene un riesgo
    conocido: una avería que se le escape entra en el entrenamiento, y a
    partir de ahí la verá como normal.

    Args:
        keep_models: si True, conserva el modelo y el umbral de cada semana,
            para poder explicar después sus alarmas (fase 5, SHAP).

    Returns:
        Diccionario con la puntuación relativa de cada fila (NaN en el
        primer periodo, que solo sirve para entrenar), el registro semanal,
        la máscara de minutos excluidos y, si se pidieron, los modelos
        semanales como tuplas (inicio de la semana, modelo, umbral).
    """
    ts = tabla[TIMESTAMP_COL]
    relativa = np.full(len(tabla), np.nan)
    excluidos = np.zeros(len(tabla), dtype=bool)
    paso = pd.Timedelta(days=step_days)
    corte, final = pd.Timestamp(first_train_end), ts.max()
    registro, modelos = [], []

    while corte <= final:
        entreno = ((ts >= corte - pd.Timedelta(weeks=window_weeks))
                   & (ts < corte)).to_numpy() & ~excluidos
        semana = ((ts >= corte) & (ts < corte + paso)).to_numpy()
        if semana.any() and entreno.sum() >= 1000:
            modelo = make_isolation_forest().fit(tabla.loc[entreno, features])
            umbral = iqr_threshold(anomaly_score(modelo, tabla.loc[entreno, features]))
            relativa[semana] = anomaly_score(modelo, tabla.loc[semana, features]) / umbral

            alarmas = to_alarms(ts[semana], relativa[semana])
            for a, b in alarmas:
                excluidos |= ((ts >= a) & (ts <= b)).to_numpy()
            registro.append({"semana": corte, "minutos_entreno": int(entreno.sum()),
                             "umbral": umbral, "alarmas": len(alarmas)})
            if keep_models:
                modelos.append((corte, modelo, umbral))
        corte += paso

    resultado = {"relativa": relativa, "registro": pd.DataFrame(registro),
                 "excluidos": excluidos}
    if keep_models:
        resultado["modelos"] = modelos
    return resultado


# ---------------------------------------------------------------------------
# Diagnóstico sin etiquetas
# ---------------------------------------------------------------------------
def weekly_drift(tabla: pd.DataFrame, relative_score) -> pd.Series:
    """Mediana semanal de la puntuación relativa.

    La mediana de una semana es operación normal (las averías son entre el
    2 % y el 6 % de los minutos), así que si sube con los meses es que el
    detector está derivando, no detectando. Es un diagnóstico que no usa
    ninguna etiqueta y que, por tanto, sí puede guiar decisiones de diseño.
    """
    serie = pd.Series(np.asarray(relative_score), index=tabla[TIMESTAMP_COL])
    return serie.resample("W-MON", label="left", closed="left").median()
