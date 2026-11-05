"""
Respuesta del asistente con plantilla fija (fase 7).

Hay dos caminos, decididos con la evaluación de `notebooks/06_rag.ipynb`:

- Ante una alarma, las fichas las elige el patrón de señales (`alarm.patron()`), 
  no un buscador: con alarmas, buscar por texto no acertaba mejor que las propias señales.
- Ante una pregunta escrita, las busca TF-IDF. Enseña las tres fichas más parecidas, 
  cada una con su frase más parecida a la pregunta y las palabras que comparten. 
- Si la mejor no llega al umbral, las enseña con confianza baja. Si ninguna comparte
  palabras con la pregunta, responde "no lo sé".

Cada frase de la respuesta es una frase de una ficha, con su fuente. El asistente no 
redacta nada, solo elige qué frases enseñar. 
"""

from __future__ import annotations

import numpy as np

from src.config import ALARM_MIN_DURATION_MINUTES
from src.rag.alarm import FICHAS_POR_PATRON, describir, estado_senales, patron
from src.rag.knowledge import fuentes_del_catalogo
from src.rag.preprocess import limpiar

# Umbral de confianza de TF-IDF, elegido con las preguntas impares de desarrollo (P01-P30)
# de `docs/rag/evaluacion/preguntas_autor.md`:
UMBRAL_CONFIANZA = 0.44

# Fichas que se enseñan ante una pregunta: 
FICHAS_POR_PREGUNTA = 3

# Los manuales de aire comprimido (DOE y Compressed Air Challenge):
AVISO_MANUALES = ("Las recomendaciones de los manuales DOE y CAC son de instalaciones "
                  "industriales de aire comprimido, no específicas de trenes.")


def _vinetas(fichas: dict, ids: list, seccion: str) -> list:
    """Las viñetas de una sección en varias fichas, sin repetir las que coinciden."""
    vinetas = {}
    for ficha in ids:
        for texto, fuentes in fichas[ficha]["secciones"].get(seccion, []):
            if texto in vinetas:
                vinetas[texto]["fichas"].append(ficha)
            else:
                vinetas[texto] = {"texto": texto, "fuentes": fuentes, "fichas": [ficha]}
    return list(vinetas.values())


def _avisos(fuentes: list) -> list:
    avisos = []
    if any(f.startswith(("DOE-", "CAC-")) for f in fuentes):
        avisos.append(AVISO_MANUALES)
    return avisos


def responder_alarma(tabla, alarma, fichas: dict, motivos=None,
                     minutos: int = ALARM_MIN_DURATION_MINUTES) -> dict:
    """Respuesta a una alarma, con lo que se ve en sus primeros minutos."""
    estado = estado_senales(tabla, alarma, minutos)
    patron_senales = patron(estado)
    ids = FICHAS_POR_PATRON[patron_senales]
    comprobar = _vinetas(fichas, ids, "Qué comprobar")
    gravedad = _vinetas(fichas, ids, "Gravedad")
    citadas = sorted({f for v in comprobar + gravedad for f in v["fuentes"]})
    return {
        "tipo": "alarma",
        "inicio": alarma[0],
        "minutos": minutos,
        "se_ve": describir(estado),
        "motivos": ([] if motivos is None else
                    motivos[["grupo", "senal", "valor_senal", "valor_shap", "peso"]].to_dict("records")),
        "patron": patron_senales,
        "compatibles": [{"ficha": f, "titulo": fichas[f]["titulo"]} for f in ids],
        "comprobar": comprobar,
        "gravedad": gravedad,
        "fuentes": citadas,
        "avisos": _avisos(citadas),
    }


