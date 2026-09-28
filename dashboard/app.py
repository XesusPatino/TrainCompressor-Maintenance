"""Dashboard del sistema (paso 11): primera versión, para probarlo todo.

La idea (plan de los pasos 10 y 11 en `CLAUDE.md`) es la de la reproducción
de una carrera: un reloj simulado recorre junio y julio de 2020, y en cada
minuto se ve lo que sabía el sistema en ese momento.

- **Reloj simulado** (barra lateral): ir a un día y una hora, saltar a
  momentos con historia, avanzar, retroceder o reproducir.
- **Estado:** si hay alarma y la probabilidad de avería.
- **Circuito de aire**, del motor al panel, con cada tramo en rojo si delata
  una avería: la firma A se ve en las torres; la B, en el panel.
- **Gráficas** de las últimas horas, con las alarmas sombreadas.
- **Asistente:** qué hacer ante la alarma, por qué ha saltado, y preguntas
  escritas.

El dashboard no interpreta nada ni habla con la base: todo se lo pide a la
API (`api/main.py`), que tiene que estar arrancada. En PowerShell, desde la
raíz del proyecto, cada orden en su propio terminal:

    .venv/Scripts/python -m uvicorn api.main:app
    .venv/Scripts/python -m streamlit run dashboard/app.py

Se abre en http://localhost:8501.
"""

import sys
import time
from datetime import datetime
from pathlib import Path

# Streamlit solo añade dashboard/ a la ruta de importación. Se añade la raíz
# para importar de src las constantes y el estilo; nunca datos.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import API_URL  # antes que pandas (ver src/__init__.py)
from src.viz import PALETTE, SIGNAL_COLORS

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from plotly.subplots import make_subplots

# Momentos con historia, para saltar a ellos (hechos verificados en CLAUDE.md).
MOMENTOS = {
    "Operación normal · 10 jun, 12:00": "2020-06-10T12:00",
    "Firma A recién confirmada · 5 jun, 10:12 (avería UCI #3)": "2020-06-05T10:12",
    "La avería UCI #3, aún sin reparar · 8 jun, 12:20": "2020-06-08T12:20",
    "Zona gris, sin explicar · 23 jun, 12:00": "2020-06-23T12:00",
    "Firma B, confirmada a los 33 min · 8 jul, 18:50": "2020-07-08T18:50",
    "Avería UCI #4 al confirmarse: aún sin firma · 15 jul, 14:52": "2020-07-15T14:52",
    "Avería UCI #4 con la firma B ya visible · 15 jul, 17:21": "2020-07-15T17:21",
    "Arranque averiado que el modelo no ve · 17 jul, 05:19": "2020-07-17T05:19",
}
ELEGIR = "Elige un momento…"

# Doce minutos antes de la alarma de firma A del 5 de junio: al reproducir,
# se ve cómo salta.
INICIO_RELOJ = "2020-06-05T09:45"

VELOCIDADES = {"1 min/s": 1, "5 min/s": 5, "15 min/s": 15, "1 h/s": 60}
VENTANAS = {"2 h": 2, "6 h": 6, "24 h": 24}

CSS_CIRCUITO = """
<style>
.circuito {display: flex; align-items: stretch; gap: 4px; flex-wrap: wrap;}
.tramo {flex: 1 1 110px; border: 2px solid; border-radius: 10px; padding: 6px 10px;}
.tramo .nombre {font-size: 0.78rem; font-weight: 600; color: #1f2933;}
.tramo .valor {font-size: 1.3rem; font-weight: 700; line-height: 1.35;}
.tramo .detalle {font-size: 0.72rem; color: #7b8794; line-height: 1.3;}
.flecha {align-self: center; color: #7b8794; font-size: 1.1rem;}
</style>
"""


# ---------------------------------------------------------------------------
# La API
# ---------------------------------------------------------------------------
@st.cache_data(ttl=3600, max_entries=5000, show_spinner=False)
def api(ruta: str, **parametros):
    """Petición GET a la API. Se guarda en caché: la reproducción no cambia,
    y así volver a un minuto ya visto es inmediato."""
    respuesta = requests.get(f"{API_URL}{ruta}", params=parametros, timeout=120)
    respuesta.raise_for_status()
    return respuesta.json()


