"""
Estilo visual común a todas las figuras del proyecto.
"""

from __future__ import annotations

import locale

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch

from src.config import FIGURES_DIR, SIGNAL_INFO, SUBSYSTEM_ORDER

# PALETA:
PALETTE = {
    "ink": "#1f2933",        # texto y ejes
    "muted": "#7b8794",      # texto secundario
    "grid": "#e4e7eb",       # rejilla
    "primary": "#2563eb",    # señal principal
    "secondary": "#0d9488",  # señal de apoyo
    "accent": "#d97706",     # destacados
    "danger": "#dc2626",     # fallo / anomalía
    "violet": "#7c3aed",
    "pink": "#db2777",
    "surface": "#f8fafc",    # fondo de cajas
}

# Serie cualitativa para gráficos con varias señales a la vez
CYCLE = [
    PALETTE["primary"],
    PALETTE["accent"],
    PALETTE["secondary"],
    PALETTE["violet"],
    PALETTE["pink"],
    PALETTE["danger"],
    PALETTE["muted"],
]

# Color fijo por señal analógica
SIGNAL_COLORS = {
    "TP2": PALETTE["primary"],
    "TP3": PALETTE["secondary"],
    "H1": PALETTE["violet"],
    "DV_pressure": PALETTE["accent"],
    "Reservoirs": PALETTE["pink"],
    "Motor_current": "#0891b2",
    "Oil_temperature": PALETTE["danger"],
}

FAILURE_COLOR = PALETTE["danger"]

SPANISH_LOCALES = ("es_ES.UTF-8", "es_ES", "es-ES", "Spanish_Spain.1252")


def _spanish_numbers() -> bool:
    """Pone los números en español para matplotlib."""
    for nombre in SPANISH_LOCALES:
        try:
            locale.setlocale(locale.LC_NUMERIC, nombre)
            return True
        except locale.Error:
            continue
    return False


def format_number(valor: float, decimales: int = 1) -> str:
    """El número con coma decimal y punto de miles (8.640; 0,25)."""
    texto = f"{round(valor, decimales) + 0.0:,.{decimales}f}"   # + 0.0: quita el signo de -0.0
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def break_at_gaps(datos, max_gap: str = "60s"):
    """Copia con una fila vacía justo antes de cada punto que reanuda el registro."""
    indice = datos.index.to_series()
    reanuda = indice[indice.diff() > pd.Timedelta(max_gap)]
    vacios = pd.DatetimeIndex(reanuda - pd.Timedelta(seconds=1))
    return datos.reindex(datos.index.union(vacios))


def set_style() -> None:
    """Aplica el estilo del proyecto a matplotlib."""
    plt.rcParams.update(
        {
            "figure.dpi": 110,
            "savefig.dpi": 200,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.bbox": "tight",
            "font.family": "DejaVu Sans",
            "font.size": 9.5,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.titlepad": 10,
            "axes.labelsize": 9.5,
            "axes.labelcolor": PALETTE["ink"],
            "axes.edgecolor": PALETTE["muted"],
            "axes.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.axisbelow": True,
            "grid.color": PALETTE["grid"],
            "grid.linewidth": 0.8,
            "text.color": PALETTE["ink"],
            "xtick.color": PALETTE["muted"],
            "ytick.color": PALETTE["muted"],
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "legend.frameon": False,
            "legend.fontsize": 8.5,
            "lines.linewidth": 1.2,
            "axes.prop_cycle": plt.cycler(color=CYCLE),
            "axes.formatter.use_locale": _spanish_numbers(),
        }
    )


