"""
Carga, etiquetado y control de continuidad temporal del dataset MetroPT-3.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import (
    ANALOG_COLS,
    DATA_CSV,
    DIGITAL_COLS,
    FAILURE_WINDOWS,
    FROZEN_MIN_READINGS,
    SAMPLING_SECONDS,
    SENSOR_COLS,
    TIMESTAMP_COL,
)


def load_data(path=None) -> pd.DataFrame:
    """Carga el CSV, parsea el timestamp y ordena cronológicamente."""
    data = pd.read_csv(path or DATA_CSV)
    data = data.loc[:, ~data.columns.str.contains(r"^Unnamed")]
    data[TIMESTAMP_COL] = pd.to_datetime(data[TIMESTAMP_COL])
    return data.sort_values(TIMESTAMP_COL).reset_index(drop=True)


def label_failures(data: pd.DataFrame, windows=None) -> pd.DataFrame:
    """Añade las columnas `failure` (0/1) y `failure_type`."""
    if windows is None:
        windows = FAILURE_WINDOWS

    data = data.copy()
    data["failure"] = 0
    data["failure_type"] = "normal"
    for start, end, failure_type, *_ in windows:
        mask = (data[TIMESTAMP_COL] >= start) & (data[TIMESTAMP_COL] <= end)
        data.loc[mask, "failure"] = 1
        data.loc[mask, "failure_type"] = failure_type
    return data


def merge_contiguous_windows(windows, max_gap_minutes: int = 1) -> list:
    """Une las ventanas partidas a medianoche: 21 ventanas, 16 episodios."""
    ordenadas = sorted(
        (pd.Timestamp(w[0]), pd.Timestamp(w[1])) for w in windows
    )
    hueco = pd.Timedelta(minutes=max_gap_minutes)

    episodios = []
    inicio, fin = ordenadas[0]
    n = 1
    for sig_inicio, sig_fin in ordenadas[1:]:
        if sig_inicio - fin <= hueco:
            fin = max(fin, sig_fin)
            n += 1
        else:
            episodios.append((inicio, fin, n))
            inicio, fin, n = sig_inicio, sig_fin, 1
    episodios.append((inicio, fin, n))
    return episodios


def find_time_gaps(data: pd.DataFrame, threshold_seconds: int = 60) -> pd.DataFrame:
    """Lista los huecos del registro de más de un minuto."""
    delta = data[TIMESTAMP_COL].diff().dt.total_seconds()
    mask = delta > threshold_seconds

    # `diff` compara cada muestra con la anterior
    resumed_at = data.loc[mask, TIMESTAMP_COL].reset_index(drop=True)
    seconds = delta[mask].reset_index(drop=True)

    gaps = pd.DataFrame(
        {
            "gap_start": resumed_at - pd.to_timedelta(seconds, unit="s"),
            "gap_end": resumed_at,
            "hours": seconds / 3600,
        }
    )
    return gaps.sort_values("hours", ascending=False).reset_index(drop=True)


def mask_digital_dropouts(data: pd.DataFrame) -> pd.DataFrame:
    """Anula las lecturas con las ocho digitales a cero. Todas caen dentro de los tramos congelados, así que en las variables ya no anula nada."""
    data = data.copy()
    caida = (data[DIGITAL_COLS] == 0).all(axis=1)
    data.loc[caida, DIGITAL_COLS] = np.nan
    return data


def find_frozen_readings(data: pd.DataFrame,
                         min_readings: int = FROZEN_MIN_READINGS) -> pd.Series:
    """Marca las lecturas de los tramos congelados: 30 o más seguidas con las siete analógicas idénticas."""
    iguales = (data[ANALOG_COLS].diff() == 0).all(axis=1)
    racha = (iguales != iguales.shift()).cumsum()
    congelado = iguales & (iguales.groupby(racha).transform("size") >= min_readings)
    return congelado | congelado.shift(-1, fill_value=False)


def frozen_stretches(data: pd.DataFrame,
                     min_readings: int = FROZEN_MIN_READINGS) -> pd.DataFrame:
    """Un tramo congelado por fila, con inicio, fin y desde cuándo se puede detectar."""
    congelado = find_frozen_readings(data, min_readings)
    bloque = (congelado != congelado.shift()).cumsum()
    ts = data[TIMESTAMP_COL]
    filas = [{"inicio": t.iloc[0], "detectable": t.iloc[min(min_readings, len(t) - 1)],
              "fin": t.iloc[-1], "lecturas": len(t)}
             for _, t in ts[congelado].groupby(bloque[congelado])]
    return pd.DataFrame(filas, columns=["inicio", "detectable", "fin", "lecturas"])


def mask_frozen_stretches(data: pd.DataFrame) -> pd.DataFrame:
    """Pone a nulo las 15 señales en esos tramos; las filas se quedan, para que las etiquetas cuenten igual."""
    data = data.copy()
    data.loc[find_frozen_readings(data), SENSOR_COLS] = np.nan
    return data


def add_segment_id(data: pd.DataFrame, threshold_seconds: int = 60) -> pd.DataFrame:
    """Numera los tramos de registro continuo."""
    data = data.copy()
    delta = data[TIMESTAMP_COL].diff().dt.total_seconds()
    data["segment_id"] = (delta > threshold_seconds).cumsum().astype(int)
    return data


def describe_sampling(data: pd.DataFrame) -> dict:
    """Rango, muestreo y días con datos."""
    delta = data[TIMESTAMP_COL].diff().dt.total_seconds().dropna()
    span = data[TIMESTAMP_COL].max() - data[TIMESTAMP_COL].min()
    return {
        "inicio": data[TIMESTAMP_COL].min(),
        "fin": data[TIMESTAMP_COL].max(),
        "muestreo_mediano_s": float(delta.median()),
        "dias_calendario": span.total_seconds() / 86400,
        "dias_con_datos": len(data) * SAMPLING_SECONDS / 86400,
    }
