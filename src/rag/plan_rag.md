# Plan del asistente RAG (fases 6 y 7)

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

- **Preguntas del operario** (`docs/rag/evaluacion/preguntas_autor.md`): cada una con la ficha que debería salir, e incluyen preguntas fuera de alcance. Iba a escribirlas el autor. El 24/09 decidió que las redactara Claude con lenguaje coloquial de operario, y se fijaron antes de ejecutar los buscadores con ellas.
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

Al escribir el notebook se concretó la evaluación con alarmas, antes de ejecutar los buscadores:
- se miran los primeros 15 minutos de cada alarma (los de `explain_alarm()`), descritos con frases fijas (`src/rag/alarm.py`);
- dos patrones más: carga sin firma → F7, y válvula en carga con el motor en vacío → F5;
- se busca solo entre F1 y F7, porque el glosario no dice qué le pasa a la unidad.

## Resultados (`notebooks/06_rag.ipynb`, 24/09)

**Con alarmas:**
- 37 alarmas de junio-julio, que dan solo 11 descripciones distintas (los 21 arranques, la misma).
- **Ningún buscador es fiable con alarmas.**
  - TF-IDF es el mejor por patrón, con un 67 %, pero falla los 21 arranques.
  - El zero-shot acierta solo lo que repite el título de la ficha (arranques, motor sin carga).
  - Las medias de vectores quedan en el 40-45 %.
- Describir solo lo anómalo arregla los arranques en TF-IDF, pero rompe la firma A. Fue una prueba a posteriori y no se adopta.
- A los 15 minutos, las alarmas de firma B todavía no muestran la firma. Con la alarma entera, sí.

**Con 30 preguntas de operario (25 con respuesta y 5 fuera de alcance):**
- **Ninguno domina.** Acierto@1 entre el 52 % y el 64 %: la diferencia son 3 preguntas.
- **TF-IDF pone una ficha correcta entre las tres primeras en el 92 % de las preguntas**, el que más.
- Cada buscador acierta tipos distintos:
  - TF-IDF, las preguntas sobre señales y las de falsas alarmas;
  - el zero-shot, las de diagnóstico;
  - los vectores preentrenados, las de acción.
- **«No lo sé»:** solo en TF-IDF se separan algo las puntuaciones de las preguntas con y sin respuesta (0,43 frente a 0,32). Con 5 preguntas fuera de alcance, el umbral es orientativo.

## Bloque 5: la respuesta

- **Ante una alarma, la ficha la elige el patrón de señales** (`patron()`), que es transparente. La búsqueda por texto no aporta nada ahí. La respuesta se actualiza mientras dure la alarma. *Aprobado por el autor el 24/09.*
- **Ante una pregunta escrita, TF-IDF.** Se enseñan las tres primeras fichas como «compatibles» y se usa un umbral de «no lo sé» de 0,36 como punto de partida. *Aprobado por el autor el 25/09.*
- **Hecho el 25/09** en `src/rag/answer.py`, con `notebooks/07_asistente.ipynb`:
  - las 6 alarmas de firma A se reconocen desde el minuto 15;
  - las 2 de firma B, a los 30 y a los 165 minutos, gracias a la actualización;
  - con las preguntas, cuando responde, enseña una ficha correcta 17 de 18 veces; se calla en 7 de las 25 que tenían respuesta.

## Bloques

| Bloque | Qué | Estado |
|---|---|---|
| 1 | Base de conocimiento simplificada, con recomendaciones de los manuales | Hecho el 24/09. **Falta la revisión del autor** |
| 2 | Preprocesado y los cuatro buscadores | Hecho el 24/09 |
| 3 | Preguntas de evaluación | Hecho el 24/09: 30 preguntas de operario, redactadas por Claude a petición del autor |
| 4 | Comparativa y evaluación en `notebooks/06_rag.ipynb` | Hecho el 24/09, con alarmas y con preguntas |
| 5 | Respuesta con plantilla, a una alarma (patrón de señales y `explain_alarm()`) y a una pregunta (TF-IDF) | Hecho el 25/09: `src/rag/answer.py` y `notebooks/07_asistente.ipynb` |
| 6 | Carga a SQL (`Base_Conocimiento_RAG`, `Fragmentos_RAG`) | Hecho el 27/09: `python -m src.rag.to_sql` (8 fichas, 96 fragmentos) |

## Decisiones del autor (24/09/2026)

- Simplificar el plan a nivel de TFM, con un solo tipo de usuario.
- Comparar buscadores del temario, incluido un Transformer zero-shot.
- Respuesta con plantilla fija, sin modelo generativo.
- Recomendaciones sacadas de manuales públicos, citadas y revisadas por el autor.
- Las preguntas de evaluación las redacta Claude con lenguaje coloquial de operario.
- Ante una alarma, la ficha la elige el patrón de señales, y la respuesta se actualiza mientras dure la alarma.
- Ante una pregunta escrita, TF-IDF (25/09).
