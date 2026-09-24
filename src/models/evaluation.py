"""Evaluación por episodio, según el protocolo que fijó la operadora del metro.

Metro do Porto estableció que una avería debe detectarse **al menos dos horas
antes de que el tren quede fuera de servicio**, y propuso evaluar a nivel de
intervalo (Veloso et al., *Scientific Data* 9:764, 2022):

    TP  el intervalo predicho se solapa con un intervalo de fallo observado
    FP  el intervalo predicho no se solapa con ninguno
    FN  hay un fallo observado que ningún intervalo predicho cubre

Por qué esto sustituye a las métricas por muestra como criterio principal:
con unos 246.000 minutos y solo cuatro episodios, una métrica por muestra mide
sobre todo si el modelo reconoce que un minuto pertenece a un bloque
homogéneo largo. Como ese bloque dura horas, el AUC se satura por encima de
0,98 con casi cualquier variable —lo comprobamos en `02_features.ipynb`— y
deja de distinguir entre un modelo bueno y uno excelente.

La pregunta de mantenimiento es otra: ¿se detectó el episodio?, ¿cuántas
falsas alarmas genera al mes?, ¿con cuánto margen avisó? Eso es lo que
miden estas funciones.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import (
    ALARM_MERGE_GAP_MINUTES,
    ALARM_MIN_DURATION_MINUTES,
    FAILURE_WINDOWS,
    MAINTENANCE_TIMES,
    REQUIRED_LEAD_HOURS,
)


def mask_to_episodes(timestamps, mask,
                     merge_gap_minutes: int = ALARM_MERGE_GAP_MINUTES,
                     min_duration_minutes: int = ALARM_MIN_DURATION_MINUTES) -> list:
    """Convierte una serie de predicciones binarias en episodios de alarma.

    Un modelo rara vez emite un bloque limpio: alterna positivos y negativos
    en el borde del episodio. Sin agrupar, cada parpadeo contaría como una
    falsa alarma distinta y la precisión saldría artificialmente baja.

    Los dos parámetros definen la **política de alarma**, no el modelo, y
    deben declararse al presentar resultados:

    - `merge_gap_minutes`: huecos más cortos que esto no rompen el episodio.
    - `min_duration_minutes`: episodios más cortos se descartan por ruido.

    Por defecto, la política común del proyecto (`ALARM_MERGE_GAP_MINUTES`,
    `ALARM_MIN_DURATION_MINUTES` en `src/config.py`). Hasta el 24/09/2026
    los valores por defecto eran 30 y 5, distintos de la política declarada;
    no afectó a ningún resultado porque todas las llamadas los pasaban
    explícitamente.

    Args:
        timestamps: marcas temporales, ordenadas.
        mask: array booleano de predicciones positivas.
        merge_gap_minutes: separación máxima para fundir dos episodios.
        min_duration_minutes: duración mínima para considerar una alarma.

    Returns:
        Lista de tuplas (inicio, fin) como Timestamp.
    """
    timestamps = pd.DatetimeIndex(pd.Series(timestamps).values)
    mask = np.asarray(mask).astype(bool)

    if not mask.any():
        return []

    activos = timestamps[mask]
    episodios = []
    inicio = activos[0]
    anterior = activos[0]

    for actual in activos[1:]:
        if (actual - anterior) > pd.Timedelta(minutes=merge_gap_minutes):
            episodios.append((inicio, anterior))
            inicio = actual
        anterior = actual
    episodios.append((inicio, anterior))

    minimo = pd.Timedelta(minutes=min_duration_minutes)
    return [(a, b) for a, b in episodios if (b - a) >= minimo]


def evaluate_episodes(predicted: list, observed=None) -> dict:
    """Aplica el protocolo de la operadora sobre listas de intervalos.

    Un fallo observado cuenta como detectado si **algún** intervalo predicho
    se solapa con él. Varios intervalos predichos sobre el mismo fallo no
    cuentan como aciertos adicionales: lo que importa es si se detectó el
    episodio, no cuántas veces.

    Args:
        predicted: lista de tuplas (inicio, fin) predichas.
        observed: ventanas de fallo reales. Por defecto, las documentadas.

    Returns:
        Diccionario con TP, FP, FN, recall, precisión y F1.
    """
    if observed is None:
        observed = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b, _ in FAILURE_WINDOWS]
    else:
        observed = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b, *_ in observed]

    def solapan(x, y):
        return x[0] <= y[1] and y[0] <= x[1]

    detectados = [obs for obs in observed
                  if any(solapan(pred, obs) for pred in predicted)]
    con_solape = [pred for pred in predicted
                  if any(solapan(pred, obs) for obs in observed)]

    tp = len(detectados)
    fn = len(observed) - tp
    fp = len(predicted) - len(con_solape)

    recall = tp / (tp + fn) if (tp + fn) else float("nan")
    precision = tp / (tp + fp) if (tp + fp) else float("nan")
    f1 = (2 * precision * recall / (precision + recall)
          if precision and recall and not np.isnan(precision) else 0.0)

    return {
        "TP": tp, "FP": fp, "FN": fn,
        "recall": recall, "precision": precision, "f1": f1,
        "n_alarmas": len(predicted),
    }


def detection_lead_time(predicted: list, observed=None,
                        maintenance=None) -> pd.DataFrame:
    """Margen de aviso de cada incidencia respecto a la intervención.

    Es la métrica que de verdad decide si el sistema sirve: la operadora no
    necesita saber que hubo una fuga, necesita tiempo para retirar el tren
    antes de que deje de ser operativo.

    Se mide contra la **intervención de mantenimiento**, no contra el inicio
    de la ventana de avería. El inicio de la ventana es cuando el fallo se
    manifiesta; la intervención es cuando el tren sale de servicio, que es la
    referencia que fijó la empresa.

    Args:
        predicted: lista de tuplas (inicio, fin) predichas.
        observed: ventanas de fallo reales, tuplas (inicio, fin, ...). Por
            defecto, las cuatro de UCI.
        maintenance: momentos de intervención, uno por ventana y en el mismo
            orden. Por defecto, los de config, que solo corresponden a las
            ventanas de UCI.

    Returns:
        DataFrame con una fila por incidencia: instante de detección, margen
        respecto a la intervención y si cumple el requisito de dos horas.

    Raises:
        ValueError: si se pasan ventanas sin sus intervenciones, o si no hay
            una intervención por ventana.
    """
    # Cada ventana se empareja con su intervención por posición. Antes del
    # 24/09/2026, pasar otras ventanas (p. ej. las del experto) sin sus
    # intervenciones emparejaba en silencio las cuatro primeras con las
    # fechas de UCI y daba márgenes falsos. Ahora es un error explícito.
    if observed is None:
        observed = FAILURE_WINDOWS
        if maintenance is None:
            maintenance = MAINTENANCE_TIMES
    elif maintenance is None:
        raise ValueError(
            "Con ventanas propias hay que pasar sus intervenciones: las de "
            "config solo corresponden a las cuatro averías de UCI."
        )
    observed = [(w[0], w[1]) for w in observed]
    if len(observed) != len(maintenance):
        raise ValueError(
            f"{len(observed)} ventanas y {len(maintenance)} intervenciones: "
            "hace falta una intervención por ventana."
        )

    filas = []
    for i, ((inicio, fin), intervencion) in enumerate(zip(observed, maintenance), 1):
        inicio = pd.Timestamp(inicio)
        fin = pd.Timestamp(fin)
        intervencion = pd.Timestamp(intervencion)

        # Primera alarma que se solapa con la ventana; puede haber empezado
        # antes que ella. Una alarma que acaba antes de la ventana no cuenta.
        candidatas = [p for p in predicted if p[0] <= fin and p[1] >= inicio]
        deteccion = min((p[0] for p in candidatas), default=None)

        if deteccion is None:
            filas.append({
                "Incidencia": f"#{i}",
                "Detección": "no detectada",
                "Margen (h)": np.nan,
                "vs inicio (h)": np.nan,
                f"Cumple {REQUIRED_LEAD_HOURS} h": "NO",
            })
            continue

        margen = (intervencion - deteccion).total_seconds() / 3600
        filas.append({
            "Incidencia": f"#{i}",
            "Detección": deteccion.strftime("%Y-%m-%d %H:%M"),
            "Margen (h)": round(margen, 1),
            "vs inicio (h)": round((inicio - deteccion).total_seconds() / 3600, 1),
            f"Cumple {REQUIRED_LEAD_HOURS} h": "sí" if margen >= REQUIRED_LEAD_HOURS else "NO",
        })

    return pd.DataFrame(filas)


def false_alarm_rate(predicted: list, observed=None,
                     start=None, end=None) -> dict:
    """Falsas alarmas por mes, que es como lo vive el equipo de mantenimiento.

    Una precisión del 90 % no dice nada a un jefe de mantenimiento; «una
    falsa alarma cada tres semanas» sí. Si las alarmas falsas son frecuentes,
    el operario deja de hacerles caso y el sistema se vuelve inútil por
    mucho que su F1 sea alto.

    Args:
        predicted: lista de tuplas (inicio, fin) predichas.
        observed: ventanas de fallo reales. Por defecto, las documentadas.
        start: inicio del periodo evaluado. Por defecto, la primera alarma.
        end: fin del periodo evaluado. Por defecto, la última alarma.

    Returns:
        Diccionario con el número de falsas alarmas, los días evaluados y la
        tasa mensual.
    """
    if observed is None:
        observed = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b, _ in FAILURE_WINDOWS]
    else:
        observed = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b, *_ in observed]

    def solapan(x, y):
        return x[0] <= y[1] and y[0] <= x[1]

    falsas = [p for p in predicted
              if not any(solapan(p, obs) for obs in observed)]

    if start is None or end is None:
        if not predicted:
            return {"falsas_alarmas": 0, "dias": 0, "por_mes": float("nan")}
        start = start or min(p[0] for p in predicted)
        end = end or max(p[1] for p in predicted)

    dias = (pd.Timestamp(end) - pd.Timestamp(start)).total_seconds() / 86400
    return {
        "falsas_alarmas": len(falsas),
        "dias": round(dias, 1),
        "por_mes": round(len(falsas) / dias * 30, 2) if dias else float("nan"),
        "episodios": falsas,
    }


def report(predicted: list, observed=None, maintenance=None,
           start=None, end=None, titulo: str = "") -> dict:
    """Informe completo: detección, margen y falsas alarmas, ya impreso.

    Args:
        predicted: lista de tuplas (inicio, fin) predichas.
        observed: ventanas de fallo reales.
        maintenance: momentos de intervención.
        start, end: periodo evaluado, para la tasa de falsas alarmas.
        titulo: encabezado del informe.

    Returns:
        Diccionario con las métricas agregadas.
    """
    metricas = evaluate_episodes(predicted, observed)
    margenes = detection_lead_time(predicted, observed, maintenance)
    falsas = false_alarm_rate(predicted, observed, start, end)

    if titulo:
        print(f"\n{titulo}")
        print("=" * len(titulo))

    print(f"  Episodios detectados : {metricas['TP']} de "
          f"{metricas['TP'] + metricas['FN']}")
    print(f"  Falsas alarmas       : {metricas['FP']}  "
          f"({falsas['por_mes']} al mes sobre {falsas['dias']} días)")
    print(f"  Recall / Precisión   : {metricas['recall']:.2f} / "
          f"{metricas['precision']:.2f}   F1 = {metricas['f1']:.3f}")
    print()
    print(margenes.to_string(index=False))

    metricas["margenes"] = margenes
    metricas["falsas_por_mes"] = falsas["por_mes"]
    return metricas
