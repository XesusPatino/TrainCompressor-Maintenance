"""Experimento 3 — La línea base de reglas, frente a las 21 ventanas del experto.

Hasta ahora toda la evaluación se apoyaba en las cuatro averías que publica
UCI. Davari et al. (*DSAA 2021*, Tabla II) recogen las 21 ventanas de fallo
que reportó el experto de Metro do Porto entre abril y julio de 2020; unidas
las que se parten a medianoche, son 16 episodios independientes. Resumen en
`docs/papers/davari2021_dsaa.md`.

Preguntas a contrastar:

1. ¿Cuántos de los 16 episodios detectan hoy las reglas de umbral?
2. ¿Cuántas de sus "falsas alarmas" frente a UCI resultan ser fallos que el
   experto sí registró? Es decir, ¿cuánto sube la precisión real?
3. ¿Qué pasa con los episodios cortos? Ocho duran una hora o menos, y las
   variables se calculan sobre ventanas de 60 minutos.

Método: las mismas tres reglas y las mismas políticas de alarma que la línea
base del CLAUDE.md, evaluadas por episodio contra dos etiquetas —las cuatro
de UCI y los dieciséis episodios del experto— sobre el MISMO periodo:
abril-julio, que es lo que cubre el informe del experto. Fuera de ese
periodo una alarma no puede darse por falsa, porque no hay referencia.

No modifica el pipeline. Ejecutar con:
    .venv/Scripts/python.exe experiments/03_ventanas_experto.py
"""

import importlib.util
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from src.config import (
    ALARM_MERGE_GAP_MINUTES,
    ALARM_MIN_DURATION_MINUTES,
    EXPERT_COVERAGE,
    EXPERT_FAILURE_WINDOWS,
    FAILURE_WINDOWS,
    TARGET_COL,
    TIMESTAMP_COL,
)
from src.data.features import build_feature_table
from src.data.loader import label_failures, load_data, merge_contiguous_windows
from src.models import evaluation as ev
from src.viz import PALETTE, save_fig, set_style

# La puntuación bidireccional se reutiliza del experimento 2 en lugar de
# copiarla: el nombre del fichero empieza por dígito, así que no se puede
# importar con `import`.
_spec = importlib.util.spec_from_file_location(
    "exp02", PROJECT_ROOT / "experiments" / "02_desviacion_bidireccional.py")
exp02 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp02)

# Políticas de alarma de la línea base, sin cambios. La de minuto es la común
# del proyecto y se lee de config; la horaria es propia de la desviación
# bidireccional (experimento 2), que trabaja a resolución de una hora.
POLITICA_MINUTO = {"merge_gap_minutes": ALARM_MERGE_GAP_MINUTES,
                   "min_duration_minutes": ALARM_MIN_DURATION_MINUTES}
POLITICA_HORA = {"merge_gap_minutes": 180, "min_duration_minutes": 60}

# Un episodio del experto se considera "corto" si dura una hora o menos.
CORTO_MIN = 60


def build_rules(tabla: pd.DataFrame) -> dict:
    """Aplica las tres reglas de la línea base y devuelve sus alarmas.

    Returns:
        Diccionario {nombre de la regla: lista de episodios (inicio, fin)}.
    """
    ts = tabla[TIMESTAMP_COL]
    reglas = {
        "racha_carga >= 60": ev.mask_to_episodes(
            ts, (tabla["racha_carga"] >= 60).values, **POLITICA_MINUTO),
        "pct_carga_60min >= 50": ev.mask_to_episodes(
            ts, (tabla["pct_carga_60min"] >= 50).values, **POLITICA_MINUTO),
    }

    # Desviación bidireccional horaria, idéntica a la del experimento 2.
    horario = tabla.set_index(TIMESTAMP_COL)
    cobertura = horario[TARGET_COL].resample("1h").size()
    horario = horario[exp02.SENALES].resample("1h").mean()
    horario = horario[cobertura >= 30]
    z = exp02.robust_z(horario, exp02.SENALES).dropna()
    score = z.abs().max(axis=1)
    reglas["desviación bidireccional >= 4"] = ev.mask_to_episodes(
        score.index, (score >= 4).values, **POLITICA_HORA)

    return reglas


def clip_to_period(alarmas: list, start, end) -> list:
    """Conserva solo las alarmas que tocan el periodo evaluado."""
    return [(a, b) for a, b in alarmas if a < end and b >= start]


def solapa(x, y) -> bool:
    return x[0] <= y[1] and y[0] <= x[1]


