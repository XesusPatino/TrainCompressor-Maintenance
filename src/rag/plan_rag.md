# Plan del asistente RAG (fases 6 y 7)

## Qué hace

Ante una alarma del modelo de referencia (XGBoost), o una pregunta escrita, el asistente busca en la base de conocimiento las fichas que mejor encajan y responde con una **plantilla fija**:

1. qué se observa en las señales,
2. con qué averías es compatible,
3. qué comprobar,
4. qué gravedad tiene,
5. de qué fuente sale cada frase.

## Base de conocimiento (`docs/rag/fichas/`, `src/rag/knowledge.py`)

- **7 fichas:**
  - tres averías: fuga por las purgas del secador, fuga en la tubería de los consumidores y fuga de aceite;
  - tres situaciones que no son avería: arranque tras una parada, «en carga» con el motor parado y registro congelado.
  - una sin explicar: carga casi permanente sin firma.
- **Cada viñeta es un fragmento** y cada una cita su fuente del catálogo (`docs/rag/fuentes.md`).

## Modelo NLP (`src/rag/preprocess.py`, `src/rag/retrieval.py`)

| Pieza | Técnica |
|---|---|
| Normalización | Expresiones regulares: nombres de señal y expresiones como "no para". | 
| Limpieza | spaCy (`es_core_news_md`): tokens sin palabras vacías, puntuación ni números, lemas, minúsculas, sin tildes. |
| Buscador 1 | TF-IDF y similitud del coseno. | 
| Buscador 2 | Word2Vec propio, entrenado con las fichas. | 
| Buscador 3 | Vectores de palabra preentrenados en español (spaCy). | 
| Buscador 4 | Zero-shot con un Transformer en español. | 
| Exploración | K-Means de los fragmentos y PCA de los vectores. | 

## Evaluación (fijada antes de escribir el notebook)

- **Preguntas del operario** (`docs/rag/evaluacion/preguntas_autor.md`): cada una con la ficha que debería salir, e incluyen preguntas fuera de alcance. 
- **Alarmas reales:** las del modelo de referencia en junio-julio (8 del Random Forest al fijar la evaluación; 9 de XGBoost desde el 13/10), más falsas alarmas de la regla y del Isolation Forest. La ficha esperada sale de lo que se ve en las señales:

  | Lo que se ve | Ficha esperada |
  |---|---|
  | Firma A | F1 |
  | Firma B | F2 (o F1) |
  | Motor parado con la válvula en carga | F5 |
  | Arranque | F4 |

- **Métricas:**
  - acierto en el primer puesto (acierto@1);
  - acierto entre los tres primeros (acierto@3);
  - % de preguntas fuera de alcance a las que responde "no lo sé" (desde el 29/10, a las que da confianza baja). El umbral se fija con una parte de las preguntas y se evalúa con el resto.

Al escribir el notebook se concretó la evaluación con alarmas, antes de ejecutar los buscadores:
- se miran los primeros 15 minutos de cada alarma (los de `explain_alarm()`), descritos con frases fijas (`src/rag/alarm.py`);
- dos patrones más: carga sin firma → F7, y válvula en carga con el motor en vacío → F5;
- se busca solo entre F1 y F7, porque el glosario no dice qué le pasa a la unidad.

## Resultados (`notebooks/06_rag.ipynb`)

**Las fichas se distinguen poco entre sí:**
- K-Means (k = 8, sobre TF-IDF) tiene una pureza del 49 %. Reconoce con claridad dos fichas, el aceite (F3, 71 % de su clúster) y el registro congelado (F6, 75 %), y a medias otras tres: el secador (F1, 60 %), las zonas de fuga de F2 (56 %) y el arranque (F4, 50 %). Los otros tres clústeres son temas que cruzan fichas: la presión y `LPS`, la gravedad y la retirada del tren, y las válvulas con el compresor parado.
- Entre el 38 % y el 45 % de los fragmentos tiene como vecino más parecido uno de su misma ficha: TF-IDF 45 %, Word2Vec propio 42 % y vectores preentrenados 38 %.

**Con alarmas:**
- 39 situaciones de junio-julio (9 alarmas de XGBoost, 4 falsas alarmas de la regla y 31 del Isolation Forest, contando una vez las que coinciden), que dan solo 12 descripciones distintas. Los 24 arranques comparten la misma descripción.
- **Ningún buscador es fiable con alarmas.** Acierto@1 por patrón:

  | Buscador | Acierto@1 |
  |---|---|
  | TF-IDF | 50 % |
  | Word2Vec propio | 45 % |
  | Vectores preentrenados | 40 % |
  | Zero-shot | 40 % |

  - Cada buscador tiene su ficha comodín: TF-IDF y el Word2Vec propio ponen F7 primera en 7 y 8 de las 11 descripciones puntuables, y los vectores preentrenados, F1 en 9.
  - Por alarma, el zero-shot llega al 71 % porque acierta los 24 arranques, cuya descripción repite el título de F4.
- Describir solo lo anómalo sube TF-IDF al 67 % por patrón y al 87 % por alarma. Fue una prueba a posteriori y no se adopta.
- De las tres alarmas de firma B de XGBoost, la del 15/07 no muestra la firma en sus primeros 15 minutos. Con la alarma entera sí la muestra, y solo los vectores preentrenados dan entonces una ficha compatible (F1).

