"""Buscadores del asistente: dada una pregunta, qué fichas encajan mejor.

Paso 9 (`src/rag/plan_rag.md`). Cuatro formas de convertir un texto en un
vector, todas del temario de NLP del máster, con la misma forma de uso para
poder compararlas en `notebooks/07_rag.ipynb`:

| Buscador                | Cómo representa el texto                              | Tema   |
|-------------------------|-------------------------------------------------------|--------|
| `BuscadorTFIDF`         | TF-IDF de los lemas                                   | UD1.3  |
| `BuscadorWord2Vec`      | media de un Word2Vec entrenado con las fichas         | UD2.1  |
| `BuscadorPreentrenado`  | media de los vectores de palabra de spaCy en español  | UD2.1  |
| `BuscadorZeroShot`      | un Transformer decide de qué ficha habla la pregunta  | UD2.3  |

Los tres primeros comparan la pregunta con cada fragmento por la similitud
del coseno (UD1.4), y cada ficha recibe la puntuación de su fragmento más
parecido. El zero-shot puntúa directamente las fichas.

Uso común:

    buscador = BuscadorTFIDF().ajustar(fragmentos)
    buscador.puntuar_fichas("¿por qué el compresor no para?")  # Serie ficha → puntuación
"""

from __future__ import annotations

import hashlib
import re

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.config import DOCS_DIR, RANDOM_SEED
from src.rag.preprocess import limpiar, limpiar_lista, vector_spacy

MODELO_ZERO_SHOT = "Recognai/bert-base-spanish-wwm-cased-xnli"

# Preguntas de evaluación que escribe el autor antes de ver el sistema.
PREGUNTAS_AUTOR = DOCS_DIR / "rag" / "evaluacion" / "preguntas_autor.md"


def _por_ficha(similitudes, fichas) -> pd.Series:
    """Puntuación de cada ficha: la de su fragmento más parecido, de mayor a menor."""
    serie = pd.Series(np.asarray(similitudes), index=pd.Index(fichas, name="ficha"))
    return serie.groupby(level=0).max().sort_values(ascending=False)


class BuscadorTFIDF:
    """TF-IDF sobre los lemas (UD1.3) y similitud del coseno (UD1.4)."""

    nombre = "TF-IDF"

    def ajustar(self, fragmentos: pd.DataFrame):
        self.fragmentos = fragmentos.reset_index(drop=True)
        self.fichas = fragmentos["ficha"].to_numpy()
        self.limpios = limpiar_lista(fragmentos["texto"])
        self.vectorizador = TfidfVectorizer()
        self.matriz = self.vectorizador.fit_transform(self.limpios)
        return self

    def similitudes(self, pregunta: str) -> np.ndarray:
        """Similitud del coseno de la pregunta con cada fragmento."""
        vector = self.vectorizador.transform([limpiar(pregunta)])
        return cosine_similarity(vector, self.matriz)[0]

    def puntuar_fichas(self, pregunta: str) -> pd.Series:
        return _por_ficha(self.similitudes(pregunta), self.fichas)


def _hash_estable(texto: str) -> int:
    """Hash que no cambia entre ejecuciones.

    Word2Vec inicializa el vector de cada palabra a partir de un hash. El de
    Python cambia en cada sesión, y con él los vectores; este no, así que el
    modelo sale igual cada vez que se entrena.
    """
    return int(hashlib.md5(texto.encode("utf-8")).hexdigest()[:8], 16)


def _media(vectores, dimension: int) -> np.ndarray:
    return np.mean(vectores, axis=0) if len(vectores) else np.zeros(dimension)