def main() -> None:
    set_style()
    inicio, fin = (pd.Timestamp(t) for t in EXPERT_COVERAGE)

    print("Cargando y construyendo la tabla base…")
    tabla = build_feature_table(label_failures(load_data()))

    uci = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b, _ in FAILURE_WINDOWS]
    experto = [(a, b) for a, b, _ in merge_contiguous_windows(EXPERT_FAILURE_WINDOWS)]
    print(f"Etiquetas: {len(uci)} episodios UCI, {len(experto)} episodios del experto "
          f"({len(EXPERT_FAILURE_WINDOWS)} ventanas).")
    print(f"Periodo evaluado: {inicio:%d/%m/%Y} → {fin:%d/%m/%Y}")

    reglas = {k: clip_to_period(v, inicio, fin)
              for k, v in build_rules(tabla).items()}

    # --- 1. Misma regla, dos etiquetas ------------------------------------
    print("\n1. Detección por episodio, abril-julio")
    print("-" * 78)
    filas = []
    # "21 ventanas" cuenta cada fila de la Tabla II por separado, como hacen
    # DSAA 2021 y SAC '24. Sirve SOLO para compararse con ellos: infla el
    # recall, porque una avería partida a medianoche cuenta dos o tres veces.
    ventanas = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b, *_ in EXPERT_FAILURE_WINDOWS]
    for nombre, alarmas in reglas.items():
        for etiqueta, obs in (("UCI (4)", uci), ("Experto (16)", experto),
                              ("Experto (21 vent.)", ventanas)):
            met = ev.evaluate_episodes(alarmas, obs)
            falsas = ev.false_alarm_rate(alarmas, obs, start=inicio, end=fin)
            filas.append({
                "Regla": nombre,
                "Etiqueta": etiqueta,
                "Detectados": f"{met['TP']}/{met['TP'] + met['FN']}",
                "Alarmas": met["n_alarmas"],
                "Falsas": met["FP"],
                "Falsas/mes": falsas["por_mes"],
                "Precisión": round(met["precision"], 2),
                "Recall": round(met["recall"], 2),
            })
    print(pd.DataFrame(filas).to_string(index=False))

    # --- 2. Qué episodios del experto ve cada regla -----------------------
    print("\n2. Episodios del experto, uno a uno")
    print("-" * 78)
    detalle = []
    for i, (a, b) in enumerate(experto, start=1):
        dur = int((b - a).total_seconds() / 60)
        fila = {
            "Ep.": i,
            "Inicio": f"{a:%d/%m %H:%M}",
            "Dur. (min)": dur,
            "UCI": "sí" if any(solapa((a, b), u) for u in uci) else "",
        }
        for nombre, alarmas in reglas.items():
            cand = [p for p in alarmas if solapa(p, (a, b))]
            if not cand:
                fila[nombre] = "—"
            else:
                # Positivo = la alarma empezó antes que la ventana.
                horas = (a - min(p[0] for p in cand)).total_seconds() / 3600
                fila[nombre] = f"{horas:+.1f} h"
        detalle.append(fila)
    detalle = pd.DataFrame(detalle)
    print(detalle.to_string(index=False))
    print("  (horas: antelación de la primera alarma respecto al inicio de la "
          "ventana; '—' = no detectado)")

    # --- 3. Episodios cortos frente a largos ------------------------------
    print(f"\n3. Detección según duración del episodio (corto: <= {CORTO_MIN} min)")
    print("-" * 78)
    cortos = detalle["Dur. (min)"] <= CORTO_MIN
    for nombre in reglas:
        vistos = detalle[nombre] != "—"
        print(f"  {nombre:32} cortos {int((vistos & cortos).sum())}/{int(cortos.sum())}"
              f"   largos {int((vistos & ~cortos).sum())}/{int((~cortos).sum())}")

    # --- 4. Falsas alarmas frente a UCI que el experto explica ------------
    print("\n4. Falsas alarmas frente a UCI que coinciden con un fallo del experto")
    print("-" * 78)
    for nombre, alarmas in reglas.items():
        falsas_uci = [p for p in alarmas if not any(solapa(p, u) for u in uci)]
        explicadas = [p for p in falsas_uci if any(solapa(p, e) for e in experto)]
        print(f"  {nombre:32} {len(explicadas)} de {len(falsas_uci)}")

    # --- 5. Figura --------------------------------------------------------
    serie = tabla.set_index(TIMESTAMP_COL)["pct_carga_60min"].loc[inicio:fin]
    serie = serie.resample("30min").mean()

    fig, ax = plt.subplots(figsize=(12, 3.8))
    ax.plot(serie.index, serie.values, color=PALETTE["primary"], linewidth=0.6)
    for a, b in experto:
        es_uci = any(solapa((a, b), u) for u in uci)
        # Los episodios de 20 minutos serían invisibles a esta escala: se
        # ensanchan media hora solo para que se vean en la figura.
        ax.axvspan(a, b + pd.Timedelta(minutes=30), zorder=0, alpha=0.35,
                   color=PALETTE["danger"] if es_uci else PALETTE["accent"])
    ax.axhline(50, color=PALETTE["ink"], linestyle="--", linewidth=1)
    ax.set_ylabel("% en carga")
    ax.set_xlabel("Fecha")
    ax.set_title("Las 16 averías del informe del experto frente al ciclo de trabajo")
    ax.legend(
        handles=[
            Line2D([], [], color=PALETTE["primary"], linewidth=1,
                   label="% de tiempo en carga (60 min)"),
            Patch(color=PALETTE["danger"], alpha=0.35,
                  label="Avería en UCI y en el informe del experto"),
            Patch(color=PALETTE["accent"], alpha=0.35,
                  label="Avería solo en el informe del experto"),
        ],
        loc="upper left", bbox_to_anchor=(0, -0.2), ncol=3,
        fontsize=8, frameon=False,
    )
    ax.margins(x=0.01)
    plt.tight_layout()

    ruta = save_fig(fig, "exp03_ventanas_experto")
    print(f"\nFigura guardada en {ruta.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
