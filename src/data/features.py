"""Construcción de variables derivadas a partir de la telemetría cruda.

El EDA (`notebooks/01_eda.ipynb`) estableció que la fuga de aire no se
manifiesta como un valor anómalo en un sensor, sino como un cambio en la
dinámica de la máquina: el compresor deja de alternar carga y vacío y se
queda comprimiendo de forma continua. Este módulo traduce esa observación
física a variables que un modelo pueda aprender.

Dos reglas gobiernan todo el módulo:

1. **Nada mira al futuro.** Todas las ventanas móviles son hacia atrás. Una
   ventana centrada usaría datos posteriores al instante que se quiere
   clasificar, que es fuga de información disfrazada de estadístico.

2. **Nada cruza un hueco.** El registro tiene 331 interrupciones, la mayor de
   48 horas. Cada ventana se calcula dentro de su tramo continuo, porque
   promediar a través de un corte de dos días mezcla instantes sin relación
   física alguna. Los tramos congelados del registro, en los que llega
   siempre la misma lectura, cuentan como huecos: no son datos.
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

# Ventanas móviles, en minutos. Cubren tres escalas: la reacción inmediata
# (15 min), el ciclo de trabajo típico (1 h) y el comportamiento sostenido
# que delata una fuga instalada (6 h).
DEFAULT_WINDOWS = (15, 60, 360)

# Un minuto contiene seis muestras a 0,1 Hz. Se exige al menos la mitad para
# dar el minuto por válido: por debajo de eso, el porcentaje de tiempo en
# carga se calcularía sobre dos lecturas y no significaría nada.
MIN_SAMPLES_PER_MINUTE = 3

# Separación a partir de la cual se abre un tramo nuevo sobre la rejilla de
# minutos. Dos minutos de silencio ya rompen la continuidad del ciclo.
SEGMENT_GAP_SECONDS = 120

# Historia mínima, en minutos, que se exige a cualquier ventana móvil antes de
# darle valor. Sin este tope, la ventana de 6 h exigía 60 minutos, y un tramo
# más corto quedaba entero sin esa variable y `dropna()` lo borraba de la
# tabla. Así desaparecía la avería del 17 de julio (episodio 16 del experto):
# el tren arranca tras 3 h parado ya averiado, y el tramo dura 48 minutos
# (`notebooks/03_modelo_supervisado.ipynb`, análisis de errores).
# 15 minutos bastan para que termine la recarga normal de un arranque, que
# dura 4 minutos de mediana y 10 en el percentil 90. `None` restaura el
# comportamiento anterior, solo para reproducir la comparación.
MAX_MIN_PERIODS = 15


def aggregate_to_minute(data: pd.DataFrame,
                        min_samples: int = MIN_SAMPLES_PER_MINUTE) -> pd.DataFrame:
    """Agrega la telemetría de 10 s a una rejilla de un minuto.

    Las señales analógicas se promedian y las digitales también: la media de
    una señal binaria es la fracción del minuto que estuvo activa, que es
    justo lo que interesa para medir el ciclo de trabajo.

    Los minutos sin cobertura suficiente se descartan en lugar de imputarse.
    Rellenar un hueco de horas con valores interpolados fabricaría datos que
    nunca existieron, y el modelo aprendería de ellos.

    Antes de promediar se quitan los tramos congelados del registro
    (`mask_frozen_stretches`): unas 170 horas en las que llega una y otra vez
    la misma lectura. Sus minutos se quedan sin lecturas válidas y se
    descartan, así que cada tramo queda como un hueco y `add_segments()` abre
    un tramo continuo nuevo al salir de él.

    Después se anulan las caídas del bloque digital (`mask_digital_dropouts`).
    En MetroPT-3 están todas dentro de los tramos congelados, así que ya no
    anula nada; se conserva como salvaguarda. Cuando se añadió, antes de
    descubrir los tramos congelados, 80 minutos con caídas salían «en vacío»
    en mitad de periodos de carga continua y partían rachas largas: la regla
    `racha_carga >= 60` daba 32 alarmas en abril-julio donde había 13.

    Args:
        data: telemetría cruda, con `timestamp` y las 15 señales.
        min_samples: muestras mínimas para dar el minuto por válido.

    Returns:
        DataFrame en rejilla de minuto con las señales agregadas,
        `n_muestras` y, si venía etiquetado, `failure`.
    """
    # Lo que no son datos se anula antes de promediar: los tramos congelados
    # enteros y, por si acaso, las lecturas con las ocho digitales a cero.
    frame = mask_digital_dropouts(mask_frozen_stretches(data)).set_index(TIMESTAMP_COL)

    agregado = frame[SENSOR_COLS].resample("1min").mean()
    agregado["n_muestras"] = frame[SENSOR_COLS[0]].resample("1min").count()
    digitales_validas = frame[DIGITAL_COLS[0]].resample("1min").count()

    if TARGET_COL in frame.columns:
        # El minuto se marca como fallo si cualquier muestra lo estaba.
        agregado[TARGET_COL] = frame[TARGET_COL].resample("1min").max()

    # El umbral de cobertura se exige a analógicas y digitales por separado:
    # un minuto con las digitales caídas no permite saber si hubo carga.
    agregado = agregado[
        (agregado["n_muestras"] >= min_samples) & (digitales_validas >= min_samples)
    ].copy()

    if TARGET_COL in agregado.columns:
        agregado[TARGET_COL] = agregado[TARGET_COL].astype(int)

    return agregado.reset_index()


def add_segments(data: pd.DataFrame,
                 gap_seconds: int = SEGMENT_GAP_SECONDS) -> pd.DataFrame:
    """Numera los tramos de registro continuo sobre la rejilla de minutos.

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
    """Aplica una ventana móvil hacia atrás dentro de cada tramo continuo.

    `min_periods` se fija en una fracción de la ventana para no descartar el
    principio de cada tramo: un valor calculado sobre menos historia es menos
    fiable, pero sigue siendo cierto — es toda la historia que existe en ese
    tramo. La columna `minutos_en_segmento` deja constancia de ello.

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
    """Variables del ciclo de trabajo del compresor.

    Es la familia más importante del proyecto. Traduce la firma física
    identificada en el EDA: durante una fuga el compresor no alcanza la
    presión de corte, así que nunca vuelve a vacío.

    Por cada ventana se calculan cuatro indicadores:

    - `pct_carga`: porcentaje de tiempo comprimiendo. Ronda el 14 % en
      operación normal y supera el 97 % durante las incidencias.
    - `arranques`: número de entradas en carga. Cuidado con su lectura,
      porque **baja** durante la avería: el compresor no arranca más, deja
      de parar.
    - `racha_max`: minutos consecutivos en carga más largos de la ventana.
      En operación normal el compresor no aguanta más de unos minutos
      seguidos; durante una fuga encadena horas.
    - `duracion_media_ciclo`: minutos en carga por arranque.

    Args:
        data: DataFrame en rejilla de minuto con `segment_id`.
        windows: tamaños de ventana en minutos.

    Returns:
        Copia con las variables de ciclo añadidas.
    """
    data = data.copy()

    # El minuto cuenta como "en carga" si la válvula de salida estuvo abierta
    # más de la mitad del tiempo.
    data["en_carga"] = (data["DV_eletric"] > 0.5).astype(int)

    # Flanco de entrada en carga, sin cruzar tramos.
    previo = data.groupby("segment_id")["en_carga"].shift()
    data["inicio_ciclo"] = ((data["en_carga"] == 1) & (previo == 0)).astype(int)

    # Racha: minutos consecutivos en el estado actual. Se corta tanto al
    # cambiar de estado como al cambiar de tramo.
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

        # Minutos en carga por arranque. Sin arranques en la ventana el
        # cociente no está definido: si además hubo carga todo el rato, el
        # ciclo dura al menos la ventana entera, que es justo el caso de
        # fuga; si no hubo carga, dura cero.
        minutos_carga = pct * window / 100
        data[f"duracion_media_ciclo_{window}min"] = np.where(
            arranques > 0,
            minutos_carga / arranques.replace(0, np.nan),
            np.where(pct > 50, window, 0.0),
        )

    return data


def add_pressure_dynamics(data: pd.DataFrame,
                          windows=(15, 60)) -> pd.DataFrame:
    """Variables de dinámica de presión.

    Una fuga se delata en la velocidad a la que se pierde la presión recién
    generada, más que en el valor absoluto de un manómetro. Se miden la
    caída más brusca de la ventana y la variabilidad de la presión en el
    compresor.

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
    """Media móvil de cada señal sobre la ventana, hacia atrás y por tramo.

    Describe el nivel de una señal en el último periodo en lugar de en el
    instante. Lo necesita el detector de anomalías (`src/models/anomaly.py`):
    las señales instantáneas son multimodales —compresor parado, en vacío o
    en carga—, y un detector entrenado con ellas confunde el estado
    minoritario (la carga) con una anomalía. La media de la última hora
    mezcla los tres estados como lo hace la operación normal.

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
    """Diferencias entre sensores que miden puntos relacionados del circuito.

    `TP3` y `Reservoirs` están solapadas (r = 1,00) porque miden puntos
    contiguos. La información diagnóstica no está en ninguna de las dos por
    separado, sino en que **dejen de coincidir**: eso indicaría una
    obstrucción entre los depósitos y el panel neumático. Por eso se
    conservan ambas y se añade su diferencia.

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
    """Desviación de cada señal respecto a su normalidad reciente.

    Resuelve el problema identificado en el EDA: `Oil_temperature` alcanza un
    AUC de 0,98 en buena parte de forma espuria, porque las cuatro
    incidencias caen entre abril y julio, cuando el aceite trabaja más
    caliente por la temperatura ambiente. Restar la mediana de los días
    anteriores elimina la deriva estacional y deja solo la subida atribuible
    al sobretrabajo del compresor.

    Es preferible a descartar la variable: la temperatura del aceite sí es
    informativa, lo que sobra es su tendencia de fondo.

    La referencia se construye con las medianas de los días **previos**
    (`shift(1)`), nunca con la del día en curso, que contendría la propia
    avería.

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
    """Etiqueta también las horas previas a cada incidencia como positivas.

    Variante para el planteamiento anticipativo: en lugar de detectar la
    fuga en curso, se pide al modelo reconocer el periodo que la precede.

    Conviene manejarla con prudencia. Con solo cuatro incidencias, el valor
    de `horizon_hours` es en buena medida arbitrario y las métricas cambian
    mucho al moverlo, así que cualquier resultado obtenido con esta etiqueta
    debe presentarse indicando el horizonte usado.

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
    """Encadena todas las familias de variables sobre la telemetría cruda.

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
    """Devuelve las columnas utilizables como entrada del modelo.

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
        # Pasos intermedios del cálculo del ciclo: `en_carga` es DV_eletric
        # binarizada y no aporta nada sobre ella, e `inicio_ciclo` solo tiene
        # sentido acumulada en una ventana, no como valor instantáneo.
        "en_carga",
        "inicio_ciclo",
    }
    # Cualquier columna de etiqueta (`failure`, `failure_uci`...) queda fuera
    # por nombre: añadir una etiqueta nueva a la tabla no debe poder colarla
    # como variable de entrada, que sería fuga de información directa.
    return [
        c for c in data.columns
        if c not in excluidas and not c.startswith("failure")
    ]