@st.cache_data(ttl=3600, show_spinner=False)
def preguntar(pregunta: str) -> dict:
    """Pregunta escrita al asistente (`POST /prescribe`)."""
    respuesta = requests.post(f"{API_URL}/prescribe", json={"pregunta": pregunta}, timeout=120)
    respuesta.raise_for_status()
    return respuesta.json()


def num(valor: float, decimales: int = 2) -> str:
    """Número con coma decimal, como en las respuestas del asistente. Sumar 0,0
    convierte el «-0,00» de un valor negativo diminuto en «0,00»."""
    return f"{round(valor, decimales) + 0.0:.{decimales}f}".replace(".", ",")


def citas(fuentes: list) -> str:
    return " ".join(f"`{f}`" for f in fuentes)


# ---------------------------------------------------------------------------
# El reloj simulado
# ---------------------------------------------------------------------------
def _limitar(momento: pd.Timestamp) -> pd.Timestamp:
    ss = st.session_state
    return min(max(momento, ss.inicio), ss.fin)


def _mover(minutos: int) -> None:
    st.session_state.momento = _limitar(st.session_state.momento + pd.Timedelta(minutes=minutos))


def _desde_selectores() -> None:
    ss = st.session_state
    ss.momento = _limitar(pd.Timestamp(datetime.combine(ss.fecha, ss.hora)))


def _ir_a_momento() -> None:
    ss = st.session_state
    if ss.elegido in MOMENTOS:
        ss.momento = pd.Timestamp(MOMENTOS[ss.elegido])
    ss.elegido = ELEGIR


def barra_lateral(resumen: dict) -> None:
    ss = st.session_state
    with st.sidebar:
        st.header("Reloj simulado")
        st.caption("Junio y julio de 2020, minuto a minuto. El sistema solo sabe "
                   "lo ocurrido hasta el momento elegido.")
        st.selectbox("Ir a un momento", [ELEGIR, *MOMENTOS], key="elegido", on_change=_ir_a_momento)
        dia, hora = st.columns(2)
        dia.date_input("Día", key="fecha", min_value=ss.inicio.date(), max_value=ss.fin.date(),
                       format="DD/MM/YYYY", on_change=_desde_selectores)
        hora.time_input("Hora", key="hora", step=60, on_change=_desde_selectores)
        for columna, (etiqueta, minutos) in zip(st.columns(4), [("−1 h", -60), ("−10'", -10),
                                                                ("+10'", 10), ("+1 h", 60)]):
            columna.button(etiqueta, on_click=_mover, args=(minutos,), width="stretch")
        st.toggle("Reproducir", key="reproduciendo")
        st.select_slider("Velocidad", options=list(VELOCIDADES), key="velocidad")
        st.radio("Horas en las gráficas", list(VENTANAS), index=1, key="ventana", horizontal=True)

        st.divider()
        modelo, politica = resumen["modelo"], resumen["politica_alarma"]
        st.caption(
            f"**Modelo:** {modelo['nombre']} ({modelo['algoritmo']}, v{modelo['version']}), "
            f"umbral {num(modelo['umbral'])}.  \n"
            f"**Alarma:** {politica['duracion_min']} minutos sobre el umbral; se cierra tras "
            f"{politica['hueco_min']} minutos por debajo.  \n"
            f"**Asistente:** {resumen['fichas']} fichas, {resumen['fragmentos']} frases con fuente.  \n"
            f"**API:** {API_URL}"
        )


