"""Dashboard del sistema (fase 10), versión 2: panel de telemetría en oscuro.

Inspirado en un panel de telemetría de F1 que enseñó el autor, con lo que
tiene sentido para el compresor de un tren (decisiones del autor del
30/09/2026):

- **Esquema de la unidad de producción de aire**, donde el de F1 tiene el
  circuito: cada pieza con su valor en ese minuto. Se pone **en rojo** si hay
  una alarma y el asistente la señala con una ficha de gravedad «Alta», y
  **en naranja** si es un aviso: una señal fuera de lo normal, o una avería
  de gravedad baja o sin determinar. La regla está en `src/sistema.py`
  (`equipo()`); el dashboard solo pinta.
- **Alarmas** del periodo, donde el de F1 tiene la clasificación: cada una
  con su diagnóstico y la decisión del operario.
- **Telemetría** del minuto y **gráficas** de las últimas horas.
- **Reloj simulado:** reproducir, pausar y saltar a momentos con historia.
- **Asistente:** qué hacer, con los botones para confirmar o descartar la
  alarma; por qué ha saltado (SHAP), y preguntas escritas.

El recorrido del tren por un mapa queda como extra opcional: MetroPT-3 no
tiene GPS (ver el plan en `CLAUDE.md`).

Solo habla con la API (`api/main.py`), que tiene que estar arrancada. En
PowerShell, desde la raíz del proyecto, cada orden en su propio terminal:

    .venv/Scripts/python -m uvicorn api.main:app
    .venv/Scripts/python -m streamlit run dashboard/app.py

Se abre en http://localhost:8501, o en un minuto concreto con
http://localhost:8501/?momento=2020-07-15T17:21. Qué es cada parte y cómo
se usa: `docs/guia-dashboard.md`. La primera versión, más sencilla, está en
el historial de git (commit «Create First Dashboard»).
"""

import sys
from datetime import datetime
from pathlib import Path

# Streamlit solo añade dashboard/ a la ruta de importación. Se añade la raíz
# para importar de src la dirección de la API y los colores de las señales;
# nunca datos.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import API_URL  # antes que pandas (ver src/__init__.py)
from src.viz import SIGNAL_COLORS

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from esquema import COLOR, COLOR_GRAVEDAD, TENUE, como_imagen, esquema, num

# ---------------------------------------------------------------------------
# Presentación
# ---------------------------------------------------------------------------
REJILLA = "#1f2937"

# Momentos con historia (hechos verificados en CLAUDE.md): etiqueta corta,
# minuto y por qué merece la pena verlo.
MOMENTOS = {
    "10 jun · normal": ("2020-06-10T12:00", "Operación normal: el compresor alterna carga y vacío."),
    "5 jun · firma A": ("2020-06-05T10:12", "Avería UCI #3 recién confirmada, de firma A: DV_pressure alta "
                                           "en carga, compatible con aire escapando por las purgas de las "
                                           "torres secadoras."),
    "8 jun · sin reparar": ("2020-06-08T12:20", 'La única "falsa" alarma: es la avería del 5 de junio, '
                                                "que aún no se había reparado."),
    "23 jun · registro congelado": ("2020-06-23T12:00", "El registro repite la misma lectura desde el 22 de "
                                                        "junio por la tarde: no son datos del compresor, y el "
                                                        "sistema avisa de que no son fiables (ficha F6)."),
    "8 jul · firma B": ("2020-07-08T18:55", "Firma B, confirmada a los 44 minutos: compatible con una "
                                            "pérdida en la tubería de los consumidores."),
    "15 jul · sin firma": ("2020-07-15T14:55", "Avería UCI #4 al confirmarse: todavía no se ve la firma."),
    "15 jul · firma B": ("2020-07-15T17:21", "Avería UCI #4 con el presostato de baja activo: la firma B, "
                                             "ya visible."),
    "17 jul · arranque averiado": ("2020-07-17T05:19", "El tren arranca ya averiado tras tres horas parado. "
                                                       "El modelo lo detecta (0,88 a las 05:20) aunque "
                                                       "DV_pressure resta: firma B."),
}

# Doce minutos antes de la alarma de firma A del 5 de junio: al reproducir,
# se ve cómo se encienden las piezas.
INICIO_RELOJ = "2020-06-05T09:45"

