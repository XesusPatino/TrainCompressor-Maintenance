"""Carga, etiquetado y control de continuidad temporal del dataset MetroPT-3.

Estas funciones son la unica fuente de verdad para construir la etiqueta de
fallo: el EDA, el entrenamiento y la futura ingesta a SQL Server importan de
aqui, de modo que ningun modulo pueda etiquetar de forma distinta.
"""

from __future__ import annotations

import pandas as pd

from src.config import (
    DATA_CSV,
    FAILURE_WINDOWS,
    SAMPLING_SECONDS,
    TIMESTAMP_COL,
)


def load_data(path=None) -> pd.DataFrame:
    """Carga el CSV, parsea el timestamp y ordena cronologicamente.

    Elimina la columna de indice ("Unnamed: 0") que arrastra el fichero
    original de UCI.

    Args:
        path: ruta al CSV. Por defecto, la declarada en `src.config`.

    Returns:
        DataFrame ordenado por timestamp, con el indice reiniciado.
    """
    data = pd.read_csv(path or DATA_CSV)
    data = data.loc[:, ~data.columns.str.contains(r"^Unnamed")]
    data[TIMESTAMP_COL] = pd.to_datetime(data[TIMESTAMP_COL])
    return data.sort_values(TIMESTAMP_COL).reset_index(drop=True)


def label_failures(data: pd.DataFrame) -> pd.DataFrame:
    """Anade las columnas `failure` (0/1) y `failure_type`.

    El dataset no incluye variable objetivo: se construye marcando las filas
    que caen dentro de las ventanas de mantenimiento documentadas.

    Args:
        data: DataFrame con columna `timestamp`.

    Returns:
        Copia del DataFrame con las dos columnas nuevas.
    """
    data = data.copy()
    data["failure"] = 0
    data["failure_type"] = "normal"
    for start, end, failure_type in FAILURE_WINDOWS:
        mask = (data[TIMESTAMP_COL] >= start) & (data[TIMESTAMP_COL] <= end)
        data.loc[mask, "failure"] = 1
        data.loc[mask, "failure_type"] = failure_type
    return data


def find_time_gaps(data: pd.DataFrame, threshold_seconds: int = 60) -> pd.DataFrame:
    """Localiza las interrupciones en la telemetria.

    El registro no es continuo: hay paradas de la unidad y cortes de la
    adquisicion. Importa detectarlas porque cualquier ventana movil
    (`rolling`) que cruce un hueco mezcla instantes separados por horas.

    Args:
        data: DataFrame ordenado por timestamp.
        threshold_seconds: separacion minima para considerarlo un hueco.

    Returns:
        DataFrame con inicio, fin y duracion en horas de cada hueco,
        ordenado de mayor a menor.
    """
    delta = data[TIMESTAMP_COL].diff().dt.total_seconds()
    mask = delta > threshold_seconds
    gaps = pd.DataFrame(
        {
            "gap_start": data.loc[mask, TIMESTAMP_COL].shift(0).values,
            "seconds": delta[mask].values,
        }
    )
    gaps["gap_end"] = gaps["gap_start"]
    gaps["gap_start"] = gaps["gap_end"] - pd.to_timedelta(gaps["seconds"], unit="s")
    gaps["hours"] = gaps["seconds"] / 3600
    return gaps[["gap_start", "gap_end", "hours"]].sort_values(
        "hours", ascending=False
    ).reset_index(drop=True)


def add_segment_id(data: pd.DataFrame, threshold_seconds: int = 60) -> pd.DataFrame:
    """Numera los tramos de registro continuo.

    Cada corte mayor que `threshold_seconds` abre un `segment_id` nuevo. Las
    features temporales (medias moviles, derivadas) deben calcularse
    agrupando por este identificador para no propagar valores a traves de un
    hueco de horas.

    Args:
        data: DataFrame ordenado por timestamp.
        threshold_seconds: separacion minima para abrir un tramo nuevo.

    Returns:
        Copia del DataFrame con la columna `segment_id`.
    """
    data = data.copy()
    delta = data[TIMESTAMP_COL].diff().dt.total_seconds()
    data["segment_id"] = (delta > threshold_seconds).cumsum().astype(int)
    return data


def describe_sampling(data: pd.DataFrame) -> dict:
    """Resume la cobertura temporal real frente al calendario.

    Returns:
        Diccionario con rango, mediana de muestreo, dias de calendario
        abarcados y dias con datos efectivos.
    """
    delta = data[TIMESTAMP_COL].diff().dt.total_seconds().dropna()
    span = data[TIMESTAMP_COL].max() - data[TIMESTAMP_COL].min()
    return {
        "inicio": data[TIMESTAMP_COL].min(),
        "fin": data[TIMESTAMP_COL].max(),
        "muestreo_mediano_s": float(delta.median()),
        "dias_calendario": span.total_seconds() / 86400,
        "dias_con_datos": len(data) * SAMPLING_SECONDS / 86400,
    }
