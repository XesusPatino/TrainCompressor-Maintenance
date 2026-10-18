"""El esquema de la unidad de producción de aire, en SVG (dashboard, fase 10).

Separado de `app.py` para poder dibujarlo y revisarlo sin Streamlit: solo
necesita las piezas que devuelve la API (`/predict` → `equipo`), en el
orden en que circula el aire:

    motor → compresor → separador ciclónico → torres secadoras → panel neumático
          → depósitos → tubería de consumidores (frenos, suspensión, puertas)

Cada pieza toma el color de su nivel, que decide `src/sistema.py`: el
dibujo no interpreta nada.

**De dónde sale.** Las piezas, su orden y qué sensor va en cada una siguen
el esquema de la unidad de Davari et al. (DSAA 2021, fig. 4) y la ficha del
dataset; los consumidores, Veloso et al. (Scientific Data, 2022) y el mismo
paper de DSAA. **Las formas son de elaboración propia:** símbolos sencillos,
no la forma real de las piezas. El compresor se dibuja con dos rotores, como
uno de tornillo, pero ninguna fuente dice de qué tipo es.
"""

import base64
import math

# Color de cada nivel de pieza (`sistema.equipo()`) y de cada gravedad de ficha.
COLOR = {"normal": "#22c55e", "parado": "#64748b", "aviso": "#f59e0b", "alarma": "#ef4444"}
COLOR_GRAVEDAD = {"Alta": COLOR["alarma"], "Media": COLOR["aviso"], "Baja": COLOR["aviso"],
                  "Sin determinar": COLOR["aviso"]}
TENUE = "#94a3b8"

# Pie del dibujo: de dónde sale.
FUENTE = ("Esquema simplificado, de elaboración propia a partir de Davari et al. (2021, fig. 4) "
          "y Veloso et al. (2022).")


def num(valor, decimales: int = 2) -> str:
    """Número con coma decimal. Sumar 0,0 convierte «-0,00» en «0,00»."""
    if valor is None:
        return "—"
    return f"{round(valor, decimales) + 0.0:.{decimales}f}".replace(".", ",")


def _texto(x, y, texto, tam=11, color="#e5e7eb", peso=400, ancla="middle", espaciado=0):
    return (f"<text x='{x}' y='{y}' fill='{color}' font-size='{tam}' font-weight='{peso}' "
            f"text-anchor='{ancla}' letter-spacing='{espaciado}' font-family='sans-serif'>{texto}</text>")


def rotulo_ficha(ficha: dict) -> str:
    """«F2 · gravedad alta» para la ficha principal de la alarma; «F1 · también
    compatible» para las demás, que se pintan en naranja."""
    if ficha.get("principal", True):
        return f"{ficha['ficha']} · gravedad {ficha['gravedad'].lower()}"
    return f"{ficha['ficha']} · también compatible"