def responder_pregunta(pregunta: str, buscador, fichas: dict,
                       umbral: float = UMBRAL_CONFIANZA,
                       k: int = FICHAS_POR_PREGUNTA) -> dict:
    """Respuesta a una pregunta escrita, con el buscador TF-IDF ya ajustado."""
    similitudes = buscador.similitudes(pregunta)
    ranking = buscador.puntuar_fichas(pregunta)
    palabras = set(limpiar(pregunta).split())
    respuesta = {
        "tipo": "pregunta",
        "pregunta": pregunta,
        "puntuacion": float(ranking.iloc[0]),
        "umbral": umbral,
        "confianza": "alta" if ranking.iloc[0] >= umbral else "baja",
        "compatibles": [],
    }
    for ficha, puntuacion in ranking[ranking > 0].head(k).items():
        de_la_ficha = np.flatnonzero(buscador.fichas == ficha)
        mejor = de_la_ficha[similitudes[de_la_ficha].argmax()]
        respuesta["compatibles"].append({
            "ficha": ficha,
            "titulo": fichas[ficha]["titulo"],
            "puntuacion": float(puntuacion),
            "texto": buscador.fragmentos.at[mejor, "texto"],
            "fuentes": buscador.fragmentos.at[mejor, "fuentes"].split(", "),
            "palabras": sorted(palabras & set(buscador.limpios[mejor].split())),
        })
    citadas = sorted({f for c in respuesta["compatibles"] for f in c["fuentes"]})
    respuesta["fuentes"] = citadas
    respuesta["avisos"] = _avisos(citadas)
    return respuesta


# LO QUE VE EL OPERARIO
def _num(valor: float, formato: str = ".2f") -> str:
    """Número con coma decimal: 0,36 y no 0.36."""
    return format(valor, formato).replace(".", ",")


def _citas(fuentes: list) -> str:
    return " ".join(f"[{f}]" for f in fuentes)


def como_texto(respuesta: dict, catalogo: dict | None = None) -> str:
    """La respuesta como texto con la plantilla fija, lista para enseñar al operario."""
    catalogo = catalogo or fuentes_del_catalogo()
    lineas = []
    if respuesta["tipo"] == "alarma":
        lineas.append(f"ALARMA del {respuesta['inicio']:%d/%m/%Y a las %H:%M}, "
                      f"a los {respuesta['minutos']} minutos")
        lineas += ["", "Qué se ve en las señales", f"  {respuesta['se_ve']}"]
        if respuesta["motivos"]:
            lineas += ["", "Por qué ha saltado (motivos del modelo, SHAP)"]
            lineas += [f"  {n}. {m['grupo']}: {m['senal']} = {_num(m['valor_senal'])} "
                       f"({round(100 * m['peso'])} % del empuje hacia la alarma)"
                       for n, m in enumerate(respuesta["motivos"], 1)]
        if respuesta["compatibles"]:
            lineas += ["", f"Compatible con (patrón de señales \"{respuesta['patron']}\"; "
                           "no es un diagnóstico)"]
            lineas += [f"  · {c['ficha']} · {c['titulo']}" for c in respuesta["compatibles"]]
            for titulo, vinetas in (("Qué comprobar", respuesta["comprobar"]),
                                    ("Gravedad", respuesta["gravedad"])):
                lineas += ["", titulo] + [f"  · {v['texto']} {_citas(v['fuentes'])}"
                                          for v in vinetas]
        else:
            lineas += ["", "No lo sé: las señales no encajan con ningún patrón de la base "
                           "de conocimiento."]
    else:
        lineas.append(f"PREGUNTA: {respuesta['pregunta']}")
        if not respuesta["compatibles"]:
            lineas += ["", "No lo sé: ninguna ficha de la base de conocimiento comparte "
                           "palabras con la pregunta."]
        elif respuesta["confianza"] == "alta":
            lineas += ["", "Fichas compatibles, de más a menos parecida"]
        else:
            lineas += ["", "No encuentro una ficha que encaje claramente con la pregunta "
                           f"(similitud {_num(respuesta['puntuacion'])}, por debajo de "
                           f"{_num(respuesta['umbral'])}). Lo más parecido es esto; "
                           "compruébalo antes de usarlo:"]
        for c in respuesta["compatibles"]:
            lineas += [f"  · {c['ficha']} · {c['titulo']} (similitud {_num(c['puntuacion'])})",
                       f"    \"{c['texto']}\" {_citas(c['fuentes'])}",
                       f"    En común con la pregunta: {', '.join(c['palabras'])}"]
    if respuesta["fuentes"]:
        lineas += ["", "Fuentes"] + [f"  [{f}] {catalogo.get(f, f)}" for f in respuesta["fuentes"]]
    if respuesta["avisos"]:
        lineas += ["", "Avisos"] + [f"  · {a}" for a in respuesta["avisos"]]
    return "\n".join(lineas)