# ---------------------------------------------------------------------------
# Lo que se ve
# ---------------------------------------------------------------------------
def aviso_de_estado(estado: dict, momento: pd.Timestamp) -> None:
    """Una franja arriba: alarma, probabilidad sobre el umbral o sin alarma."""
    p, umbral, alarma = estado["probabilidad"], estado["umbral"], estado["alarma"]
    if alarma:
        inicio = pd.Timestamp(alarma["inicio"])
        st.error(f"**Alarma** desde el {inicio:%d/%m a las %H:%M} · lleva {alarma['minutos']} minutos · "
                 f"probabilidad {num(p)} (umbral {num(umbral)})", icon="🚨")
    elif estado["supera_umbral"]:
        st.warning(f"La probabilidad ({num(p)}) supera el umbral ({num(umbral)}). Si sigue así "
                   "15 minutos, salta la alarma.", icon="⚠️")
    else:
        st.success(f"Sin alarma · probabilidad {num(p)} (umbral {num(umbral)})", icon="✅")
    minuto = pd.Timestamp(estado["minuto"])
    if momento - minuto > pd.Timedelta(minutes=2):
        st.info(f"Sin datos desde el {minuto:%d/%m a las %H:%M}: hay un hueco en el registro. "
                "Se enseña el último minuto con datos.")


def circuito(tramos: list, ultima: pd.Series | None) -> None:
    """El circuito de aire, del motor al panel: la «pista» de la idea de F1.

    Describe el último minuto; la firma (A o B) la da el asistente."""
    extra = {}
    if ultima is not None:
        extra = {"Compresor": f"aceite {num(ultima['Oil_temperature'], 1)} °C"}
    cajas = []
    for t in tramos:
        color = (PALETTE["danger"] if t["alerta"]
                 else PALETTE["muted"] if t["estado"] == "parado" else PALETTE["secondary"])
        decimales = 0 if t["unidad"] == "%" else 2
        detalle = t["senal"] + (f" · {t['estado']}" if t["estado"] else "")
        cajas.append(
            f"<div class='tramo' style='border-color:{color}'>"
            f"<div class='nombre'>{t['tramo']}</div>"
            f"<div class='valor' style='color:{color}'>{num(t['valor'], decimales)} {t['unidad']}</div>"
            f"<div class='detalle'>{detalle}</div>"
            f"<div class='detalle'>{extra.get(t['tramo'], '&nbsp;')}</div></div>")
    st.markdown(CSS_CIRCUITO + "<div class='circuito'>" + "<div class='flecha'>➜</div>".join(cajas)
                + "</div>", unsafe_allow_html=True)


def graficas(serie: pd.DataFrame, alarmas: list, momento: pd.Timestamp,
             umbral: float, referencias: dict) -> None:
    """Probabilidad y las señales que separan las firmas, con las alarmas sombreadas."""
    filas = [
        ("probabilidad", "Probabilidad", PALETTE["violet"], umbral),
        ("pct_carga_60min", "% en carga (1 h)", PALETTE["primary"], referencias["carga_continua_pct"]),
        ("DV_pressure", "DV_pressure (bar)", SIGNAL_COLORS["DV_pressure"], referencias["dv_pressure_firma_a_bar"]),
        ("TP3", "TP3 (bar)", SIGNAL_COLORS["TP3"], referencias["presion_lps_bar"]),
        ("Motor_current", "Corriente (A)", SIGNAL_COLORS["Motor_current"], referencias["corriente_carga_A"]),
    ]
    fig = make_subplots(rows=len(filas), cols=1, shared_xaxes=True, vertical_spacing=0.035)
    for i, (columna, titulo, color, referencia) in enumerate(filas, 1):
        fig.add_trace(go.Scatter(x=serie["timestamp"], y=serie[columna], mode="lines", name=titulo,
                                 line=dict(color=color, width=1.8)), row=i, col=1)
        fig.add_hline(y=referencia, line_dash="dot", line_color=PALETTE["danger"] if i == 1 else PALETTE["muted"],
                      line_width=1, row=i, col=1)
        fig.update_yaxes(title_text=titulo, title_font_size=11, row=i, col=1)
    fig.update_yaxes(range=[0, 1], row=1, col=1)
    fig.update_yaxes(range=[0, 100], row=2, col=1)

    lps = serie[serie["LPS"] >= 0.5]  # el presostato de baja, sobre la curva de TP3
    fig.add_trace(go.Scatter(x=lps["timestamp"], y=lps["TP3"], mode="markers", name="LPS activo",
                             marker=dict(color=PALETTE["danger"], size=5, symbol="x")), row=4, col=1)
    for a in alarmas:
        fig.add_vrect(x0=a["inicio"], x1=momento if a["activa"] else a["ultimo_minuto_sobre_umbral"],
                      fillcolor=PALETTE["danger"], opacity=0.10, line_width=0, row="all", col=1)

    fig.update_layout(height=620, margin=dict(l=10, r=10, t=10, b=10), showlegend=False,
                      hovermode="x unified", separators=",.")
    fig.update_xaxes(tickformat="%d/%m %H:%M")
    st.plotly_chart(fig, config={"displaylogo": False})