**Con las 30 preguntas de desarrollo (25 con respuesta y 5 fuera de alcance):**

| Buscador | Acierto@1 | Acierto@3 |
|---|---|---|
| TF-IDF | 48 % (12) | 92 % (23) |
| Word2Vec propio | 60 % (15) | 92 % (23) |
| Vectores preentrenados | 68 % (17) | 88 % (22) |
| Zero-shot | 48 % (12) | 76 % (19) |

- **Ninguno domina**, y cada uno acierta tipos distintos (acierto@1):

  | Tipo | TF-IDF | Word2Vec propio | Preentrenados | Zero-shot |
  |---|---|---|---|---|
  | Diagnóstico (6) | 1 | 1 | 4 | 2 |
  | Gravedad (4) | 2 | 4 | 3 | 0 |
  | Acción (6) | 4 | 4 | 4 | 3 |
  | Señal (5) | 4 | 5 | 4 | 5 |
  | Falsa alarma (4) | 1 | 1 | 2 | 2 |

- **Tres preguntas no las acierta ningún buscador en el primer puesto:** P01 (la firma A típica), P23 (todas las señales a 0) y P25 (los tres días de junio), las dos últimas de F6.
- **Las puntuaciones apenas separan las preguntas con respuesta de las que no la tienen** (medianas):

  | Buscador | Con respuesta | Sin respuesta |
  |---|---|---|
  | TF-IDF | 0,37 | 0,36 |
  | Vectores preentrenados | 0,72 | 0,65 |
  | Zero-shot | 0,35 | 0,31 |
  | Word2Vec propio | 0,94 | 0,96 |

  - El umbral de TF-IDF elegido con las preguntas impares es 0,44 (el exacto, 0,4420, es la puntuación de P13).
  - Con las pares, da confianza baja a 2 de las 3 sin respuesta, pero también a 8 de las 12 con respuesta.

**Con las 28 preguntas de prueba (20 con respuesta y 8 fuera de alcance), pasadas una sola vez:**

| Buscador | Acierto@1 | Acierto@3 |
|---|---|---|
| TF-IDF | 70 % (14) | 100 % (20) |
| Word2Vec propio | 65 % (13) | 95 % (19) |
| Vectores preentrenados | 70 % (14) | 80 % (16) |
| Zero-shot | 35 % (7) | 75 % (15) |

- **El buscador elegido antes de verlas es el mejor:** TF-IDF empata en el primer puesto con los vectores preentrenados y es el único que pone una ficha correcta entre las tres primeras en las 20.
- **Con TF-IDF y 0,44:** confianza alta en 6 de las 20 con respuesta (las 6 con una ficha correcta) y en 1 de las 8 sin respuesta (P51, el magnetotérmico); confianza baja en las otras 14 con respuesta (las 14 con una ficha correcta) y en 7 de las 8 sin respuesta; "no lo sé", ninguna.

## Bloque 5: la respuesta

- **Ante una alarma, la ficha la elige el patrón de señales** (`patron()`), que es transparente. La búsqueda por texto no aporta nada ahí. La respuesta se actualiza mientras dure la alarma.
- **Ante una pregunta escrita, TF-IDF.** Es el mejor con las preguntas de prueba, es el más sencillo y es el único que explica su elección, porque enseña las palabras que la pregunta comparte con la ficha.
- **Umbral de 0,44**, el que da el método del notebook con las preguntas impares de desarrollo.
- **Dos niveles de confianza** (`answer.UMBRAL_CONFIANZA`).
- **Lo que hace con las alarmas y las preguntas** (`notebooks/07_asistente.ipynb`):
  - Las 6 alarmas de firma A, y la del 8 y la del 17 de julio de firma B, se reconocen desde el minuto 15. La del 15 de julio empieza como "carga sin firma" (F7) y pasa a firma B a los 165 minutos;
  - Con las preguntas de desarrollo con respuesta: 9 con confianza alta y 14 con baja enseñan una ficha correcta, y 2 con baja no enseñan ninguna (P23 y P25). Fuera de alcance, 1 con alta (P26) y 4 con baja;
  - Con las de prueba: 6 con confianza alta y 14 con baja, todas con una ficha correcta. Fuera de alcance, 1 con alta (P51) y 7 con baja;
  - Ninguna de las 58 da "no lo sé".
- **En el sistema**: la API (`/prescribe`) devuelve lo mismo que el notebook 07 en las 58 preguntas y en las alarmas, con las fichas leídas de la base de datos, y el chat del dashboard enseña el aviso de confianza baja.

## Bloques

| Bloque | Qué |
|---|---|
| 1 | Base de conocimiento simplificada, con recomendaciones de los manuales |
| 2 | Preprocesado y los cuatro buscadores | 
| 3 | Preguntas de evaluación | 
| 4 | Comparativa y evaluación en `notebooks/06_rag.ipynb` | 
| 5 | Respuesta con plantilla, a una alarma (patrón de señales y `explain_alarm()`) y a una pregunta (TF-IDF, con dos niveles de confianza) | 
| 6 | Carga a SQL (`Base_Conocimiento_RAG`, `Fragmentos_RAG`) |