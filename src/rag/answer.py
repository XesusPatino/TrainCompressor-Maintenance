"""Respuesta del asistente con plantilla fija (fase 7).

Hay dos caminos, decididos con la evaluación de `notebooks/06_rag.ipynb`:

- **Ante una alarma**, las fichas las elige el patrón de señales
  (`alarm.patron()`), no un buscador: con alarmas, buscar por texto no
  acertaba mejor que las propias señales. La respuesta se puede volver a pedir
  mientras la alarma sigue activa, porque la firma B tarda en verse.
- **Ante una pregunta escrita**, las busca TF-IDF. Enseña las tres fichas más
  parecidas, cada una con su frase más parecida a la pregunta y las palabras
  que comparten. Si la mejor no llega al umbral, responde «no lo sé».

Cada frase de la respuesta es una frase de una ficha, con su fuente: el
asistente no redacta nada, solo elige qué frases enseñar. La respuesta es un
diccionario, que es lo que devolverá la API, y `como_texto()` lo convierte en
lo que lee el operario.
"""

from __future__ import annotations

import numpy as np

from src.config import ALARM_MIN_DURATION_MINUTES
from src.rag.alarm import FICHAS_POR_PATRON, describir, estado_senales, patron
from src.rag.knowledge import fuentes_del_catalogo
from src.rag.preprocess import limpiar

# Umbral de «no lo sé» de TF-IDF, elegido con las preguntas impares de
# `docs/rag/evaluacion/preguntas_autor.md` (`notebooks/06_rag.ipynb`, 6.1).
# Es orientativo, porque solo había 5 preguntas fuera de alcance, y hay que
# volver a elegirlo si cambian las fichas.
UMBRAL_NO_LO_SE = 0.36

# Fichas que se enseñan ante una pregunta: en la evaluación, la correcta
# estaba entre las tres primeras en el 92 % de las preguntas, y en el primer
# puesto solo en el 60 %.
FICHAS_POR_PREGUNTA = 3

# Los manuales de aire comprimido (DOE y Compressed Air Challenge) describen
# instalaciones industriales fijas, no trenes (`docs/rag/fuentes.md`).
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


def _avisos(fichas: dict, ids: list, fuentes: list) -> list:
    avisos = []
    if any(f.startswith(("DOE-", "CAC-")) for f in fuentes):
        avisos.append(AVISO_MANUALES)
    sin_revisar = [f for f in ids if fichas[f].get("revisada") != "sí"]
    if sin_revisar:
        avisos.append("Fichas pendientes de revisión técnica: " + ", ".join(sin_revisar) + ".")
    return avisos


def responder_alarma(tabla, alarma, fichas: dict, motivos=None,
                     minutos: int = ALARM_MIN_DURATION_MINUTES) -> dict:
    """Respuesta a una alarma, con lo que se ve en sus primeros minutos.

    Args:
        tabla: tabla de variables a un minuto (`supervised.build_dataset()`).
        alarma: tupla (inicio, fin).
        fichas: {id: ficha}, de `knowledge.cargar_fichas()`.
        motivos: explicación SHAP de la alarma (`xai.explain.explain_alarm()`),
            opcional.
        minutos: minutos de alarma que se miran. Con los 15 por defecto, es la
            respuesta al confirmarse la alarma; con más, la respuesta
            actualizada mientras sigue activa.

    Returns:
        Diccionario con lo que se ve, los motivos, el patrón, las fichas
        compatibles, qué comprobar, la gravedad, las fuentes y los avisos.
    """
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
        "avisos": _avisos(fichas, ids, citadas),
    }


def responder_pregunta(pregunta: str, buscador, fichas: dict,
                       umbral: float = UMBRAL_NO_LO_SE,
                       k: int = FICHAS_POR_PREGUNTA) -> dict:
    """Respuesta a una pregunta escrita, con el buscador TF-IDF ya ajustado.

    Args:
        pregunta: el texto del operario.
        buscador: `retrieval.BuscadorTFIDF`, ajustado con los fragmentos.
        fichas: {id: ficha}, de `knowledge.cargar_fichas()`.
        umbral: por debajo, el asistente responde «no lo sé».
        k: fichas que se enseñan como mucho.

    Returns:
        Diccionario con la mejor puntuación, si responde «no lo sé» y, si no,
        las fichas compatibles: cada una con su frase más parecida a la
        pregunta, sus fuentes y las palabras que comparte con la pregunta.
    """
    similitudes = buscador.similitudes(pregunta)
    ranking = buscador.puntuar_fichas(pregunta)
    palabras = set(limpiar(pregunta).split())
    respuesta = {
        "tipo": "pregunta",
        "pregunta": pregunta,
        "puntuacion": float(ranking.iloc[0]),
        "umbral": umbral,
        "no_lo_se": bool(ranking.iloc[0] < umbral),
        "compatibles": [],
    }
    if not respuesta["no_lo_se"]:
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
    respuesta["avisos"] = _avisos(fichas, [c["ficha"] for c in respuesta["compatibles"]], citadas)
    return respuesta


# ---------------------------------------------------------------------------
# Lo que ve el operario
# ---------------------------------------------------------------------------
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
            lineas += ["", f"Compatible con (patrón de señales «{respuesta['patron']}»; "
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
        if respuesta["no_lo_se"]:
            lineas += ["", "No lo sé: nada de la base de conocimiento se parece lo bastante "
                           f"a la pregunta (similitud {_num(respuesta['puntuacion'])}, "
                           f"umbral {_num(respuesta['umbral'])})."]
        else:
            lineas += ["", "Fichas compatibles, de más a menos parecida"]
            for c in respuesta["compatibles"]:
                lineas += [f"  · {c['ficha']} · {c['titulo']} (similitud {_num(c['puntuacion'])})",
                           f"    «{c['texto']}» {_citas(c['fuentes'])}",
                           f"    En común con la pregunta: {', '.join(c['palabras'])}"]
    if respuesta["fuentes"]:
        lineas += ["", "Fuentes"] + [f"  [{f}] {catalogo.get(f, f)}" for f in respuesta["fuentes"]]
    if respuesta["avisos"]:
        lineas += ["", "Avisos"] + [f"  · {a}" for a in respuesta["avisos"]]
    return "\n".join(lineas)
