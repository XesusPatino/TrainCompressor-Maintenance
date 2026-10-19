"""Estilo visual común a todas las figuras del proyecto.

Centralizar aquí la paleta y los rcParams evita que cada notebook invente su
propio aspecto: las figuras del EDA, las de evaluación de modelos y las del
dashboard comparten tipografía, colores y rejilla, de modo que la memoria se
lee como un documento único y no como un collage.
"""

from __future__ import annotations

import locale

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch

from src.config import FIGURES_DIR, SIGNAL_INFO, SUBSYSTEM_ORDER

# ---------------------------------------------------------------------------
# Paleta
# ---------------------------------------------------------------------------
PALETTE = {
    "ink": "#1f2933",        # texto y ejes
    "muted": "#7b8794",      # texto secundario
    "grid": "#e4e7eb",       # rejilla
    "primary": "#2563eb",    # azul: señal principal
    "secondary": "#0d9488",  # verde azulado: señal de apoyo
    "accent": "#d97706",     # ámbar: destacados
    "danger": "#dc2626",     # rojo: fallo / anomalía
    "violet": "#7c3aed",
    "pink": "#db2777",
    "surface": "#f8fafc",    # fondo de cajas
}

# Serie cualitativa para gráficos con varias señales a la vez.
CYCLE = [
    PALETTE["primary"],
    PALETTE["accent"],
    PALETTE["secondary"],
    PALETTE["violet"],
    PALETTE["pink"],
    PALETTE["danger"],
    PALETTE["muted"],
]

# Color fijo por señal analógica: la misma variable se ve del mismo color en
# todas las figuras del documento.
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

# Nombres de la configuración regional española, de más a menos habitual: el
# primero que acepte el sistema da la coma decimal de los ejes (Linux usa
# «es_ES.UTF-8»; Windows acepta también «es-ES» o «Spanish_Spain.1252»).
SPANISH_LOCALES = ("es_ES.UTF-8", "es_ES", "es-ES", "Spanish_Spain.1252")


def _spanish_numbers() -> bool:
    """Pone los números en español (coma decimal, punto de miles) para matplotlib.

    Solo cambia `LC_NUMERIC`, que es lo que lee matplotlib con
    `axes.formatter.use_locale`. pandas y los f-strings no lo usan, así que
    las tablas y los cálculos no cambian.

    Returns:
        True si el sistema tiene alguna configuración española; si no, los
        ejes se quedan con el punto decimal.
    """
    for nombre in SPANISH_LOCALES:
        try:
            locale.setlocale(locale.LC_NUMERIC, nombre)
            return True
        except locale.Error:
            continue
    return False


def format_number(valor: float, decimales: int = 1) -> str:
    """Un número escrito en español, para los rótulos que se ponen a mano en las figuras.

    Los ejes ya salen con coma decimal (`set_style`), pero el texto que se
    escribe con f-strings, no: «12,5 %» en lugar de «12.5 %». Tampoco da
    «-0,0» al redondear un número negativo muy pequeño.

    Args:
        valor: el número.
        decimales: cifras decimales.

    Returns:
        El número con coma decimal y punto de miles (8.640; 0,25).
    """
    texto = f"{round(valor, decimales) + 0.0:,.{decimales}f}"   # + 0.0: quita el signo de -0.0
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def break_at_gaps(datos, max_gap: str = "60s"):
    """Inserta un valor vacío en cada hueco del registro, para que las líneas se corten.

    matplotlib une con una recta el último punto antes de un hueco y el
    primero después, como si hubiera datos en medio. Los huecos no se
    rellenan (`notebooks/01_eda.ipynb`, sección 2.3), y las figuras tampoco
    deben aparentarlo.

    Args:
        datos: Series o DataFrame con índice temporal ordenado.
        max_gap: separación a partir de la cual dos puntos seguidos se
            consideran a los dos lados de un hueco («60s» con las lecturas
            cada 10 s; «1h» con datos horarios).

    Returns:
        Copia con una fila vacía justo antes de cada punto que reanuda el registro.
    """
    indice = datos.index.to_series()
    reanuda = indice[indice.diff() > pd.Timedelta(max_gap)]
    vacios = pd.DatetimeIndex(reanuda - pd.Timedelta(seconds=1))
    return datos.reindex(datos.index.union(vacios))


def set_style() -> None:
    """Aplica el estilo del proyecto a matplotlib.

    Rejilla horizontal tenue, sin marcos superiores ni derechos, títulos
    alineados a la izquierda y tipografía sobria. Los números de los ejes,
    con coma decimal, como el texto de la memoria (decidido por el autor el
    19/10/2026); los rótulos escritos a mano, con `format_number()`. Se llama
    una vez al inicio de cada notebook.
    """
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
    """Guarda una figura en `artifacts/figures/` para reutilizarla en la memoria.

    La carpeta está excluida de git: las figuras se regeneran ejecutando el
    notebook, no se versionan.

    Args:
        fig: figura de matplotlib.
        name: nombre del fichero, sin extensión.

    Returns:
        Ruta del PNG generado.
    """
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = FIGURES_DIR / f"{name}.png"
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    return path


def shade_failures(ax, windows, label: bool = False, alpha: float = 0.13) -> None:
    """Sombrea las ventanas de fallo sobre un eje temporal.

    Args:
        ax: eje de matplotlib con el tiempo en las abscisas.
        windows: iterable de tuplas cuyos dos primeros campos son (inicio,
            fin); sirve tanto para `FAILURE_WINDOWS` como para
            `EXPERT_FAILURE_WINDOWS`.
        label: si True, añade una entrada a la leyenda.
        alpha: opacidad del sombreado.
    """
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
    """Mapa de calor de valores con signo, centrado en cero y anotado.

    Rojo empuja hacia la avería y azul la frena. Se usa para las
    contribuciones SHAP medias por grupo de variables (`05_shap.ipynb`).

    Args:
        ax: eje de matplotlib.
        data: filas = casos, columnas = grupos.
        fmt: formato de las anotaciones.
        limit: extremo simétrico de la escala; por defecto, el máximo absoluto.

    Returns:
        La imagen de `imshow`, por si se quiere añadir una barra de color.
    """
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
    """Dibuja el circuito de aire de la APU y sitúa cada sensor en él.

    El diagrama recorre la unidad de producción de aire en el orden en que
    circula el aire y coloca bajo cada etapa las señales que se miden allí.
    Sirve de mapa para leer el resto del análisis: cuando una figura muestra
    una anomalía en H1, se sabe que el problema está en la descarga del
    separador ciclónico y no en los depósitos.

    Returns:
        La figura de matplotlib generada.
    """
    n = len(SUBSYSTEM_ORDER)
    box_w, box_h, gap = 1.36, 0.52, 0.28
    total = n * box_w + (n - 1) * gap
    x0 = (10 - total) / 2
    y_box = 2.05

    # Altura útil: la etapa con más sensores marca el borde inferior, para que
    # el diagrama no arrastre espacio vacío.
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

        # Flecha hacia la siguiente etapa: el aire circula de izquierda a
        # derecha, del motor a los depósitos.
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