def save_fig(fig, name: str):
    """Guarda una figura en `artifacts/figures/` para reutilizarla en la memoria."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = FIGURES_DIR / f"{name}.png"
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    return path


def shade_failures(ax, windows, label: bool = False, alpha: float = 0.13) -> None:
    """Sombrea las ventanas de fallo sobre un eje temporal."""
    for i, (start, end, *_) in enumerate(windows):
        ax.axvspan(
            pd.Timestamp(start),
            pd.Timestamp(end),
            color=FAILURE_COLOR,
            alpha=alpha,
            zorder=0,
            label="Ventana de fallo documentada" if (label and i == 0) else None,
        )


def plot_signed_heatmap(ax, data: pd.DataFrame, fmt: str = "{:+.2f}", limit=None):
    """Mapa de calor de valores con signo, centrado en cero y anotado."""
    valores = data.to_numpy(dtype=float)
    limite = limit if limit is not None else np.nanmax(np.abs(valores))
    im = ax.imshow(valores, cmap="RdBu_r", vmin=-limite, vmax=limite, aspect="auto")
    ax.set_xticks(range(data.shape[1]), data.columns, rotation=30, ha="right")
    ax.set_yticks(range(data.shape[0]), data.index)
    ax.grid(False)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            v = valores[i, j]
            ax.text(j, i, fmt.format(v), ha="center", va="center", fontsize=8,
                    color="white" if abs(v) > 0.6 * limite else PALETTE["ink"])
    return im


def plot_apu_schematic(figsize=(13.5, 3.6)):
    """Dibuja el circuito de aire de la APU y sitúa cada sensor en él."""
    n = len(SUBSYSTEM_ORDER)
    box_w, box_h, gap = 1.36, 0.52, 0.28
    total = n * box_w + (n - 1) * gap
    x0 = (10 - total) / 2
    y_box = 2.05

    # Altura útil: 
    max_signals = max(
        sum(1 for i in SIGNAL_INFO.values() if i["subsistema"] == s)
        for s in SUBSYSTEM_ORDER
    )
    y_bottom = y_box - 0.24 - (max_signals - 1) * 0.235 - 0.30

    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(0, 10)
    ax.set_ylim(y_bottom, y_box + box_h + 0.18)
    ax.axis("off")
    ax.grid(False)

    for i, subsystem in enumerate(SUBSYSTEM_ORDER):
        x = x0 + i * (box_w + gap)

        ax.add_patch(
            FancyBboxPatch(
                (x, y_box),
                box_w,
                box_h,
                boxstyle="round,pad=0.02,rounding_size=0.08",
                facecolor=PALETTE["surface"],
                edgecolor=PALETTE["primary"],
                linewidth=1.3,
            )
        )
        ax.text(
            x + box_w / 2,
            y_box + box_h / 2,
            subsystem.replace(" ", "\n"),
            ha="center",
            va="center",
            fontsize=8.5,
            fontweight="bold",
            color=PALETTE["ink"],
        )

        # Flecha hacia la siguiente etapa: 
        if i < n - 1:
            ax.annotate(
                "",
                xy=(x + box_w + gap - 0.04, y_box + box_h / 2),
                xytext=(x + box_w + 0.04, y_box + box_h / 2),
                arrowprops=dict(arrowstyle="-|>", color=PALETTE["muted"], lw=1.3),
            )

        # Sensores de la etapa, analógicos primero.
        signals = [s for s, info in SIGNAL_INFO.items() if info["subsistema"] == subsystem]
        signals.sort(key=lambda s: (SIGNAL_INFO[s]["tipo"] != "analógica", s))

        for j, signal in enumerate(signals):
            info = SIGNAL_INFO[signal]
            is_analog = info["tipo"] == "analógica"
            ax.text(
                x + box_w / 2,
                y_box - 0.24 - j * 0.235,
                signal,
                ha="center",
                va="center",
                fontsize=7.8,
                color=SIGNAL_COLORS.get(signal, PALETTE["ink"]) if is_analog
                else PALETTE["muted"],
                fontweight="bold" if is_analog else "normal",
                style="normal" if is_analog else "italic",
            )

    ax.plot([], [], color=PALETTE["primary"], lw=0, marker="s", ms=6,
            label="señal analógica (negrita)")
    ax.plot([], [], color=PALETTE["muted"], lw=0, marker="s", ms=6,
            label="señal digital (cursiva)")
    ax.legend(loc="upper center", ncol=2, bbox_to_anchor=(0.5, 0.055), fontsize=8.5)

    ax.set_title(
        "Unidad de producción de aire (APU): recorrido del aire y sensores asociados",
        fontsize=11,
        pad=14,
    )
    plt.tight_layout()
    return fig
