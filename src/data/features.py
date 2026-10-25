"""
Construcción de variables derivadas.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import (
    ANALOG_COLS,
    DIGITAL_COLS,
    FAILURE_WINDOWS,
    SENSOR_COLS,
    TARGET_COL,
    TIMESTAMP_COL,
)
from src.data.loader import mask_digital_dropouts, mask_frozen_stretches

# Ventanas móviles, en minutos. Cubren tres escalas: la reacción inmediata (15 min), el ciclo de trabajo (1 h) y el comportamiento sostenido (6 h).
DEFAULT_WINDOWS = (15, 60, 360)

# Un minuto contiene seis muestras a 0,1 Hz. Se exige al menos la mitad para dar el minuto por válido.
MIN_SAMPLES_PER_MINUTE = 3

# Separación a partir de la cual se abre un tramo nuevo sobre la rejilla de minutos. 
SEGMENT_GAP_SECONDS = 120

# Historia mínima, en minutos, que se exige a cualquier ventana móvil antes de darle valor. 
MAX_MIN_PERIODS = 15


def aggregate_to_minute(data: pd.DataFrame,
                        min_samples: int = MIN_SAMPLES_PER_MINUTE) -> pd.DataFrame:
    """
    Agrega la telemetría de 10 s a una rejilla de un minuto.
    
    Args:
        data: telemetría cruda, con `timestamp` y las 15 señales.
        min_samples: muestras mínimas para dar el minuto por válido.

    Returns:
        DataFrame en rejilla de minuto con las señales agregadas,
        `n_muestras` y, si venía etiquetado, `failure`.
    """
    # Lo que no son datos se anula antes de promediar.
    frame = mask_digital_dropouts(mask_frozen_stretches(data)).set_index(TIMESTAMP_COL)

    agregado = frame[SENSOR_COLS].resample("1min").mean()
    agregado["n_muestras"] = frame[SENSOR_COLS[0]].resample("1min").count()
    digitales_validas = frame[DIGITAL_COLS[0]].resample("1min").count()

    if TARGET_COL in frame.columns:
        # El minuto se marca como fallo si cualquier muestra lo estaba.
        agregado[TARGET_COL] = frame[TARGET_COL].resample("1min").max()

    # El umbral de cobertura se exige a analógicas y digitales por separado..
    agregado = agregado[
        (agregado["n_muestras"] >= min_samples) & (digitales_validas >= min_samples)
    ].copy()

    if TARGET_COL in agregado.columns:
        agregado[TARGET_COL] = agregado[TARGET_COL].astype(int)

    return agregado.reset_index()


def add_segments(data: pd.DataFrame,
                 gap_seconds: int = SEGMENT_GAP_SECONDS) -> pd.DataFrame:
    """
    Numera los tramos de registro continuo sobre la rejilla de minutos.

    Args:
        data: DataFrame agregado, ordenado por `timestamp`.
        gap_seconds: separación que abre un tramo nuevo.

    Returns:
        Copia con `segment_id` y `minutos_en_segmento`, esta última útil para
        saber cuánta historia respalda cada ventana móvil.
    """
    data = data.copy()
    delta = data[TIMESTAMP_COL].diff().dt.total_seconds()
    data["segment_id"] = (delta > gap_seconds).cumsum().astype(int)
    data["minutos_en_segmento"] = data.groupby("segment_id").cumcount()
    return data


def _rolling(data: pd.DataFrame, column: str, window: int, func: str) -> pd.Series:
    """
    Aplica una ventana móvil hacia atrás dentro de cada tramo continuo.

    Args:
        data: DataFrame con `segment_id`.
        column: columna sobre la que aplicar la ventana.
        window: tamaño de la ventana en minutos.
        func: agregación de pandas ("mean", "sum", "max", "min", "std").

    Returns:
        Serie alineada con el índice de `data`.
    """
    min_periods = max(5, window // 6)
    if MAX_MIN_PERIODS is not None:
        min_periods = min(min_periods, MAX_MIN_PERIODS)
    resultado = (
        data.groupby("segment_id")[column]
        .rolling(window, min_periods=min_periods)
        .agg(func)
    )
    return resultado.reset_index(level=0, drop=True)


def add_cycle_features(data: pd.DataFrame,
                       windows=DEFAULT_WINDOWS) -> pd.DataFrame:
    """
    Variables del ciclo de trabajo del compresor.

    Args:
        data: DataFrame en rejilla de minuto con `segment_id`.
        windows: tamaños de ventana en minutos.

    Returns:
        Copia con las variables de ciclo añadidas.
    """
    data = data.copy()

    # El minuto cuenta como "en carga" si la válvula de salida estuvo abierta más de la mitad del tiempo.
    data["en_carga"] = (data["DV_eletric"] > 0.5).astype(int)

    # Flanco de entrada en carga, sin cruzar tramos.
    previo = data.groupby("segment_id")["en_carga"].shift()
    data["inicio_ciclo"] = ((data["en_carga"] == 1) & (previo == 0)).astype(int)

    # Racha: minutos consecutivos en el estado actual.
    cambio = (
        (data["en_carga"] != data["en_carga"].shift())
        | (data["segment_id"] != data["segment_id"].shift())
    )
    data["racha_carga"] = (
        data.groupby(cambio.cumsum()).cumcount() + 1
    ).where(data["en_carga"] == 1, 0)

    for window in windows:
        pct = _rolling(data, "en_carga", window, "mean") * 100
        arranques = _rolling(data, "inicio_ciclo", window, "sum")

        data[f"pct_carga_{window}min"] = pct
        data[f"arranques_{window}min"] = arranques
        data[f"racha_max_{window}min"] = _rolling(data, "racha_carga", window, "max")

        # Minutos en carga por arranque. 
        minutos_carga = pct * window / 100
        data[f"duracion_media_ciclo_{window}min"] = np.where(
            arranques > 0,
            minutos_carga / arranques.replace(0, np.nan),
            np.where(pct > 50, window, 0.0),
        )

    return data


def add_pressure_dynamics(data: pd.DataFrame,
                          windows=(15, 60)) -> pd.DataFrame:
    """
    Variables de dinámica de presión.

    Args:
        data: DataFrame en rejilla de minuto con `segment_id`.
        windows: tamaños de ventana en minutos.

    Returns:
        Copia con las variables de dinámica añadidas.
    """
    data = data.copy()

    for col in ("TP2", "TP3", "Reservoirs"):
        data[f"delta_{col}"] = data.groupby("segment_id")[col].diff()

    for window in windows:
        # Caída máxima: el mínimo de la derivada, cambiado de signo para que
        # un valor alto signifique "se pierde presión deprisa".
        data[f"caida_max_TP3_{window}min"] = -_rolling(
            data, "delta_TP3", window, "min"
        )
        data[f"std_TP2_{window}min"] = _rolling(data, "TP2", window, "std")
        data[f"media_corriente_{window}min"] = _rolling(
            data, "Motor_current", window, "mean"
        )

    return data


def add_window_means(data: pd.DataFrame, columns, window: int = 60) -> pd.DataFrame:
    """
    Media móvil de cada señal sobre la ventana, hacia atrás y por tramo.
    
    Args:
        data: DataFrame en rejilla de minuto con `segment_id`.
        columns: señales a promediar.
        window: tamaño de la ventana en minutos.

    Returns:
        Copia con una columna `media_<señal>_<window>min` por señal.
    """
    data = data.copy()
    for col in columns:
        data[f"media_{col}_{window}min"] = _rolling(data, col, window, "mean")
    return data


def add_physical_relations(data: pd.DataFrame) -> pd.DataFrame:
    """
    Diferencias entre sensores que miden puntos relacionados del circuito.

    Args:
        data: DataFrame en rejilla de minuto.

    Returns:
        Copia con las relaciones añadidas.
    """
    data = data.copy()
    data["dif_TP3_Reservoirs"] = data["TP3"] - data["Reservoirs"]
    data["dif_H1_TP2"] = data["H1"] - data["TP2"]
    return data


def add_baseline_deviation(data: pd.DataFrame,
                           columns=None,
                           days: int = 7) -> pd.DataFrame:
    """
    Desviación de cada señal respecto a su normalidad reciente.

    Args:
        data: DataFrame en rejilla de minuto.
        columns: señales a corregir. Por defecto, las analógicas.
        days: días de la ventana de referencia.

    Returns:
        Copia con una columna `<señal>_vs_base` por cada señal tratada.
    """
    data = data.copy()
    columns = list(columns or ANALOG_COLS)

    dia = data[TIMESTAMP_COL].dt.floor("D")
    mediana_diaria = data.groupby(dia)[columns].median()

    referencia = (
        mediana_diaria.rolling(days, min_periods=2).median().shift(1)
    ).add_suffix("_ref")

    data["_dia"] = dia
    data = data.merge(referencia, left_on="_dia", right_index=True, how="left")

    for col in columns:
        data[f"{col}_vs_base"] = data[col] - data[f"{col}_ref"]

    return data.drop(columns=["_dia"] + [f"{c}_ref" for c in columns])


def label_prefailure(data: pd.DataFrame, horizon_hours: int = 24) -> pd.DataFrame:
    """
    Etiqueta también las horas previas a cada incidencia como positivas.

    Args:
        data: DataFrame con `timestamp`.
        horizon_hours: horas previas a marcar como positivas.

    Returns:
        Copia con la columna `failure_pre`.
    """
    data = data.copy()
    data["failure_pre"] = 0

    for inicio, fin, _ in FAILURE_WINDOWS:
        desde = pd.Timestamp(inicio) - pd.Timedelta(hours=horizon_hours)
        mascara = (data[TIMESTAMP_COL] >= desde) & (data[TIMESTAMP_COL] <= fin)
        data.loc[mascara, "failure_pre"] = 1

    return data


def build_feature_table(data: pd.DataFrame,
                        windows=DEFAULT_WINDOWS,
                        dropna: bool = True) -> pd.DataFrame:
    """
    Encadena todas las familias de variables sobre la telemetría cruda.

    Args:
        data: telemetría cruda ya etiquetada (`load_data` + `label_failures`).
        windows: ventanas móviles en minutos.
        dropna: si True, descarta las filas con variables incompletas, que
            son las del arranque de cada tramo y los dos primeros días
            (sin referencia de siete días todavía).

    Returns:
        Tabla de variables lista para el modelado.
    """
    tabla = aggregate_to_minute(data)
    tabla = add_segments(tabla)
    tabla = add_cycle_features(tabla, windows=windows)
    tabla = add_pressure_dynamics(tabla)
    tabla = add_physical_relations(tabla)
    tabla = add_baseline_deviation(tabla)

    if dropna:
        tabla = tabla.dropna().reset_index(drop=True)

    return tabla


def feature_columns(data: pd.DataFrame) -> list:
    """
    Devuelve las columnas utilizables como entrada del modelo.

    Excluye la marca temporal, las etiquetas y las columnas auxiliares de
    control (identificador de tramo, cobertura), que describen el proceso de
    construcción y no el estado de la máquina.

    Args:
        data: tabla de variables.

    Returns:
        Lista de nombres de columna.
    """
    excluidas = {
        TIMESTAMP_COL,
        TARGET_COL,
        "failure_pre",
        "failure_type",
        "segment_id",
        "n_muestras",
        "minutos_en_segmento",
        "en_carga",
        "inicio_ciclo",
    }

    return [
        c for c in data.columns
        if c not in excluidas and not c.startswith("failure")
    ]