def barras_de_motivos(motivos: list) -> go.Figure:
    """Cuánto suma cada señal física a la probabilidad (SHAP)."""
    motivos = motivos[::-1]  # el primero, arriba
    fig = go.Figure(go.Bar(
        x=[m["valor_shap"] for m in motivos],
        y=[f"{m['grupo']}<br><sub>{m['senal']} = {num(m['valor_senal'])}</sub>" for m in motivos],
        orientation="h", marker_color=PALETTE["accent"],
        text=[f"+{num(m['valor_shap'])}" for m in motivos], textposition="auto",
    ))
    fig.update_layout(height=80 + 55 * len(motivos), margin=dict(l=10, r=10, t=10, b=10),
                      xaxis_title="Contribución a la probabilidad", separators=",.")
    return fig


def que_hacer(respuesta: dict) -> None:
    """La respuesta del asistente a la alarma, con su plantilla fija."""
    st.markdown(f"**Qué se ve** · en {respuesta['minutos']} minutos de alarma")
    st.write(respuesta["se_ve"])
    if not respuesta["compatibles"]:
        st.warning("No lo sé: las señales no encajan con ningún patrón de la base de conocimiento.")
    else:
        st.markdown(f"**Compatible con** · patrón «{respuesta['patron']}»; no es un diagnóstico")
        st.markdown("\n".join(f"- **{c['ficha']}** · {c['titulo']}" for c in respuesta["compatibles"]))
        for titulo, vinetas in (("Qué comprobar", respuesta["comprobar"]), ("Gravedad", respuesta["gravedad"])):
            st.markdown(f"**{titulo}**")
            st.markdown("\n".join(f"- {v['texto']} {citas(v['fuentes'])}" for v in vinetas))
    for aviso in respuesta["avisos"]:
        st.caption(f"⚠️ {aviso}")
    with st.expander("Respuesta completa, con las fuentes"):
        st.code(respuesta["texto"], language=None, wrap_lines=True)


def respuesta_a_pregunta(respuesta: dict) -> None:
    if respuesta["no_lo_se"]:
        st.markdown(f"No lo sé: nada de la base de conocimiento se parece lo bastante a la pregunta "
                    f"(similitud {num(respuesta['puntuacion'])}, umbral {num(respuesta['umbral'])}).")
    for c in respuesta["compatibles"]:
        st.markdown(f"**{c['ficha']} · {c['titulo']}** (similitud {num(c['puntuacion'])})  \n"
                    f"«{c['texto']}» {citas(c['fuentes'])}  \n"
                    f"*En común con la pregunta: {', '.join(c['palabras'])}*")
    for aviso in respuesta["avisos"]:
        st.caption(f"⚠️ {aviso}")


def asistente(estado: dict, momento: pd.Timestamp) -> None:
    ss = st.session_state
    iso = momento.isoformat()
    hacer, porque, preguntas = st.tabs(["Qué hacer", "Por qué", "Preguntar"])

    with hacer:
        if estado["alarma"]:
            que_hacer(api("/prescribe", momento=iso))
        else:
            st.info("No hay ninguna alarma activa. Cuando salte una, aquí aparecerá con qué avería es "
                    "compatible, qué comprobar y su gravedad, con sus fuentes.")

    with porque:
        if estado["alarma"] or estado["supera_umbral"]:
            explicacion = api("/explain", momento=iso)
            if explicacion["motivos_alarma"]:
                st.markdown("**Motivos de la alarma** · SHAP medio de sus 15 primeros minutos")
                st.plotly_chart(barras_de_motivos(explicacion["motivos_alarma"]), config={"displaylogo": False})
            if explicacion["motivos_minuto"]:
                st.markdown(f"**Motivos de este minuto** · {pd.Timestamp(explicacion['minuto']):%H:%M}")
                st.plotly_chart(barras_de_motivos(explicacion["motivos_minuto"]), config={"displaylogo": False})
            else:
                st.caption("Este minuto no supera el umbral: no tiene motivos guardados.")
        else:
            st.info("Este minuto no supera el umbral: no hay nada que explicar.")
        st.caption("Cada barra es lo que suma esa señal física a la probabilidad de avería. El modelo "
                   "parte de 0,50, y la alarma exige llegar a 0,70.")

    with preguntas:
        for pregunta, respuesta in ss.preguntas:
            with st.chat_message("user"):
                st.write(pregunta)
            with st.chat_message("assistant"):
                respuesta_a_pregunta(respuesta)
        nueva = st.chat_input("Por ejemplo: ¿por qué el compresor no para de cargar?")
        if nueva:
            ss.preguntas.append((nueva, preguntar(nueva)))
            st.rerun()