class BuscadorWord2Vec:
    """Word2Vec propio (UD2.1), entrenado con los fragmentos, como en el caso práctico.

    El vector de un texto es la media de los vectores de sus palabras. Con un
    corpus tan pequeño es de esperar que quede por debajo de TF-IDF: los
    embeddings necesitan mucho texto para aprender relaciones entre palabras.
    """

    nombre = "Word2Vec propio"

    def __init__(self, dimension: int = 50, ventana: int = 5, epocas: int = 200):
        self.dimension, self.ventana, self.epocas = dimension, ventana, epocas

    def ajustar(self, fragmentos: pd.DataFrame):
        from gensim.models import Word2Vec  # import diferido: solo lo usa este buscador

        self.fichas = fragmentos["ficha"].to_numpy()
        frases = [texto.split() for texto in limpiar_lista(fragmentos["texto"])]
        self.modelo = Word2Vec(
            sentences=frases,
            vector_size=self.dimension,  # dimensión de cada vector
            window=self.ventana,         # palabras de contexto a cada lado
            min_count=1,                 # el corpus es pequeño: se usan todas
            workers=1,                   # un hilo, para que el resultado sea reproducible
            seed=RANDOM_SEED,
            hashfxn=_hash_estable,
            epochs=self.epocas,
        )
        self.matriz = np.vstack([self.vector(f) for f in frases])
        return self

    def vector(self, palabras: list) -> np.ndarray:
        """Media de los vectores de las palabras que el modelo conoce."""
        return _media([self.modelo.wv[p] for p in palabras if p in self.modelo.wv],
                      self.dimension)

    def puntuar_fichas(self, pregunta: str) -> pd.Series:
        vector = self.vector(limpiar(pregunta).split()).reshape(1, -1)
        return _por_ficha(cosine_similarity(vector, self.matriz)[0], self.fichas)


class BuscadorPreentrenado:
    """Vectores de palabra ya entrenados con mucho texto en español (UD2.1).

    Son los del modelo de spaCy (`es_core_news_md`, 300 dimensiones): el
    equivalente a usar el Word2Vec de Google del notebook 2.1 del máster,
    pero en español.
    """

    nombre = "Vectores preentrenados"

    def ajustar(self, fragmentos: pd.DataFrame):
        self.fichas = fragmentos["ficha"].to_numpy()
        self.matriz = np.vstack([vector_spacy(t) for t in fragmentos["texto"]])
        return self

    def puntuar_fichas(self, pregunta: str) -> pd.Series:
        vector = vector_spacy(pregunta).reshape(1, -1)
        return _por_ficha(cosine_similarity(vector, self.matriz)[0], self.fichas)


class BuscadorZeroShot:
    """Clasificación zero-shot con un Transformer en español (UD2.3).

    Es el pipeline `zero-shot-classification` del notebook 2.3 del máster:
    las «categorías» son los títulos de las fichas, y el modelo decide de
    cuál habla la pregunta sin haber visto ningún ejemplo. El modelo es un
    BERT en español ajustado para inferencia en lenguaje natural (XNLI).
    """

    nombre = "Zero-shot (Transformer)"
    plantilla = "Este texto trata sobre {}."

    def __init__(self, modelo: str = MODELO_ZERO_SHOT):
        self.modelo = modelo

    def ajustar(self, fragmentos: pd.DataFrame):
        from transformers import pipeline  # import diferido: es el más pesado

        titulos = fragmentos.drop_duplicates("ficha")
        self.ficha_de = dict(zip(titulos["titulo"], titulos["ficha"]))
        self.clasificador = pipeline("zero-shot-classification", model=self.modelo)
        return self

    def puntuar_fichas(self, pregunta: str) -> pd.Series:
        r = self.clasificador(pregunta, candidate_labels=list(self.ficha_de),
                              hypothesis_template=self.plantilla)
        fichas = pd.Index([self.ficha_de[t] for t in r["labels"]], name="ficha")
        return pd.Series(r["scores"], index=fichas)


