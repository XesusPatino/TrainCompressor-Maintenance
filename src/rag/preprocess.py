"""Preprocesado del texto: expresiones regulares (UD1.2) y limpieza con spaCy (UD1.1).

Todo el texto pasa por aquí antes de convertirse en un vector: las fichas al
indexarlas y la pregunta del operario al buscar. Los dos lados se limpian
igual; si no, no se parecerían aunque dijeran lo mismo.

Dos pasos:

1. **Expresiones regulares.** Unifican las formas de escribir lo mismo: los
   nombres de señal («DV pressure», «dv-pressure» → `dv_pressure`) y unas
   pocas expresiones del oficio que la limpieza estropearía. La más clara:
   «el compresor no para» significa que sigue trabajando, pero spaCy toma
   «para» por la preposición y la quita como palabra vacía.
2. **Limpieza con spaCy** (`es_core_news_md`): tokenización, sin palabras
   vacías, puntuación, números ni símbolos sueltos, lematización, minúsculas
   y sin tildes. Las tildes se quitan porque el operario puede no escribirlas.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

import numpy as np
import spacy

from src.config import SIGNAL_INFO

MODELO_SPACY = "es_core_news_md"

# Expresiones que se sustituyen antes de limpiar (UD1.2). Pocas y justificadas:
# cada una evita que la limpieza cambie el sentido o une dos formas de decir
# lo mismo que aparecen en las fichas y en las preguntas.
EXPRESIONES = {
    # Las comillas invertidas de Markdown (`LPS`) son formato, no texto.
    r"`": "",
    # Fechas y horas (23/03/2022, 15:00): son números, pero spaCy no las
    # reconoce como tales y quedarían como palabras.
    r"\b\d{1,4}(?:[/:]\d{1,4})+\b": "",
    # «No para», «no deja de trabajar»: spaCy quitaría «para» y «no».
    r"\bno (para|paraba|paró|deja de (trabajar|comprimir|funcionar))\b": "carga continua",
    r"\bsin parar\b": "carga continua",
    # El presostato de baja es la señal LPS.
    r"\bpresostato de baja( presi[oó]n)?\b": "LPS",
    # Las dos firmas de avería del proyecto: sin unirlas, la «A» se quitaría
    # como preposición y «firma A» quedaría en «firma».
    r"\bfirma ([AB])\b": r"firma_\1",
}


def _patron_senal(senal: str) -> str:
    """«DV_pressure» también se reconoce escrita «DV pressure» o «dv-pressure»."""
    return r"\b" + re.escape(senal).replace("_", "[ _-]?") + r"\b"


def normalizar(texto: str) -> str:
    """Paso 1: expresiones regulares sobre el texto original."""
    for patron, sustituto in EXPRESIONES.items():
        texto = re.sub(patron, sustituto, texto, flags=re.IGNORECASE)
    for senal in SIGNAL_INFO:
        texto = re.sub(_patron_senal(senal), senal.lower(), texto, flags=re.IGNORECASE)
    return texto


@lru_cache(maxsize=1)
def nlp():
    """El modelo de spaCy en español, cargado una sola vez."""
    return spacy.load(MODELO_SPACY)


def sin_tildes(palabra: str) -> str:
    """«presión» → «presion»."""
    return "".join(c for c in unicodedata.normalize("NFD", palabra)
                   if unicodedata.category(c) != "Mn")


def _es_util(token) -> bool:
    """Palabra con contenido: ni vacía, ni puntuación, ni número, ni un símbolo suelto (°, >, =)."""
    return not (token.is_stop or token.is_punct or token.is_space or token.like_num
                or not any(c.isalnum() for c in token.text))


def _lemas(doc) -> str:
    palabras = []
    for t in doc:
        if _es_util(t):
            # Un verbo con pronombre pegado («repararlo») da el lema «reparar él»:
            # se queda solo el verbo.
            palabras.append((sin_tildes(t.lemma_.lower()).split() or [t.lower_])[0])
    return " ".join(palabras)


def limpiar(texto: str) -> str:
    """Texto listo para vectorizar: lemas útiles separados por espacios."""
    return _lemas(nlp()(normalizar(texto)))


def limpiar_lista(textos) -> list:
    """`limpiar` para muchos textos a la vez (más rápido con `nlp.pipe`)."""
    return [_lemas(doc) for doc in nlp().pipe(normalizar(t) for t in textos)]


def vector_spacy(texto: str) -> np.ndarray:
    """Media de los vectores de palabra preentrenados de spaCy (UD2.1).

    Solo cuentan las palabras útiles que tienen vector. Se usan las palabras
    tal como están escritas, no los lemas sin tildes, porque es así como
    están en la tabla de vectores del modelo.
    """
    doc = nlp()(normalizar(texto))
    vectores = [t.vector for t in doc if _es_util(t) and t.has_vector]
    if not vectores:
        return np.zeros(nlp().vocab.vectors_length, dtype="float32")
    return np.mean(vectores, axis=0)