# ---------------------------------------------------------------------------
# La página
# ---------------------------------------------------------------------------
st.set_page_config(page_title="MetroPT-3 · Mantenimiento", page_icon="🚆", layout="wide")

try:
    resumen = api("/")
except requests.ConnectionError:
    st.error(f"No hay conexión con la API en {API_URL}. Arráncala antes, en PowerShell y desde la raíz "
             "del proyecto (tarda unos 15 segundos), y recarga esta página:")
    st.code(".venv/Scripts/python -m uvicorn api.main:app", language="bash")
    st.stop()

ss = st.session_state
if "momento" not in ss:
    ss.inicio = pd.Timestamp(resumen["periodo"]["inicio"])
    ss.fin = pd.Timestamp(resumen["periodo"]["fin"])
    ss.momento = pd.Timestamp(INICIO_RELOJ)
    ss.preguntas = []
# Los selectores de día y hora siguen al reloj; se fijan antes de dibujarlos.
ss.fecha, ss.hora = ss.momento.date(), ss.momento.time()

barra_lateral(resumen)

momento = ss.momento
iso = momento.isoformat()
estado = api("/predict", momento=iso)
desde = max(momento - pd.Timedelta(hours=VENTANAS[ss.ventana]), ss.inicio)
serie = pd.DataFrame(api("/serie", desde=desde.isoformat(), hasta=iso))
if not serie.empty:
    serie["timestamp"] = pd.to_datetime(serie["timestamp"])
    # Minutos sin datos como huecos, para que las líneas no los crucen.
    serie = (serie.set_index("timestamp").reindex(pd.date_range(desde.floor("min"), momento, freq="min"))
             .rename_axis("timestamp").reset_index())
alarmas = [a for a in api("/alarmas", momento=iso)
           if pd.Timestamp(a["ultimo_minuto_sobre_umbral"]) >= desde or a["activa"]]

st.title("Compresor de la APU · MetroPT-3")
st.caption(f"Reproducción de junio y julio de 2020 · **{momento:%d/%m/%Y, %H:%M}**")
aviso_de_estado(estado, momento)

probabilidad, pista = st.columns([1, 6], vertical_alignment="center")
probabilidad.metric("Probabilidad", num(estado["probabilidad"]), border=True,
                    help=f"Probabilidad de avería según el Random Forest. La alarma exige "
                         f"{num(estado['umbral'])} durante 15 minutos.")
with pista:
    ultima = serie.dropna(subset=["TP3"]).iloc[-1] if not serie.empty and serie["TP3"].notna().any() else None
    circuito(estado["circuito"], ultima)

izquierda, derecha = st.columns([3, 2], gap="medium")
with izquierda:
    st.subheader(f"Últimas {ss.ventana}")
    if serie.empty:
        st.info("No hay datos en este tramo.")
    else:
        graficas(serie, alarmas, momento, estado["umbral"], resumen["referencias"])
with derecha:
    st.subheader("Asistente")
    asistente(estado, momento)

# Reproducción: avanza el reloj y vuelve a dibujar la página.
if ss.reproduciendo and ss.momento < ss.fin:
    time.sleep(1)
    ss.momento = min(ss.momento + pd.Timedelta(minutes=VELOCIDADES[ss.velocidad]), ss.fin)
    st.rerun()
