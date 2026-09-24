# Plan del asistente RAG (paso 9)

*Simplificado el 24/09/2026 a petición del autor: nivel de TFM y solo técnicas del temario de NLP del máster (`src/rag/Master_NPL`). Sustituye al plan anterior, que queda en el historial de git. La investigación de fuentes sigue en `investigacion_rag.md`.*

## Qué hace

Ante una alarma del Random Forest, o una pregunta escrita, el asistente busca en la base de conocimiento las fichas que mejor encajan y responde con una **plantilla fija**:

1. qué se observa en las señales,
2. con qué averías es compatible,
3. qué comprobar,
4. qué gravedad tiene,
5. de qué fuente sale cada frase.

- **Un solo usuario:** el operario de mantenimiento que recibe la alarma.
- **No inventa nada:** cada frase de la respuesta es una frase de una ficha, con su fuente. Si ninguna ficha encaja lo bastante, responde «no lo sé».
- **Sin modelo generativo.** Es una decisión del autor: la plantilla es más segura y más fácil de defender.

## Base de conocimiento (`docs/rag/fichas/`, `src/rag/knowledge.py`)

- **7 fichas:**
  - tres averías: fuga por las purgas del secador, fuga en la tubería de los consumidores y fuga de aceite;
  - tres situaciones que no son avería: arranque tras una parada, «en carga» con el motor parado y caída del bloque digital;
  - una sin explicar: carga casi permanente sin firma.
- **F8, glosario de las 15 señales:** se genera desde `SIGNAL_INFO`, sin copiarlo.
- **Cada viñeta es un fragmento** (96 en total), y cada una cita su fuente del catálogo (`docs/rag/fuentes.md`).
- **«Qué comprobar» y «Gravedad»** salen de manuales públicos de aire comprimido (DOE, Compressed Air Challenge) y del paper de MetroPT (*Scientific Data* 9:764). Los manuales describen instalaciones industriales, no trenes, y la respuesta lo avisa. **El autor revisa cada ficha** (campo `revisada`).

## Modelo NLP (`src/rag/preprocess.py`, `src/rag/retrieval.py`)

| Pieza | Técnica | Tema del máster |
|---|---|---|
| Normalización | Expresiones regulares: nombres de señal y expresiones como «no para» | UD1.2 |
| Limpieza | spaCy (`es_core_news_md`): tokens sin palabras vacías, puntuación ni números, lemas, minúsculas, sin tildes | UD1.1 |
| Buscador 1 | TF-IDF y similitud del coseno | UD1.3, UD1.4 |
| Buscador 2 | Word2Vec propio, entrenado con las fichas | UD2.1 y caso práctico |
| Buscador 3 | Vectores de palabra preentrenados en español (spaCy) | UD2.1 |
| Buscador 4 | Zero-shot con un Transformer en español (`Recognai/bert-base-spanish-wwm-cased-xnli`) | UD2.3 |
| Exploración | K-Means de los fragmentos y PCA de los vectores | UD1.5, UD2.1 |

Los buscadores 1 a 3 comparan la pregunta con cada fragmento, y cada ficha se puntúa con su fragmento más parecido. El zero-shot puntúa directamente las fichas.

Se dejan fuera, a propósito:
- las redes LSTM y GRU, porque no hay miles de ejemplos etiquetados;
- LangChain y las bases de datos vectoriales;
- los grafos de conocimiento;
- los modelos generativos.

## Evaluación (fijada antes de escribir el notebook)

- **Preguntas del autor** (`docs/rag/evaluacion/preguntas_autor.md`): las escribe antes de ver el sistema, con la ficha que debería salir. Incluyen preguntas fuera de alcance.
- **Alarmas reales:** las 8 del Random Forest en junio-julio, más falsas alarmas de la regla y del Isolation Forest. La ficha esperada sale de lo que se ve en las señales:

  | Lo que se ve | Ficha esperada |
  |---|---|
  | Firma A | F1 |
  | Firma B | F2 (o F1) |
  | Motor parado con la válvula en carga | F5 |
  | Arranque | F4 |

- **Métricas:**
  - acierto en el primer puesto (acierto@1);
  - acierto entre los tres primeros (acierto@3);
  - % de preguntas fuera de alcance a las que responde «no lo sé». El umbral de «no lo sé» se fija con una parte de las preguntas y se evalúa con el resto.

## Bloques

| Bloque | Qué | Estado |
|---|---|---|
| 1 | Base de conocimiento simplificada, con recomendaciones de los manuales | Hecho el 24/09. **Falta la revisión del autor** |
| 2 | Preprocesado y los cuatro buscadores | Hecho el 24/09 |
| 3 | Preguntas de evaluación | Las escribe el autor |
| 4 | Comparativa y evaluación en `notebooks/07_rag.ipynb` | Cuando estén las preguntas |
| 5 | Respuesta con plantilla a partir de una alarma, conectada con `explain_alarm()` | Pendiente |
| 6 | Carga a SQL (`Base_Conocimiento_RAG`, `Fragmentos_RAG`) | Con la base de datos (paso 4) |

## Decisiones del autor (24/09/2026)

- Simplificar el plan a nivel de TFM, con un solo tipo de usuario.
- Comparar buscadores del temario, incluido un Transformer zero-shot.
- Respuesta con plantilla fija, sin modelo generativo.
- Recomendaciones sacadas de manuales públicos, citadas y revisadas por el autor.