VELOCIDADES = {"1 min/s": 1, "5 min/s": 5, "15 min/s": 15, "1 h/s": 60}
VENTANAS = {"2 h": 2, "6 h": 6, "24 h": 24}

CSS = """
<style>
[data-testid="stMainBlockContainer"], .block-container {padding-top: 4.6rem; padding-bottom: 1rem;}
.titulo {font-size: 1.5rem; font-weight: 700; line-height: 1.2; margin: 0;}
.subtitulo {color: #94a3b8; font-size: .85rem; margin: .25rem 0 .6rem;}
.etiqueta {color: #94a3b8; font-size: .7rem; letter-spacing: .12em; text-transform: uppercase;
           margin-bottom: .35rem;}
.leyenda {font-size: .78rem; color: #cbd5e1; line-height: 1.9;}
.leyenda span {margin-right: .9rem; white-space: nowrap;}
.punto {width: .62rem; height: .62rem; border-radius: 50%; display: inline-block; margin-right: .3rem;
        vertical-align: -1px;}
.estado {border-radius: .5rem; padding: .5rem .8rem; font-weight: 600; font-size: .9rem; margin: .2rem 0;}
table.alarmas {width: 100%; border-collapse: collapse; font-size: .8rem; font-variant-numeric: tabular-nums;}
table.alarmas th {color: #94a3b8; font-weight: 500; text-align: left; font-size: .66rem; letter-spacing: .08em;
                  text-transform: uppercase; padding: .2rem .45rem; border-bottom: 1px solid #1f2937;}
table.alarmas td {padding: .26rem .45rem; border-bottom: 1px solid #151c27; white-space: nowrap;}
table.alarmas tr.activa td {background: rgba(239, 68, 68, .13);}
.chip {padding: .05rem .5rem; border-radius: .7rem; font-size: .72rem; font-weight: 600; white-space: nowrap;}
.tarjetas {display: grid; grid-template-columns: repeat(auto-fit, minmax(112px, 1fr)); gap: .45rem;}
.tarjeta {background: #101722; border: 1px solid #1f2937; border-radius: .55rem; padding: .45rem .6rem;}
.tarjeta .etiqueta {font-size: .6rem; letter-spacing: .08em; white-space: nowrap;}
.tarjeta .v {font-size: 1.3rem; font-weight: 700; font-variant-numeric: tabular-nums; line-height: 1.15;
             white-space: nowrap;}
.tarjeta .u {font-size: .78rem; color: #94a3b8; margin-left: .15rem; font-weight: 500;}
.tarjeta .n {font-size: .7rem; color: #94a3b8; margin-top: .3rem;}
.barra {height: .32rem; background: #1f2937; border-radius: .2rem; margin-top: .4rem; position: relative;}
.barra > div.relleno {height: 100%; border-radius: .2rem;}
.marca {position: absolute; top: -.2rem; width: 2px; height: .72rem; background: #e5e7eb;}
.reloj {font-size: 1.55rem; font-weight: 700; font-variant-numeric: tabular-nums; text-align: right; white-space: nowrap;
        line-height: 1.1;}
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


def _decidir(momento: str, averia: bool) -> None:
    """El operario confirma o descarta la alarma activa (`POST /confirmar`)."""
    try:
        respuesta = requests.post(f"{API_URL}/confirmar", json={"momento": momento, "averia": averia},
                                  timeout=120)
        respuesta.raise_for_status()
        st.session_state.aviso_decision = None
    except requests.RequestException as error:
        st.session_state.aviso_decision = f"No se ha podido guardar la decisión: {error}"
    api.clear()  # cambian el estado de la alarma y la tabla de alarmas


# ---------------------------------------------------------------------------
# Formatos
# ---------------------------------------------------------------------------
def duracion(minutos: int) -> str:
    return f"{minutos // 60} h {minutos % 60:02d} min" if minutos >= 60 else f"{minutos} min"


def chip(texto: str, color: str) -> str:
    return f"<span class='chip' style='background:{color}26; color:{color}'>{texto}</span>"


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
        minuto, explicacion = MOMENTOS[ss.elegido]
        ss.momento = pd.Timestamp(minuto)
        ss.explicacion = f"**{ss.elegido}.** {explicacion}"
    ss.elegido = None


def _alternar() -> None:
    """Reproducir o pausar. Hay que volver a dibujar la página entera, porque
    el intervalo de refresco del panel se fija al crearlo."""
    ss = st.session_state
    ss.reproduciendo = not ss.reproduciendo
    ss.reiniciar = True


# ---------------------------------------------------------------------------
# Las demás piezas de la página
# ---------------------------------------------------------------------------
def franja_de_estado(estado: dict) -> str:
    alarma, p, umbral = estado["alarma"], estado["probabilidad"], estado["umbral"]
    congelado = estado.get("registro_congelado")
    # Una alarma activa manda sobre el registro congelado: nunca se tapa una avería
    # (decidido por el autor el 19/10/2026). El aviso del registro sale igual bajo el esquema.
    if alarma:
        inicio = pd.Timestamp(alarma["inicio"])
        color, texto = COLOR["alarma"], (f"ALARMA · {alarma['patron']} · desde el {inicio:%d/%m a las %H:%M} · "
                                         f"{duracion(alarma['minutos'])}")
    elif congelado:
        desde = pd.Timestamp(congelado["desde"])
        color, texto = COLOR["parado"], (f"DATOS NO FIABLES · el registro repite la misma lectura desde el "
                                         f"{desde:%d/%m a las %H:%M}: sin probabilidad hasta que vuelvan "
                                         "datos reales")
    elif estado["supera_umbral"]:
        color, texto = COLOR["aviso"], (f"AVISO · la probabilidad ({num(p)}) supera el umbral ({num(umbral)}): "
                                        "si sigue así 15 minutos, salta la alarma")
    else:
        color, texto = COLOR["normal"], f"SIN ALARMA · probabilidad {num(p)} (umbral {num(umbral)})"
    return (f"<div class='estado' style='background:{color}1f; color:{color}; border:1px solid {color}66'>"
            f"{texto}</div>")


def tabla_de_alarmas(alarmas: list) -> str:
    """Las alarmas hasta el momento, la más reciente arriba: la «clasificación»."""
    if not alarmas:
        return "<div class='subtitulo'>Todavía no ha saltado ninguna alarma en junio-julio.</div>"
    filas = []
    for n, a in reversed(list(enumerate(alarmas, 1))):
        f = a["fichas"][0] if a["fichas"] else None
        decision = a["decision"]
        operario = ("pendiente" if decision is None
                    else chip("avería confirmada", COLOR["alarma"]) if decision["averia"]
                    else chip("falsa alarma", TENUE))
        filas.append(
            f"<tr class='{'activa' if a['activa'] else ''}'>"
            f"<td>{n}</td><td>{pd.Timestamp(a['inicio']):%d/%m %H:%M}</td>"
            f"<td>{'en curso · ' if a['activa'] else ''}{duracion(a['duracion_min'])}</td>"
            f"<td>{a['patron']}</td>"
            f"<td>{(f['ficha'] + ' · ' + f['titulo']) if f else 'ninguna ficha'}</td>"
            f"<td>{chip(f['gravedad'], COLOR_GRAVEDAD.get(f['gravedad'], TENUE)) if f else ''}</td>"
            f"<td>{num(a['prob_max'])}</td><td>{operario}</td></tr>")
    return ("<table class='alarmas'><tr><th>#</th><th>Inicio</th><th>Duración</th><th>Patrón</th>"
            "<th>Compatible con</th><th>Gravedad</th><th>P. máx.</th><th>Operario</th></tr>"
            + "".join(filas) + "</table>")


def tarjetas(estado: dict, referencias: dict) -> str:
    """Telemetría del minuto, al estilo de los indicadores del piloto."""
    piezas = {p["pieza"]: p for p in estado["equipo"]}
    motor, compresor, panel = piezas["Motor"], piezas["Compresor"], piezas["Panel neumático"]
    p, umbral = estado["probabilidad"], estado["umbral"]
    color_p = (COLOR["alarma"] if estado["alarma"] else COLOR["aviso"] if estado["supera_umbral"]
               else "#f8fafc")

    def barra(fraccion, color, marcas=()):
        marcas_html = "".join(f"<div class='marca' style='left:{100 * m:.1f}%'></div>" for m in marcas)
        return (f"<div class='barra'><div class='relleno' style='width:{100 * min(max(fraccion, 0), 1):.1f}%; "
                f"background:{color}'></div>{marcas_html}</div>")

    corriente_max = 7.0  # la ficha del dataset da 7 A en carga
    lps = panel.get("lps")
    return (
        "<div class='tarjetas'>"
        f"<div class='tarjeta'><div class='etiqueta'>Probabilidad</div>"
        f"<div class='v' style='color:{color_p}'>{num(p)}</div>"
        f"{barra(p, color_p, [umbral])}<div class='n'>umbral {num(umbral)}</div></div>"
        f"<div class='tarjeta'><div class='etiqueta'>En carga (1 h)</div>"
        f"<div class='v'>{num(compresor['valor'], 0)}<span class='u'>%</span></div>"
        f"{barra(compresor['valor'] / 100, COLOR[compresor['nivel']], [referencias['carga_continua_pct'] / 100])}"
        f"<div class='n'>{compresor['lectura']}</div></div>"
        f"<div class='tarjeta'><div class='etiqueta'>Corriente</div>"
        f"<div class='v'>{num(motor['valor'], 1)}<span class='u'>A</span></div>"
        f"{barra(motor['valor'] / corriente_max, '#38bdf8', [referencias['corriente_parado_A'] / corriente_max, referencias['corriente_carga_A'] / corriente_max])}"
        f"<div class='n'>motor {motor['lectura']}</div></div>"
        f"<div class='tarjeta'><div class='etiqueta'>Aceite</div>"
        f"<div class='v'>{num(compresor.get('aceite'), 1)}<span class='u'>°C</span></div>"
        f"<div class='n' style='margin-top:.75rem'>temperatura del compresor</div></div>"
        f"<div class='tarjeta' style='background:{COLOR['alarma'] + '33' if lps else '#101722'}; "
        f"border-color:{COLOR['alarma'] if lps else '#1f2937'}'><div class='etiqueta'>LPS</div>"
        f"<div class='v' style='color:{COLOR['alarma'] if lps else '#475569'}'>{'ACTIVO' if lps else 'inactivo'}</div>"
        f"<div class='n'>presostato de baja (&lt; 7 bar)</div></div>"
        "</div>")


def _estilo(fig: go.Figure, alto: int) -> go.Figure:
    fig.update_layout(template="plotly_dark", height=alto, margin=dict(l=6, r=6, t=26, b=6),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#cbd5e1", size=11), separators=",.", hovermode="x unified",
                      legend=dict(orientation="h", y=1.14, x=1, xanchor="right", bgcolor="rgba(0,0,0,0)"))
    fig.update_xaxes(gridcolor=REJILLA, tickformat="%d/%m %H:%M", showline=False)
    fig.update_yaxes(gridcolor=REJILLA, zeroline=False)
    return fig


def _sombrear(fig: go.Figure, alarmas: list, momento: pd.Timestamp, rotular: bool = False) -> None:
    for a in alarmas:
        fin = momento if a["activa"] else pd.Timestamp(a["ultimo_minuto_sobre_umbral"])
        fig.add_vrect(x0=a["inicio"], x1=fin, fillcolor=COLOR["alarma"], opacity=0.12, line_width=0)
        if rotular:
            f = a["fichas"][0]["ficha"] if a["fichas"] else "sin ficha"
            fig.add_annotation(x=a["inicio"], y=1.02, yref="paper", text=f"{a['patron']} · {f}",
                               showarrow=False, xanchor="left", font=dict(color=COLOR["alarma"], size=11))


def mostrar(fig: go.Figure) -> None:
    st.plotly_chart(fig, theme=None, config={"displaylogo": False, "displayModeBar": False})


def grafica_probabilidad(serie, alarmas, momento, umbral) -> go.Figure:
    fig = go.Figure(go.Scatter(x=serie["timestamp"], y=serie["probabilidad"], mode="lines", name="probabilidad",
                               line=dict(color="#a78bfa", width=2), fill="tozeroy",
                               fillcolor="rgba(167,139,250,.10)"))
    fig.add_hline(y=umbral, line_dash="dash", line_color=COLOR["alarma"], line_width=1.2,
                  annotation_text=f"umbral {num(umbral)}", annotation_position="top left",
                  annotation_font_color=COLOR["alarma"])
    _sombrear(fig, alarmas, momento, rotular=True)
    fig.update_yaxes(range=[0, 1.05], title_text="probabilidad de avería")
    return _estilo(fig, 270)


def grafica_presiones(serie, alarmas, momento, referencias) -> go.Figure:
    fig = go.Figure()
    for senal in ("TP3", "DV_pressure"):
        fig.add_trace(go.Scatter(x=serie["timestamp"], y=serie[senal], mode="lines", name=senal,
                                 line=dict(color=SIGNAL_COLORS[senal], width=1.8)))
    fig.add_hline(y=referencias["presion_lps_bar"], line_dash="dot", line_color=TENUE, line_width=1,
                  annotation_text="LPS < 7 bar", annotation_position="bottom right",
                  annotation_font_color=TENUE)
    fig.add_hline(y=referencias["dv_pressure_firma_a_bar"], line_dash="dot", line_color=TENUE, line_width=1)
    _sombrear(fig, alarmas, momento)
    fig.update_yaxes(title_text="bar")
    return _estilo(fig, 215)


def grafica_carga_y_lps(serie, alarmas, momento) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=serie["timestamp"], y=100 * serie["DV_eletric"], mode="lines",
                             name="válvula en carga", line=dict(color=COLOR["normal"], width=1.2, shape="hv"),
                             fill="tozeroy", fillcolor="rgba(34,197,94,.15)"))
    fig.add_trace(go.Scatter(x=serie["timestamp"], y=100 * serie["LPS"], mode="lines",
                             name="LPS activo", line=dict(color=COLOR["alarma"], width=1.2, shape="hv"),
                             fill="tozeroy", fillcolor="rgba(239,68,68,.25)"))
    _sombrear(fig, alarmas, momento)
    fig.update_yaxes(range=[0, 105], title_text="% del minuto")
    return _estilo(fig, 165)


def barras_de_motivos(motivos: list) -> go.Figure:
    """Qué parte del empuje hacia la alarma aporta cada señal física (SHAP)."""
    motivos = motivos[::-1]  # el primero, arriba
    fig = go.Figure(go.Bar(
        x=[100 * m["peso"] for m in motivos],
        y=[f"{m['grupo']}<br><sub>{m['senal']} = {num(m['valor_senal'])}</sub>" for m in motivos],
        orientation="h", marker_color=COLOR["aviso"],
        text=[f"{100 * m['peso']:.0f} %" for m in motivos], textposition="auto"))
    fig = _estilo(fig, 70 + 52 * len(motivos))
    fig.update_layout(margin=dict(l=6, r=6, t=6, b=6), hovermode=False)
    fig.update_xaxes(tickformat=None, range=[0, 100], title_text="% del empuje hacia la alarma")
    return fig


# ---------------------------------------------------------------------------
# Paneles del asistente
# ---------------------------------------------------------------------------
def panel_que_hacer(estado: dict, iso: str) -> None:
    st.markdown("<div class='etiqueta'>Qué hacer</div>", unsafe_allow_html=True)
    alarma = estado["alarma"]
    if not alarma:
        st.caption("No hay ninguna alarma activa. Cuando salte una, aquí aparecerán la avería con la que es "
                   "compatible, qué comprobar y su gravedad, con sus fuentes.")
        return
    respuesta = api("/prescribe", momento=iso)
    st.markdown(f"**Qué se ve** · en {respuesta['minutos']} minutos de alarma  \n{respuesta['se_ve']}")
    if alarma["fichas"]:
        chips = " ".join(chip(f"{f['ficha']} · {f['titulo']} · {f['gravedad'].lower()}",
                              COLOR_GRAVEDAD.get(f["gravedad"], TENUE)) for f in alarma["fichas"])
        st.markdown(f"**Compatible con** (patrón \"{alarma['patron']}\"; no es un diagnóstico)<br>{chips}",
                    unsafe_allow_html=True)
        st.markdown("**Qué comprobar**  \n" + "\n".join(f"- {v['texto']} {citas(v['fuentes'])}"
                                                      for v in respuesta["comprobar"]))
    else:
        st.warning("No lo sé: las señales no encajan con ningún patrón de la base de conocimiento.")

    decision = alarma["decision"]
    estado_decision = ("**pendiente**" if decision is None
                       else f"**avería confirmada** (severidad {decision['severidad']})" if decision["averia"]
                       else "**falsa alarma**")
    st.markdown(f"**Tu decisión:** {estado_decision}")
    confirmar, descartar = st.columns(2)
    confirmar.button("Confirmar avería", on_click=_decidir, args=(iso, True), type="primary", width="stretch")
    descartar.button("Falsa alarma", on_click=_decidir, args=(iso, False), width="stretch")
    if st.session_state.get("aviso_decision"):
        st.error(st.session_state.aviso_decision)
    st.caption("Se guarda en la base (Historico_Incidencias). Una avería confirmada entra en la etiqueta "
               "con la que se reentrenaría el modelo.")
    with st.expander("Gravedad, avisos y respuesta completa"):
        st.markdown("\n".join(f"- {v['texto']} {citas(v['fuentes'])}" for v in respuesta["gravedad"]))
        for aviso in respuesta["avisos"]:
            st.caption(f"⚠️ {aviso}")
        st.code(respuesta["texto"], language=None, wrap_lines=True)


def panel_por_que(estado: dict, iso: str) -> None:
    st.markdown("<div class='etiqueta'>Por qué ha saltado</div>", unsafe_allow_html=True)
    if not (estado["alarma"] or estado["supera_umbral"]):
        st.caption("Este minuto no supera el umbral: no hay nada que explicar.")
        return
    explicacion = api("/explain", momento=iso)
    if explicacion["motivos_alarma"]:
        st.caption("Motivos de la alarma: SHAP medio de sus 15 primeros minutos")
        mostrar(barras_de_motivos(explicacion["motivos_alarma"]))
    if explicacion["motivos_minuto"]:
        st.caption(f"Motivos de este minuto ({pd.Timestamp(explicacion['minuto']):%H:%M})")
        mostrar(barras_de_motivos(explicacion["motivos_minuto"]))
    else:
        st.caption("Este minuto no supera el umbral: no tiene motivos guardados.")
    st.caption("Cada barra es la parte de lo que empuja hacia la alarma que aporta esa señal física (SHAP). "
               "Solo salen las que aportan al menos el 10 %; las que frenan la alarma no salen aquí.")


def respuesta_a_pregunta(respuesta: dict) -> None:
    if not respuesta["compatibles"]:
        st.markdown("No lo sé: ninguna ficha de la base de conocimiento comparte palabras con la pregunta.")
    elif respuesta["confianza"] == "baja":
        st.markdown(f"No encuentro una ficha que encaje claramente con la pregunta "
                    f"(similitud {num(respuesta['puntuacion'])}, por debajo de {num(respuesta['umbral'])}). "
                    "Lo más parecido es esto; compruébalo antes de usarlo:")
    else:
        st.markdown("Fichas compatibles, de más a menos parecida:")
    for c in respuesta["compatibles"]:
        st.markdown(f"**{c['ficha']} · {c['titulo']}** (similitud {num(c['puntuacion'])})  \n"
                    f"\"{c['texto']}\" {citas(c['fuentes'])}")
    for aviso in respuesta["avisos"]:
        st.caption(f"⚠️ {aviso}")


def panel_preguntar() -> None:
    ss = st.session_state
    st.markdown("<div class='etiqueta'>Pregunta al asistente</div>", unsafe_allow_html=True)
    for pregunta, respuesta in ss.preguntas[-3:]:
        with st.chat_message("user"):
            st.write(pregunta)
        with st.chat_message("assistant"):
            respuesta_a_pregunta(respuesta)
    nueva = st.chat_input("Por ejemplo: ¿por qué el compresor no para de cargar?")
    if nueva:
        ss.preguntas.append((nueva, preguntar(nueva)))
        st.rerun(scope="fragment")


# ---------------------------------------------------------------------------
# La página
# ---------------------------------------------------------------------------
def panel(resumen: dict) -> None:
    """Todo lo que depende del reloj. Es un fragmento: mientras se reproduce, se
    vuelve a dibujar solo esto, una vez por segundo."""
    ss = st.session_state
    if ss.pop("reiniciar", False):
        st.rerun()  # la página entera, para cambiar el intervalo de refresco
    if ss.reproduciendo:
        if ss.momento >= ss.fin:
            ss.reproduciendo = False
            st.rerun()
        ss.momento = _limitar(ss.momento + pd.Timedelta(minutes=VELOCIDADES[ss.velocidad]))

    momento = ss.momento
    iso = momento.isoformat()
    referencias = resumen["referencias"]
    estado = api("/predict", momento=iso)
    alarmas = api("/alarmas", momento=iso)
    desde = max(momento - pd.Timedelta(hours=VENTANAS[ss.ventana]), ss.inicio)
    serie = pd.DataFrame(api("/serie", desde=desde.isoformat(), hasta=iso))
    if not serie.empty:
        serie["timestamp"] = pd.to_datetime(serie["timestamp"])
        # Los minutos sin datos, como huecos: las líneas no los cruzan.
        serie = (serie.set_index("timestamp").reindex(pd.date_range(desde.floor("min"), momento, freq="min"))
                 .rename_axis("timestamp").reset_index())
    en_ventana = [a for a in alarmas if a["activa"] or pd.Timestamp(a["ultimo_minuto_sobre_umbral"]) >= desde]

    # --- Cabecera: título, estado y alarmas («clasificación»)
    cabecera, clasificacion = st.columns([1.3, 3], gap="medium")
    with cabecera:
        st.markdown("<p class='titulo'>APU · Tren de Metro do Porto</p>"
                    "<p class='subtitulo'>Unidad de producción de aire · MetroPT-3 · reproducción de "
                    f"junio y julio de 2020 · <b>{momento:%d/%m/%Y %H:%M}</b></p>"
                    + franja_de_estado(estado), unsafe_allow_html=True)
        leyenda = "".join(f"<span><span class='punto' style='background:{COLOR[n]}'></span>{t}</span>"
                          for n, t in (("normal", "normal"), ("aviso", "aviso"), ("alarma", "alarma"),
                                       ("parado", "parado")))
        st.markdown(f"<div class='leyenda'>{leyenda}</div>", unsafe_allow_html=True)
    with clasificacion:
        st.markdown("<div class='etiqueta'>Alarmas hasta este momento</div>" + tabla_de_alarmas(alarmas),
                    unsafe_allow_html=True)

    # --- Controles del reloj, en una barra, como en un reproductor
    with st.container(border=True):
        boton, velocidad, dia, hora, botones, ventana, reloj = st.columns(
            [1.35, 2.1, 1.25, .9, 2.3, 1.45, 1.9], vertical_alignment="bottom")
        boton.button("❚❚  Pausa" if ss.reproduciendo else "▶  Reproducir", on_click=_alternar,
                     type="primary", width="stretch")
        velocidad.segmented_control("Velocidad", list(VELOCIDADES), key="velocidad", required=True)
        # Los selectores de día y hora siguen al reloj; se fijan antes de dibujarlos.
        ss.fecha, ss.hora = momento.date(), momento.time()
        dia.date_input("Día", key="fecha", min_value=ss.inicio.date(), max_value=ss.fin.date(),
                       format="DD/MM/YYYY", on_change=_desde_selectores)
        hora.time_input("Hora", key="hora", step=60, on_change=_desde_selectores)
        for columna, (etiqueta, minutos) in zip(botones.columns(4, gap="small"),
                                                [("−1 h", -60), ("−10'", -10), ("+10'", 10), ("+1 h", 60)]):
            columna.button(etiqueta, on_click=_mover, args=(minutos,), width="stretch")
        ventana.segmented_control("Gráficas", list(VENTANAS), key="ventana", required=True)
        reloj.markdown(f"<div class='reloj'>{momento:%d/%m/%Y · %H:%M}</div>", unsafe_allow_html=True)
        st.pills("Momentos con historia", list(MOMENTOS), key="elegido", on_change=_ir_a_momento)
        if ss.get("explicacion"):
            st.caption(ss.explicacion)

    # --- Esquema del equipo y probabilidad, a la izquierda; telemetría, a la derecha
    izquierda, derecha = st.columns([3, 2], gap="medium")
    with izquierda:
        with st.container(border=True):
            st.markdown(f"<div class='etiqueta'>Estado del equipo · minuto "
                        f"{pd.Timestamp(estado['minuto']):%H:%M} · el aire circula de izquierda a derecha</div>",
                        unsafe_allow_html=True)
            st.markdown(como_imagen(esquema(estado["equipo"])), unsafe_allow_html=True)
            st.caption("**Rojo:** alarma en la pieza que señala el asistente, con gravedad \"Alta\" en su ficha. "
                       "**Naranja:** aviso; una señal fuera de lo normal, o una avería de gravedad baja o sin "
                       "determinar. **Gris:** motor parado. El trazo azul que se mueve es el aire, con el "
                       "compresor en carga.")
            if estado.get("registro_congelado"):
                desde = pd.Timestamp(estado["registro_congelado"]["desde"])
                st.warning(f"Registro congelado desde el {desde:%d/%m a las %H:%M}: llega una y otra vez la "
                           "misma lectura, que no dice nada del compresor (ficha F6). El sistema no la usa, y "
                           f"se enseña el último minuto con datos reales ({pd.Timestamp(estado['minuto']):%d/%m %H:%M}).")
            elif momento - pd.Timestamp(estado["minuto"]) > pd.Timedelta(minutes=2):
                st.info(f"Sin datos desde las {pd.Timestamp(estado['minuto']):%H:%M}: hay un hueco en el "
                        "registro, y se enseña el último minuto con datos.")
        with st.container(border=True):
            st.markdown(f"<div class='etiqueta'>Probabilidad de avería frente al umbral · últimas {ss.ventana}"
                        "</div>", unsafe_allow_html=True)
            if serie.empty:
                st.caption("No hay datos en este tramo.")
            else:
                mostrar(grafica_probabilidad(serie, en_ventana, momento, estado["umbral"]))
    with derecha:
        with st.container(border=True):
            st.markdown("<div class='etiqueta'>Telemetría del minuto</div>" + tarjetas(estado, referencias),
                        unsafe_allow_html=True)
            if not serie.empty:
                st.markdown(f"<div class='etiqueta' style='margin-top:.8rem'>Presiones · últimas {ss.ventana}</div>",
                            unsafe_allow_html=True)
                mostrar(grafica_presiones(serie, en_ventana, momento, referencias))
                st.markdown("<div class='etiqueta'>Válvula en carga y presostato de baja</div>",
                            unsafe_allow_html=True)
                mostrar(grafica_carga_y_lps(serie, en_ventana, momento))

    # --- El asistente
    hacer, porque, preguntar_col = st.columns([1.25, 1, 1], gap="medium")
    with hacer:
        with st.container(border=True):
            panel_que_hacer(estado, iso)
    with porque:
        with st.container(border=True):
            panel_por_que(estado, iso)
    with preguntar_col:
        with st.container(border=True):
            panel_preguntar()

    modelo = resumen["modelo"]
    st.caption(f"Datos: MetroPT-3 (UCI), telemetría real de 2020 reproducida con un reloj simulado · Modelo: "
               f"{modelo['algoritmo']} v{modelo['version']}, umbral {num(modelo['umbral'])} · Asistente: "
               f"{resumen['fichas']} fichas con fuente · API: {API_URL}")


st.set_page_config(page_title="APU · MetroPT-3", page_icon="🚆", layout="wide",
                   initial_sidebar_state="collapsed")
st.html(CSS)

try:
    resumen = api("/")
except requests.ConnectionError:
    st.error(f"No hay conexión con la API en {API_URL}. Arráncala antes, en PowerShell y desde la raíz del "
             "proyecto (tarda unos 25 segundos), y recarga esta página:")
    st.code(".venv/Scripts/python -m uvicorn api.main:app", language="bash")
    st.stop()

ss = st.session_state
if "momento" not in ss:
    ss.inicio = pd.Timestamp(resumen["periodo"]["inicio"])
    ss.fin = pd.Timestamp(resumen["periodo"]["fin"])
    ss.momento = pd.Timestamp(INICIO_RELOJ)
    # Se puede abrir directamente en un minuto, con un enlace como
    # http://localhost:8501/?momento=2020-07-15T17:21 (útil en la defensa).
    if "momento" in st.query_params:
        try:
            ss.momento = _limitar(pd.Timestamp(st.query_params["momento"]).floor("min"))
        except ValueError:
            pass
    ss.reproduciendo = False
    ss.velocidad = "1 min/s"
    ss.ventana = "6 h"
    ss.preguntas = []

# Mientras se reproduce, el panel se vuelve a dibujar solo, cada segundo.
st.fragment(panel, run_every=1.0 if ss.reproduciendo else None)(resumen)