def esquema(piezas: list) -> str:
    """El equipo en SVG, en el orden en que circula el aire, con cada pieza del
    color de su nivel. `piezas` son las 7 de `sistema.equipo()`, que se
    buscan por su nombre."""
    por_nombre = {p["pieza"]: p for p in piezas}
    motor, compresor, separador, torres, panel, depositos, tuberia = (
        por_nombre[n] for n in ("Motor", "Compresor", "Separador ciclónico", "Torres secadoras",
                                "Panel neumático", "Depósitos", "Tubería de consumidores"))

    def colores(p):
        c = COLOR[p["nivel"]]
        brillo = f" style='filter: drop-shadow(0 0 7px {c})'" if p["nivel"] == "alarma" else ""
        latido = " class='latido'" if p["nivel"] == "alarma" else ""
        return c, f"{c}22", brillo, latido

    def rotulos(p, x, lineas, valor, lectura=None):
        c = COLOR[p["nivel"]]
        partes = [_texto(x, 96 + 14 * i, linea, 11, "#94a3b8", 600, espaciado=1.2)
                  for i, linea in enumerate(lineas)]
        partes.append(_texto(x, 322, valor, 17, "#f8fafc", 700))
        if lectura:
            partes.append(_texto(x, 340, lectura, 11, TENUE))
        if p["ficha"]:
            f = p["ficha"]
            partes.append(_texto(x, 362, rotulo_ficha(f), 11, c, 700))
        return "".join(partes)

    en_carga = motor["lectura"] == "carga"

    def tubo(x1, x2, y=210):
        base = f"<line x1='{x1}' y1='{y}' x2='{x2}' y2='{y}' stroke='#475569' stroke-width='6'/>"
        if en_carga:
            base += (f"<line class='flujo' x1='{x1}' y1='{y}' x2='{x2}' y2='{y}' stroke='#93c5fd' "
                     "stroke-width='2.5' opacity='.85'/>")
        return base

    partes = []
    # Tuberías entre piezas: el aire se mueve (trazo animado) si el compresor está en carga.
    for x1, x2 in ((305, 350), (390, 462), (562, 628), (724, 776)):
        partes.append(tubo(x1, x2))

    # Motor eléctrico
    c, r, brillo, latido = colores(motor)
    aletas = "".join(f"<line x1='{x}' y1='180' x2='{x}' y2='240' stroke='{c}' stroke-width='2' opacity='.55'/>"
                     for x in (48, 64, 80, 96, 112))
    partes.append(f"<g{brillo}><g{latido}><rect x='30' y='170' width='110' height='80' rx='12' fill='{r}' "
                  f"stroke='{c}' stroke-width='2.5'/>{aletas}</g>"
                  "<rect x='140' y='203' width='25' height='14' fill='#475569'/></g>")
    partes.append(rotulos(motor, 85, ["MOTOR"], f"{num(motor['valor'], 1)} A", motor["lectura"]))

    # Compresor de tornillo, con su cárter de aceite
    c, r, brillo, latido = colores(compresor)
    partes.append(f"<g{brillo}><g{latido}><rect x='165' y='158' width='140' height='100' rx='14' fill='{r}' "
                  f"stroke='{c}' stroke-width='2.5'/>"
                  f"<circle cx='212' cy='208' r='24' fill='none' stroke='{c}' stroke-width='2'/>"
                  f"<circle cx='258' cy='208' r='24' fill='none' stroke='{c}' stroke-width='2'/>"
                  f"<circle cx='212' cy='208' r='5' fill='{c}'/><circle cx='258' cy='208' r='5' fill='{c}'/>"
                  f"<rect x='180' y='264' width='110' height='24' rx='6' fill='{r}' stroke='{c}' "
                  "stroke-width='1.5'/></g></g>")
    partes.append(_texto(235, 280, f"aceite {num(compresor.get('aceite'), 0)} °C", 10, "#e5e7eb"))
    partes.append(rotulos(compresor, 235, ["COMPRESOR"], f"{num(compresor['valor'], 0)} % en carga",
                          compresor["lectura"]))

    # Separador ciclónico
    c, r, brillo, latido = colores(separador)
    partes.append(f"<g{brillo}><g{latido}><rect x='350' y='148' width='40' height='88' rx='8' fill='{r}' "
                  f"stroke='{c}' stroke-width='2.5'/>"
                  f"<polygon points='350,236 390,236 370,270' fill='{r}' stroke='{c}' stroke-width='2.5'/>"
                  f"<path d='M357 170 q13 9 26 0 M357 192 q13 9 26 0 M357 214 q13 9 26 0' fill='none' "
                  f"stroke='{c}' stroke-width='1.5' opacity='.7'/></g></g>")
    partes.append(rotulos(separador, 370, ["SEPARADOR", "CICLÓNICO"], f"{num(separador['valor'])} bar", "H1"))

    # Torres secadoras, con sus purgas
    c, r, brillo, latido = colores(torres)
    torres_svg = "".join(
        f"<rect x='{x}' y='135' width='42' height='130' rx='21' fill='{r}' stroke='{c}' stroke-width='2.5'/>"
        f"<polygon points='{x + 11},272 {x + 31},286 {x + 31},272 {x + 11},286' fill='{c}'/>"
        f"<circle cx='{x + 21}' cy='298' r='3' fill='{c}' opacity='.8'/>"
        for x in (462, 520))
    partes.append(f"<g{brillo}><g{latido}>{torres_svg}</g></g>")
    partes.append(rotulos(torres, 512, ["TORRES", "SECADORAS"], f"{num(torres['valor'])} bar",
                          f"DV_pressure · {torres['lectura']}"))

    # Panel neumático: manómetro de TP3 y luz del presostato de baja
    c, r, brillo, latido = colores(panel)
    angulo = math.radians(-120 + 240 * min(max((panel["valor"] or 0) / 11, 0), 1))
    aguja_x, aguja_y = 658 + 17 * math.sin(angulo), 198 - 17 * math.cos(angulo)
    lps = panel.get("lps")
    partes.append(f"<g{brillo}><g{latido}><rect x='628' y='150' width='96' height='120' rx='10' fill='{r}' "
                  f"stroke='{c}' stroke-width='2.5'/>"
                  f"<circle cx='658' cy='198' r='22' fill='#0b0e14' stroke='{c}' stroke-width='2'/>"
                  f"<line x1='658' y1='198' x2='{aguja_x:.1f}' y2='{aguja_y:.1f}' stroke='#f8fafc' "
                  "stroke-width='2.5' stroke-linecap='round'/>"
                  f"<circle cx='702' cy='198' r='9' fill='{COLOR['alarma'] if lps else '#1f2937'}' "
                  f"stroke='{c}' stroke-width='1.5'/></g></g>")
    partes.append(_texto(658, 240, "TP3", 9, TENUE))
    partes.append(_texto(702, 224, "LPS", 9, TENUE))
    partes.append(rotulos(panel, 676, ["PANEL", "NEUMÁTICO"], f"{num(panel['valor'])} bar", panel["lectura"]))

    # Depósitos, ya fuera de la unidad
    c, r, brillo, latido = colores(depositos)
    partes.append(f"<g{brillo}><g{latido}>"
                  f"<rect x='776' y='166' width='104' height='38' rx='19' fill='{r}' stroke='{c}' stroke-width='2.5'/>"
                  f"<rect x='776' y='216' width='104' height='38' rx='19' fill='{r}' stroke='{c}' stroke-width='2.5'/>"
                  "</g></g>")
    partes.append(rotulos(depositos, 828, ["DEPÓSITOS"], f"{num(depositos['valor'])} bar",
                          f"Reservoirs · {depositos['lectura']}"))

    # Tubería de consumidores: frenos, suspensión y puertas
    c, r, brillo, latido = colores(tuberia)
    partes.append(f"<g{brillo}><g{latido}>"
                  f"<path d='M880 210 H915 M915 110 V330 M915 110 H935 M915 220 H935 M915 330 H935' "
                  f"fill='none' stroke='{c}' stroke-width='5' stroke-linecap='round'/>"
                  f"<circle cx='955' cy='110' r='18' fill='{r}' stroke='{c}' stroke-width='2.5'/>"
                  f"<circle cx='955' cy='110' r='6' fill='{c}'/>"
                  f"<path d='M938 220 l6 -10 l6 20 l6 -20 l6 20 l6 -20 l6 10' fill='none' stroke='{c}' "
                  "stroke-width='2.5'/>"
                  f"<rect x='940' y='306' width='32' height='48' rx='4' fill='{r}' stroke='{c}' stroke-width='2.5'/>"
                  "</g></g>")
    for y, nombre in ((142, "frenos"), (248, "suspensión"), (370, "puertas")):
        partes.append(_texto(955, y, nombre, 10, TENUE))
    partes.append(_texto(955, 50, "TUBERÍA A", 11, "#94a3b8", 600, espaciado=1.2))
    partes.append(_texto(955, 64, "CONSUMIDORES", 11, "#94a3b8", 600, espaciado=1.2))
    if tuberia["ficha"]:
        f = tuberia["ficha"]
        partes.append(_texto(955, 395, rotulo_ficha(f), 11,
                             COLOR[tuberia["nivel"]], 700))

    partes.append(_texto(30, 398, FUENTE, 10, TENUE, ancla="start"))

    animaciones = ("<style>.flujo {stroke-dasharray: 9 7; animation: flujo .9s linear infinite;} "
                   "@keyframes flujo {to {stroke-dashoffset: -16;}} "
                   ".latido {animation: latido 1.1s ease-in-out infinite;} "
                   "@keyframes latido {50% {opacity: .45;}}</style>")
    return ("<svg viewBox='0 0 1025 405' xmlns='http://www.w3.org/2000/svg'>" + animaciones
            + "".join(partes) + "</svg>")


def como_imagen(svg: str) -> str:
    """El SVG como imagen incrustada. `st.html` lo filtra por seguridad, y como
    imagen el navegador lo pinta tal cual, con sus animaciones."""
    datos = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"<img src='data:image/svg+xml;base64,{datos}' style='width:100%; display:block'>"
