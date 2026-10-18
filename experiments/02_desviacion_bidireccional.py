"""Experimento 2 — Desviación bidireccional frente a una sola dirección.

Nuestras reglas actuales solo miran hacia arriba: se alarman cuando el
compresor trabaja MÁS de lo normal. Davari et al. (*SAC '24*) usan un
autoencoder, que reconstruye el patrón normal completo y por tanto detecta
desviaciones **en ambos sentidos**, incluido un compresor anormalmente
inactivo. Sus alarmas se adelantan al inicio de la ventana en las cuatro
incidencias, también en la #1, donde nuestro ciclo de trabajo está plano en
cero durante las doce horas previas.

Hipótesis a contrastar: ¿parte de esa antelación viene de mirar también
hacia abajo?

Revisión del 13/10/2026: esas horas «planas en cero» antes de la #1 eran un
tramo congelado del registro (`notebooks/01_eda.ipynb`, sección 2.4), y la
anticipación que encontró la primera versión salía de él. Desde que el
cálculo de variables quita los tramos congelados, desaparece. Ver la
conclusión.

Método: para cada señal se calcula una puntuación robusta de desviación
respecto a su propia normalidad de los siete días anteriores (mediana y MAD,
ambas causales), y se comparan dos criterios de alarma:

    unidireccional   z >  k        solo "más de lo normal"
    bidireccional   |z| >  k        cualquier desviación

No modifica el pipeline. Ejecutar con:
    .venv/Scripts/python.exe experiments/02_desviacion_bidireccional.py
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import FAILURE_WINDOWS, TARGET_COL, TIMESTAMP_COL
from src.data.features import build_feature_table
from src.data.loader import label_failures, load_data
from src.models import evaluation as ev
from src.viz import PALETTE, save_fig, set_style, shade_failures

# Señales que describen cuánto está trabajando la unidad, todas suavizadas
# sobre ventana. Se descartan a propósito las señales crudas de presión: TP2
# está en reposo la mayor parte del tiempo, su MAD dentro de un día es
# prácticamente cero, y cualquier arranque normal produce una desviación
# gigantesca que no significa nada. Medir la anomalía exige una señal cuya
# variabilidad normal sea mayor que su resolución.
SENALES = ["pct_carga_60min", "media_corriente_60min", "std_TP2_60min",
           "Oil_temperature"]

HORAS_BASE = 24 * 7      # una semana de referencia
MIN_HORAS = 48           # mínimo de historia para puntuar
UMBRALES = [3, 4, 5, 6]


def robust_z(hourly: pd.DataFrame, columns) -> pd.DataFrame:
    """Puntuación robusta de desviación respecto a la normalidad reciente.

    Se trabaja sobre medias horarias y se compara cada hora con la
    distribución de las horas de la semana anterior. Esa es la pregunta
    correcta —¿es esta hora rara comparada con las últimas?— y evita el
    problema de estimar la dispersión dentro de un mismo día, donde señales
    bimodales como la presión tienen una MAD casi nula.

    Se usan mediana y MAD en lugar de media y desviación típica porque la
    propia avería contamina los estadísticos clásicos: una fuga de dos días
    dispara media y varianza, y a partir de ahí lo anómalo parece normal.

    La ventana se desplaza una hora (`shift(1)`), de modo que ningún valor
    participa en su propio baremo.

    Args:
        hourly: medias horarias indexadas por tiempo.
        columns: señales a puntuar.

    Returns:
        DataFrame con una columna `z_<señal>` por señal.
    """
    z = pd.DataFrame(index=hourly.index)

    for col in columns:
        s = hourly[col]
        ventana = s.rolling(HORAS_BASE, min_periods=MIN_HORAS)
        base = ventana.median().shift(1)
        mad = ventana.apply(
            lambda x: np.median(np.abs(x - np.median(x))), raw=True
        ).shift(1)

        # 1,4826 lleva la MAD a la escala de una desviación típica normal.
        # El suelo es una fracción de la dispersión global de la señal: sin
        # él, una semana anormalmente plana haría explotar la puntuación.
        escala_global = 1.4826 * np.median(np.abs(s - s.median()))
        escala = (1.4826 * mad).clip(lower=max(0.2 * escala_global, 1e-6))

        z[f"z_{col}"] = (s - base) / escala
    return z


def main() -> None:
    set_style()

    print("Cargando y construyendo la tabla base…")
    tabla = build_feature_table(label_failures(load_data()))

    # Se agrega a hora y se descartan las horas mal cubiertas: con el
    # registro interrumpido 331 veces, una hora con cuatro minutos de datos
    # no puede compararse con una completa.
    horario = tabla.set_index(TIMESTAMP_COL)
    cobertura = horario[TARGET_COL].resample("1h").size()
    horario = horario[SENALES].resample("1h").mean()
    horario = horario[cobertura >= 30]

    z = robust_z(horario, SENALES)
    serie = pd.concat([horario, z], axis=1).dropna(subset=list(z.columns))

    cols_z = list(z.columns)
    # Agregación por máximo: basta con que UNA señal se desvíe.
    serie["score_arriba"] = serie[cols_z].clip(lower=0).max(axis=1)
    serie["score_bidir"] = serie[cols_z].abs().max(axis=1)

    print(f"Horas evaluadas: {len(serie):,}")

    # --- 1. Qué ocurre en las horas previas a cada incidencia --------------
    print("\n1. Puntuación máxima en las 24 h ANTERIORES a cada incidencia")
    print("-" * 66)
    print(f"{'':4} {'unidireccional':>16} {'bidireccional':>16}  señal dominante")
    for i, (inicio, fin, _) in enumerate(FAILURE_WINDOWS, start=1):
        inicio = pd.Timestamp(inicio)
        # Extremo final EXCLUIDO: `.loc[a:b]` incluye `b`, y la hora que
        # empieza en `inicio` ya es la primera hora de la avería. Con ella
        # dentro, "las 24 h anteriores" medían en parte la propia avería.
        previo = serie[(serie.index >= inicio - pd.Timedelta(hours=24))
                       & (serie.index < inicio)]
        if previo.empty:
            print(f"  #{i}  sin datos previos")
            continue
        dominante = previo[cols_z].abs().max().idxmax().replace("z_", "")
        print(f"  #{i} {previo['score_arriba'].max():16.1f} "
              f"{previo['score_bidir'].max():16.1f}  {dominante}")

    # --- 2. Detección por episodio, ambos criterios ------------------------
    print("\n2. Detección por episodio (protocolo de la operadora)")
    print("-" * 66)

    resultados = []
    for criterio in ("score_arriba", "score_bidir"):
        for k in UMBRALES:
            alarmas = ev.mask_to_episodes(
                serie.index, (serie[criterio] >= k).values,
                merge_gap_minutes=180, min_duration_minutes=60,
            )
            met = ev.evaluate_episodes(alarmas)
            falsas = ev.false_alarm_rate(
                alarmas, start=serie.index.min(), end=serie.index.max())
            margenes = ev.detection_lead_time(alarmas)
            cumplen = (margenes[f"Cumple {2} h"] == "sí").sum()
            resultados.append({
                "Criterio": "unidireccional" if criterio == "score_arriba"
                            else "bidireccional",
                "Umbral": k,
                "Detectadas": f"{met['TP']}/4",
                "Cumplen 2 h": f"{cumplen}/4",
                "Falsas/mes": falsas["por_mes"],
                "Precisión": round(met["precision"], 3),
            })

    print(pd.DataFrame(resultados).to_string(index=False))

    # --- 3. Margen de aviso con el mejor umbral de cada criterio -----------
    print("\n3. Margen de aviso, umbral 4")
    print("-" * 66)
    for criterio, etiqueta in [("score_arriba", "unidireccional"),
                               ("score_bidir", "bidireccional")]:
        alarmas = ev.mask_to_episodes(
            serie.index, (serie[criterio] >= 4).values,
            merge_gap_minutes=180, min_duration_minutes=60,
        )
        ev.report(alarmas, start=serie.index.min(), end=serie.index.max(),
                  titulo=f"Criterio {etiqueta}, umbral 4")

    # --- 4. Figura ----------------------------------------------------------
    horario_fig = serie[["score_arriba", "score_bidir"]]

    fig, axes = plt.subplots(2, 1, figsize=(12, 5.6), sharex=True)
    axes[0].plot(horario_fig.index, horario_fig["score_arriba"],
                 color=PALETTE["primary"], linewidth=0.7)
    axes[0].set_ylabel("Desviación\nunidireccional")
    axes[0].set_title("Solo hacia arriba: detecta el exceso de trabajo")

    axes[1].plot(horario_fig.index, horario_fig["score_bidir"],
                 color=PALETTE["accent"], linewidth=0.7)
    axes[1].set_ylabel("Desviación\nbidireccional")
    axes[1].set_xlabel("Fecha")
    axes[1].set_title("En ambos sentidos: añade los periodos anormalmente inactivos")

    for ax in axes:
        ax.axhline(4, color=PALETTE["ink"], linestyle="--", linewidth=1)
        shade_failures(ax, FAILURE_WINDOWS, alpha=0.3)
        ax.set_yscale("log")
        ax.margins(x=0.01)

    plt.tight_layout()
    ruta = save_fig(fig, "exp02_desviacion_bidireccional")

    print(f"\n{'=' * 66}")
    print("CONCLUSIÓN")
    print("=" * 66)
    print("""
