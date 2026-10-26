"""
Detector de anomalías no supervisado: Isolation Forest.

Diseño, fijado antes de mirar la evaluación. En un detector no supervisado no hay datos de validación etiquetados

- Entrenamiento: febrero (`ANOMALY_TRAIN_END`), sin etiquetas. Es el mes sin incidencias documentadas en ninguna fuente, y deja todo abril-julio
  como evaluación fuera de muestra: 16 episodios, frente a los 6 del supervisado.
- Umbral: Q3 + 3·IQR de las puntuaciones de entrenamiento, el criterio de anomalía extrema que usan Davari et al. (DSAA 2021).
- Variables: las del modelo supervisado menos `Oil_temperature` cruda.
- Sin búsqueda de hiperparámetros. Se usan los valores estándar del algoritmo (Liu et al.,2008): 256 muestras por árbol.
- Misma política de alarma y misma evaluación por episodio que el modelosupervisado.

Resultado: el Isolation Forest no se usa como alarma; el detector principal del sistema es el supervisado.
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

# Señales crudas con deriva estacional documentada: fuera del detector
DRIFTING_RAW = ("Oil_temperature",)

# Parámetros estándar del algoritmo
IF_PARAMS = {
    "n_estimators": 300,
    "max_samples": "auto",
    "random_state": RANDOM_SEED,
    "n_jobs": -1,
}

# Criterio de anomalía extrema del diagrama de caja (Q3 + 3·IQR)
IQR_K = 3.0

# Rejilla de múltiplos k de la valla para calibrar el umbral con abril-mayo
CALIBRATION_GRID = np.round(np.arange(0.80, 1.31, 0.01), 2)


# VARIABLES
def anomaly_features(tabla: pd.DataFrame) -> list:
    """Variables por minuto: las del supervisado sin las que derivan."""
    return [c for c in feature_columns(tabla) if c not in DRIFTING_RAW]


def analog_features() -> list:
    """Las siete señales analógicas crudas."""
    return list(ANALOG_COLS)


# Variables de la tabla que ya describen la última hora
HOURLY_TABLE_FEATURES = (
    "pct_carga_60min",
    "arranques_60min",
    "racha_max_60min",
    "duracion_media_ciclo_60min",
    "caida_max_TP3_60min",
    "std_TP2_60min",
    "media_corriente_60min",
)

# Señales analógicas que se describen por su media horaria
HOURLY_MEAN_SIGNALS = ("TP2", "TP3", "H1", "DV_pressure", "Oil_temperature_vs_base")


def build_dataset() -> pd.DataFrame:
    """Tabla del detector: la del supervisado más las medias horarias."""
    tabla = build_feature_table(
        label_failures(load_data(), EXPERT_FAILURE_WINDOWS), dropna=False
    )
    tabla = add_window_means(tabla, HOURLY_MEAN_SIGNALS, window=60)
    return tabla.dropna().reset_index(drop=True)


def hourly_features() -> list:
    """Variables del detector: cada fila describe la última hora de operación."""
    return list(HOURLY_TABLE_FEATURES) + [f"media_{s}_60min" for s in HOURLY_MEAN_SIGNALS]


# MODELO, PUNTUACIÓN Y UMBRAL
def make_isolation_forest() -> IsolationForest:
    """Isolation Forest con los parámetros fijos del proyecto."""
    return IsolationForest(**IF_PARAMS)


def anomaly_score(model: IsolationForest, X: pd.DataFrame) -> np.ndarray:
    """Puntuación de anomalía: más alta, más anómala."""
    return -model.score_samples(X)


def iqr_threshold(scores, k: float = IQR_K) -> float:
    """Umbral de anomalía extrema: Q3 + k·IQR de las puntuaciones."""
    q1, q3 = np.percentile(scores, [25, 75])
    return float(q3 + k * (q3 - q1))


def calibrate_threshold(tabla: pd.DataFrame, relative_score,
                        grid=CALIBRATION_GRID):
    """
    Calibra el umbral de anomalía usando la curva de F1.
    Múltiplo k de la valla con mejor F1 por episodio en abril-mayo.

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


# REGÍMENES DE ENTRENAMIENTO
def fit_fixed(tabla: pd.DataFrame, features: list,
              train_end=ANOMALY_TRAIN_END) -> dict:
    """
    Entrena una sola vez con todo lo anterior a `train_end` (febrero).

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
    """
    Reentrenamiento semanal deslizante, con el protocolo de DSAA 2021.
    Se entrena con las últimas `window_weeks` semanas, se puntúa la semana siguiente con su propio umbral, y se avanza una semana. 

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


# DIAGNÓSTICO SIN ETIQUETAS
def weekly_drift(tabla: pd.DataFrame, relative_score) -> pd.Series:
    """Mediana semanal de la puntuación relativa."""
    serie = pd.Series(np.asarray(relative_score), index=tabla[TIMESTAMP_COL])
    return serie.resample("W-MON", label="left", closed="left").median()