# ---------------------------------------------------------------------------
# Evaluación
# ---------------------------------------------------------------------------
def posicion(ranking: pd.Series, esperadas) -> float:
    """Puesto (1, 2, ...) de la primera ficha correcta en el ranking; NaN si no está."""
    for puesto, ficha in enumerate(ranking.index, 1):
        if ficha in esperadas:
            return puesto
    return np.nan


def evaluar(buscador, preguntas: pd.DataFrame, candidatas=None) -> pd.DataFrame:
    """Posición de la ficha correcta y puntuación máxima para cada pregunta.

    Args:
        buscador: un buscador ya ajustado.
        preguntas: con columnas `pregunta` y `esperadas` (lista de fichas
            correctas; vacía si la pregunta está fuera de alcance).
        candidatas: fichas entre las que se elige; `None` son todas. Ante
            una alarma se busca solo entre las de diagnóstico (F1-F7): el
            glosario de señales no dice qué le pasa a la unidad.

    Returns:
        La tabla de preguntas con `primera` (ficha en primer puesto),
        `puntuacion` (su puntuación), `posicion`, `acierto@1` y `acierto@3`.
    """
    filas = []
    for p in preguntas.itertuples():
        ranking = buscador.puntuar_fichas(p.pregunta)
        if candidatas is not None:
            ranking = ranking[ranking.index.isin(candidatas)]
        puesto = posicion(ranking, p.esperadas)
        filas.append({"primera": ranking.index[0], "puntuacion": ranking.iloc[0],
                      "posicion": puesto, "acierto@1": puesto == 1,
                      "acierto@3": puesto <= 3})
    return pd.concat([preguntas.reset_index(drop=True), pd.DataFrame(filas)], axis=1)


def leer_preguntas(ruta=PREGUNTAS_AUTOR) -> pd.DataFrame:
    """Las preguntas del autor, de la tabla de `preguntas_autor.md`.

    Las filas sin pregunta se ignoran: la plantilla trae filas vacías.

    Returns:
        Una fila por pregunta, con `id`, `tipo`, `pregunta`, `esperadas`
        (lista de fichas; vacía si es «ninguna», fuera de alcance) y `nota`.

    Raises:
        ValueError: si alguna pregunta no dice qué ficha debería salir.
    """
    filas, errores = [], []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
        if len(celdas) != 5 or not re.fullmatch(r"P\d+", celdas[0]) or not celdas[2]:
            continue
        id_, tipo, pregunta, fichas, nota = celdas
        esperadas = re.findall(r"F\d", fichas.upper())
        if not esperadas and fichas.lower() != "ninguna":
            errores.append(f"{id_}: falta la ficha correcta (o «ninguna»)")
        filas.append({"id": id_, "tipo": tipo, "pregunta": pregunta,
                      "esperadas": esperadas, "nota": nota})
    if errores:
        raise ValueError("; ".join(errores))
    return pd.DataFrame(filas, columns=["id", "tipo", "pregunta", "esperadas", "nota"])


def elegir_umbral(puntuaciones, en_alcance) -> float:
    """Umbral de «no lo sé»: por debajo, el asistente no responde.

    Se prueban como umbral las propias puntuaciones y se elige el que acierta
    más decisiones «responder / no lo sé», dando el mismo peso a las
    preguntas en alcance que a las de fuera (exactitud equilibrada): las de
    fuera son pocas, y sin ese peso el mejor umbral sería no negarse nunca.
    """
    puntuaciones, en_alcance = np.asarray(puntuaciones), np.asarray(en_alcance, dtype=bool)
    if en_alcance.all() or not en_alcance.any():
        raise ValueError("Hacen falta preguntas en alcance y fuera de alcance para elegir el umbral")
    mejor, umbral = -1.0, 0.0
    for candidato in np.sort(puntuaciones):
        responde = puntuaciones >= candidato
        equilibrada = (responde[en_alcance].mean() + (~responde[~en_alcance]).mean()) / 2
        if equilibrada > mejor:
            mejor, umbral = equilibrada, float(candidato)
    return umbral
