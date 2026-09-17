"""Experimento 1 — Variables de ciclo completo (T_run / T_idle).

Davari et al. (*SAC '24*) no usan ventanas móviles de tamaño fijo: segmentan
la serie **por ciclo del compresor**, tomando como unidad de análisis el par
(tiempo en carga, tiempo en vacío). De ahí extraen 44 variables y obtienen
F1 = 97,4 % a nivel de episodio.

Nuestro `features.py` usa ventanas fijas de 15 / 60 / 360 minutos y mide la
racha de carga **en curso** (`racha_carga`). Este script prueba la
alternativa: la duración del último ciclo **cerrado**, que es una medida
limpia del estado de la máquina y no depende de en qué punto del ciclo se
mire.

Pregunta que responde: ¿aporta algo el ciclo cerrado sobre la racha en curso
que ya tenemos?

No modifica el pipeline. Ejecutar con:
    .venv/Scripts/python.exe experiments/01_variables_ciclo.py
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from src.config import FAILURE_WINDOWS, TARGET_COL
from src.data.features import build_feature_table, feature_columns
from src.data.loader import label_failures, load_data
from src.models import evaluation as ev
from src.viz import PALETTE, save_fig, set_style, shade_failures

NUEVAS = ["T_run_prev", "T_idle_prev", "ciclo_prev", "carga_ciclo_prev"]

# Días con carga casi permanente y sin parte asociado, detectados en el EDA.
SOSPECHOSOS = ["2020-03-12", "2020-03-29", "2020-04-12", "2020-05-13", "2020-05-20"]


def add_cycle_duration_features(data: pd.DataFrame) -> pd.DataFrame:
    """Añade la duración del último ciclo CERRADO de carga y de vacío.

    Un bloque se cierra al cambiar de estado o al terminar el tramo continuo
    de registro. Para cada minuto se toma la duración del bloque de carga y
    del bloque de vacío más recientes **ya terminados**, nunca el que está en
    curso: su duración final todavía no se conoce y usarla sería mirar al
    futuro.

    Args:
        data: tabla en rejilla de minuto, con `segment_id` y `en_carga`.

    Returns:
        Copia con `T_run_prev`, `T_idle_prev`, `ciclo_prev` y
        `carga_ciclo_prev` (porcentaje del último ciclo pasado en carga).
        Quedan a NaN mientras no exista un ciclo cerrado previo en el tramo.
    """
    data = data.copy()

    cambio = (
        (data["en_carga"] != data["en_carga"].shift())
        | (data["segment_id"] != data["segment_id"].shift())
    )
    data["_bloque"] = cambio.cumsum()

    bloques = (
        data.groupby("_bloque")
        .agg(segment_id=("segment_id", "first"),
             estado=("en_carga", "first"),
             duracion=("en_carga", "size"))
        .reset_index()
    )

    por_tramo = bloques.groupby("segment_id")
    bloques["T_run_prev"] = por_tramo["duracion"].transform(
        lambda d: d.where(bloques.loc[d.index, "estado"] == 1).shift(1).ffill()
    )
    bloques["T_idle_prev"] = por_tramo["duracion"].transform(
        lambda d: d.where(bloques.loc[d.index, "estado"] == 0).shift(1).ffill()
    )
    bloques["ciclo_prev"] = bloques["T_run_prev"] + bloques["T_idle_prev"]
    bloques["carga_ciclo_prev"] = 100 * bloques["T_run_prev"] / bloques["ciclo_prev"]

    data = data.merge(bloques[["_bloque"] + NUEVAS], on="_bloque", how="left")
    return data.drop(columns=["_bloque"])


def main() -> None:
    set_style()

    print("Cargando y construyendo la tabla base…")
    tabla = build_feature_table(label_failures(load_data()))
    tabla = add_cycle_duration_features(tabla)
    serie = tabla.set_index("timestamp")
    y = tabla[TARGET_COL].values

    # --- 1. Cobertura: ¿está definida la variable cuando hace falta? -------
    print(f"\n1. Cobertura de las variables de ciclo cerrado")
    print("-" * 62)
    fallo = tabla[tabla[TARGET_COL] == 1]
    print(f"  Minutos de fuga sin ciclo cerrado previo: "
          f"{int(fallo['T_idle_prev'].isna().sum()):,} de {len(fallo):,} "
          f"({100 * fallo['T_idle_prev'].isna().mean():.0f} %)")
    print()
    for i, (inicio, fin, _) in enumerate(FAILURE_WINDOWS, start=1):
        v = tabla[(tabla["timestamp"] >= inicio) & (tabla["timestamp"] <= fin)]
        print(f"  #{i}: {len(v):5,} min | sin definir: "
              f"{int(v['T_idle_prev'].isna().sum()):5,} "
              f"({100 * v['T_idle_prev'].isna().mean():3.0f} %) | "
              f"racha de carga máxima: {v['racha_carga'].max():6.0f} min")

    # --- 2. Comportamiento normal frente a fuga ----------------------------
    print(f"\n2. Mediana del último ciclo cerrado (minutos)")
    print("-" * 62)
    resumen = tabla.groupby(TARGET_COL)[NUEVAS + ["racha_carga"]].median()
    resumen.index = ["Operación normal", "Ventana de fuga"]
    print(resumen.round(1).to_string())

    # --- 3. Poder discriminante --------------------------------------------
    print(f"\n3. AUC univariante (sobre las filas donde está definida)")
    print("-" * 62)
    existentes = [c for c in feature_columns(tabla) if c not in NUEVAS]
    auc = {}
    for col in existentes + NUEVAS:
        valido = tabla[col].notna()
        if tabla.loc[valido, col].nunique() < 2 or y[valido].sum() == 0:
            continue
        bruto = roc_auc_score(y[valido], tabla.loc[valido, col])
        auc[col] = max(bruto, 1 - bruto)
    auc = pd.Series(auc).sort_values(ascending=False)

    for col in NUEVAS:
        print(f"  {col:20s} {auc[col]:.4f}   puesto "
              f"{list(auc.index).index(col) + 1} de {len(auc)}")
    print(f"  {'-' * 20}")
    for col in ["racha_carga", "pct_carga_60min"]:
        print(f"  {col:20s} {auc[col]:.4f}   puesto "
              f"{list(auc.index).index(col) + 1} de {len(auc)}   (ya en el pipeline)")

    # --- 4. Evaluación por episodio ----------------------------------------
    print(f"\n4. Detección por episodio (protocolo de la operadora)")
    print("-" * 62)
    reglas = [
        ("carga_ciclo_prev", 80, "ciclo cerrado"),
        ("racha_carga", 60, "racha en curso"),
        ("pct_carga_60min", 50, "ventana fija"),
    ]
    for variable, umbral, etiqueta in reglas:
        valores = serie[variable].fillna(0)
        alarmas = ev.mask_to_episodes(
            serie.index, (valores >= umbral).values,
            merge_gap_minutes=60, min_duration_minutes=15,
        )
        res = ev.report(alarmas, start=serie.index.min(), end=serie.index.max(),
                        titulo=f"{variable} >= {umbral}  ({etiqueta})")

        # ¿Cuántas "falsas alarmas" caen en los días sospechosos del EDA?
        falsas = ev.false_alarm_rate(alarmas)["episodios"]
        coinciden = sum(1 for a, b in falsas
                        if any(pd.Timestamp(d) <= b and a <= pd.Timestamp(d) +
                               pd.Timedelta(days=1) for d in SOSPECHOSOS))
        if falsas:
            print(f"  De las {len(falsas)} falsas alarmas, {coinciden} caen en "
                  f"los días sospechosos detectados en el EDA")

    # --- 5. Figura ----------------------------------------------------------
    diario = serie[NUEVAS + ["racha_carga"]].resample("1D").median()

    fig, axes = plt.subplots(2, 1, figsize=(12, 5.4), sharex=True)
    axes[0].plot(diario.index, diario["T_run_prev"], color=PALETTE["primary"],
                 linewidth=1.2, label="T_run cerrado")
    axes[0].plot(diario.index, diario["T_idle_prev"], color=PALETTE["secondary"],
                 linewidth=1.2, label="T_idle cerrado")
    axes[0].set_ylabel("Último ciclo\ncerrado (min)")
    axes[0].set_yscale("log")
    axes[0].legend(loc="upper left", ncol=2)
    axes[0].set_title("El ciclo cerrado no se entera de la avería: durante la fuga "
                      "el ciclo en curso nunca termina")

    axes[1].plot(diario.index, diario["racha_carga"], color=PALETTE["danger"],
                 linewidth=1.2)
    axes[1].set_ylabel("Racha de carga\nen curso (min)")
    axes[1].set_yscale("log")
    axes[1].set_xlabel("Fecha")
    axes[1].set_title("La racha en curso sí: se dispara en las cuatro incidencias")

    for ax in axes:
        shade_failures(ax, FAILURE_WINDOWS, alpha=0.3)
        ax.margins(x=0.01)

    plt.tight_layout()
    ruta = save_fig(fig, "exp01_variables_ciclo")

    print(f"\n{'=' * 62}")
    print("CONCLUSIÓN")
    print("=" * 62)
    print("""
Las variables de ciclo cerrado NO aportan sobre lo que ya hay, y el motivo
es estructural, no de ajuste: en este modo de fallo el compresor entra en
carga y no vuelve a salir, así que el ciclo sencillamente NO SE CIERRA. Una
variable definida como "duración del último ciclo terminado" es ciega a un
ciclo que no termina y, peor aún, queda sin definir justo en el tramo más
grave de la avería.

La racha de carga en curso que ya usa el pipeline mide exactamente eso que
al ciclo cerrado se le escapa. Se descarta la propuesta y se conserva
`racha_carga`.
""".strip())
    print(f"\nFigura guardada en {ruta.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
