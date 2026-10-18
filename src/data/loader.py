"""Carga, etiquetado y control de continuidad temporal del dataset MetroPT-3.

Estas funciones son la única fuente de verdad para construir la etiqueta de
fallo y para decidir qué lecturas no son datos: el EDA, el cálculo de
variables y la ingesta a SQL Server importan de aquí, de modo que ningún
módulo pueda etiquetar ni filtrar de forma distinta.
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
    """Carga el CSV, parsea el timestamp y ordena cronológicamente.

    Elimina la columna de índice ("Unnamed: 0") que arrastra el fichero
    original de UCI.

    Args:
        path: ruta al CSV. Por defecto, la declarada en `src.config`.

    Returns:
        DataFrame ordenado por timestamp, con el índice reiniciado.
    """
    data = pd.read_csv(path or DATA_CSV)
    data = data.loc[:, ~data.columns.str.contains(r"^Unnamed")]
    data[TIMESTAMP_COL] = pd.to_datetime(data[TIMESTAMP_COL])
    return data.sort_values(TIMESTAMP_COL).reset_index(drop=True)


def label_failures(data: pd.DataFrame, windows=None) -> pd.DataFrame:
    """Añade las columnas `failure` (0/1) y `failure_type`.

    El dataset no incluye variable objetivo: se construye marcando las filas
    que caen dentro de las ventanas de fallo.

    Args:
        data: DataFrame con columna `timestamp`.
        windows: ventanas a usar como etiqueta, tuplas cuyos tres primeros
            campos son (inicio, fin, tipo). Por defecto, las cuatro de UCI
            (`FAILURE_WINDOWS`). Para las 21 del experto de la operadora,
            pasar `EXPERT_FAILURE_WINDOWS`.

    Returns:
        Copia del DataFrame con las dos columnas nuevas.
    """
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
    """Funde las ventanas de fallo consecutivas en episodios.

    El informe del experto parte en varias filas una misma avería cuando
    cruza la medianoche: #16 acaba el 5 de junio a las 23:59 y #17 empieza el
    6 a las 00:00. Evaluar por episodio con las ventanas sin fundir contaría
    tres aciertos donde solo hubo una avería, e inflaría el recall.

    Args:
        windows: tuplas (inicio, fin, ...) ordenadas o no.
        max_gap_minutes: separación máxima entre el fin de una ventana y el
            inicio de la siguiente para considerarlas la misma. Con 1 minuto
            solo se unen los cortes de medianoche (23:59 → 00:00).

    Returns:
        Lista de tuplas (inicio, fin, n_ventanas) como Timestamp, ordenada.
    """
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
    """Localiza las interrupciones en la telemetría.

    El registro no es continuo: hay paradas de la unidad y cortes de la
    adquisición. Importa detectarlas porque cualquier ventana móvil
    (`rolling`) que cruce un hueco mezcla instantes separados por horas.

    Args:
        data: DataFrame ordenado por timestamp.
        threshold_seconds: separación mínima para considerarlo un hueco.

    Returns:
        DataFrame con inicio, fin y duración en horas de cada hueco,
        ordenado de mayor a menor.
    """
    delta = data[TIMESTAMP_COL].diff().dt.total_seconds()
    mask = delta > threshold_seconds

    # `diff` compara cada muestra con la anterior, así que la marca temporal
    # que sobrevive al filtro es la de REANUDACIÓN del registro: el hueco
    # empieza `delta` segundos antes.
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
    """Anula las lecturas digitales de las caídas del bloque de adquisición.

    En 10.226 lecturas (0,67 % del registro) las ocho señales digitales leen
    0 a la vez. No es un estado físico: con todas a cero, `COMP` diría que el
    compresor admite aire y `DV_eletric` que no comprime. Todas caen dentro
    de los tramos congelados del registro (`notebooks/01_eda.ipynb`, sección
    2.4): unas 170 horas en las que el sistema de adquisición repite la misma
    lectura cada 12 segundos, y una de cada cinco sale con las digitales a
    cero.

    Tratarlas como ceros haría creer que el compresor está en vacío. Se
    marcan como nulas, y las analógicas de esas mismas lecturas se conservan.

    Desde que el cálculo de variables quita los tramos congelados enteros
    (`mask_frozen_stretches()`), en MetroPT-3 esta función ya no anula nada
    allí. Se conserva porque la ingesta a SQL la usa (la base guarda la
    telemetría tal como llega, con estas lecturas anuladas) y como
    salvaguarda: una lectura así nunca es un estado del compresor.

    Args:
        data: DataFrame con las columnas digitales.

    Returns:
        Copia con las digitales a NaN en las muestras de caída.
    """
    data = data.copy()
    caida = (data[DIGITAL_COLS] == 0).all(axis=1)
    data.loc[caida, DIGITAL_COLS] = np.nan
    return data


def find_frozen_readings(data: pd.DataFrame,
                         min_readings: int = FROZEN_MIN_READINGS) -> pd.Series:
    """Marca las lecturas de los tramos congelados del registro.

    En nueve tramos, unas 170 horas (el 3,4 % de las lecturas), el sistema de
    adquisición repite la misma lectura cada 12 segundos en lugar de medir
    cada 10: las siete analógicas no cambian durante horas, las torres no se
    turnan y una de cada cinco lecturas sale con las ocho digitales a cero
    (`notebooks/01_eda.ipynb`, sección 2.4). No son datos del compresor.

    Se buscan como rachas de al menos `min_readings` lecturas seguidas con las
    siete analógicas idénticas a la anterior. La primera lectura de cada
    racha, la que se repite después, también forma parte del tramo. Con datos
    reales no hay término medio: fuera de los tramos, las siete analógicas
    nunca repiten más de una lectura seguida. El resultado es el mismo con
    las analógicas a cuatro decimales, como las guarda la base.

    Args:
        data: telemetría cruda, ordenada por timestamp.
        min_readings: longitud mínima de la racha.

    Returns:
        Serie booleana alineada con `data`, True en las lecturas congeladas.
    """
    iguales = (data[ANALOG_COLS].diff() == 0).all(axis=1)
    racha = (iguales != iguales.shift()).cumsum()
    congelado = iguales & (iguales.groupby(racha).transform("size") >= min_readings)
    return congelado | congelado.shift(-1, fill_value=False)


def frozen_stretches(data: pd.DataFrame,
                     min_readings: int = FROZEN_MIN_READINGS) -> pd.DataFrame:
    """Los tramos congelados del registro, uno por fila.

    `detectable` es la lectura con la que la racha llega a `min_readings`
    repeticiones: antes de ella nadie podría saber que el registro está
    congelado. La API la usa para avisar sin mirar el futuro.

    Args:
        data: telemetría cruda, ordenada por timestamp.
        min_readings: longitud mínima de la racha (`find_frozen_readings`).

    Returns:
        DataFrame con `inicio`, `detectable`, `fin` y `lecturas` de cada tramo.
    """
    congelado = find_frozen_readings(data, min_readings)
    bloque = (congelado != congelado.shift()).cumsum()
    ts = data[TIMESTAMP_COL]
    filas = [{"inicio": t.iloc[0], "detectable": t.iloc[min(min_readings, len(t) - 1)],
              "fin": t.iloc[-1], "lecturas": len(t)}
             for _, t in ts[congelado].groupby(bloque[congelado])]
    return pd.DataFrame(filas, columns=["inicio", "detectable", "fin", "lecturas"])


def mask_frozen_stretches(data: pd.DataFrame) -> pd.DataFrame:
    """Anula las quince señales en los tramos congelados del registro.

    Las filas se conservan, para que las etiquetas sigan contando igual; las
    señales pasan a nulas, como si la lectura no hubiera llegado. Al agregar
    a un minuto (`src/data/features.py`), esos minutos se quedan sin lecturas
    válidas y se descartan: cada tramo congelado se trata como un hueco del
    registro, y ninguna ventana móvil lo cruza.

    Args:
        data: telemetría cruda, ordenada por timestamp.

    Returns:
        Copia con las señales a NaN en las lecturas congeladas.
    """
    data = data.copy()
    data.loc[find_frozen_readings(data), SENSOR_COLS] = np.nan
    return data


def add_segment_id(data: pd.DataFrame, threshold_seconds: int = 60) -> pd.DataFrame:
    """Numera los tramos de registro continuo.

    Cada corte mayor que `threshold_seconds` abre un `segment_id` nuevo. Las
    variables temporales (medias móviles, derivadas) deben calcularse
    agrupando por este identificador para no propagar valores a través de un
    hueco de horas.

    Args:
        data: DataFrame ordenado por timestamp.
        threshold_seconds: separación mínima para abrir un tramo nuevo.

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
        Diccionario con rango, mediana de muestreo, días de calendario
        abarcados y días con datos efectivos.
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