Mirar en ambos sentidos NO compensa con estos datos. El resultado de la
primera versión era un artefacto del registro.

Aquella versión adelantaba 14 horas la detección de la incidencia #1: en
las 24 h previas, la puntuación bidireccional llegaba a 7,2, disparada por
`std_TP2_60min` anormalmente BAJA. Esas horas eran un tramo congelado
(17/04 09:20 → 18/04 00:18; notebooks/01_eda.ipynb, sección 2.4): la
variabilidad era exactamente cero porque el registro repetía la misma
lectura. Sin los tramos congelados, la bidireccional se queda en 2,8 y los
dos criterios detectan la #1 a la misma hora.

En el resto, la señal previa es la esperada: la #4 anuncia la avería hacia
arriba (15,8, su rampa de degradación), la #2 algo (6,0) y la #3 nada (1,4):
aparece de golpe. La bidireccional solo adelanta la #2, cuatro horas.

Coste: con umbral 4, las falsas alarmas suben de 5,5 a 6,0 al mes. Son tasas
altas porque es una regla de umbral contra la etiqueta de UCI, no un modelo:
son línea base, no resultado.

Referencia: el LSTM-Autoencoder de Davari et al. (SAC '24) da su alarma para
la #1 a las 08:16 del 17 de abril, una hora antes de que empiece ese tramo
congelado. Con estos datos no se puede saber qué vio.
""".strip())
    print(f"\nFigura guardada en {ruta.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
