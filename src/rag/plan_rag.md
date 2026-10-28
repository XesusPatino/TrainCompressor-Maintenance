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
- **F8, glosario de las 15 señales:** se genera desde `SIGNAL_INFO`, sin copiarlo.
- **Cada viñeta es un fragmento** y cada una cita su fuente del catálogo (`docs/rag/fuentes.md`).
- **"Qué comprobar" y "Gravedad"** salen de manuales públicos de aire comprimido (DOE, Compressed Air Challenge) y del paper de MetroPT. Los manuales describen instalaciones industriales, no trenes, y la respuesta lo avisa. `ICEC08` (compresores de trenes de pasajeros) y `APTA-RP10` (autobuses).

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

- **Preguntas del operario** (`docs/rag/evaluacion/preguntas_autor.md`): cada una con la ficha que debería salir, e incluyen preguntas fuera de alcance. Iba a escribirlas el autor. El 24/09 decidió que las redactara Claude con lenguaje coloquial de operario, y se fijaron antes de ejecutar los buscadores con ellas. Cambios después: el 13/10, P25 pasó a esperar F6 en lugar de F7 (los tres días de junio eran un tramo congelado); el 28/10, al revisar la fase 6, el autor retocó la redacción de casi todas, ya conociendo los resultados.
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
  - % de preguntas fuera de alcance a las que responde «no lo sé». El umbral de «no lo sé» se fija con una parte de las preguntas y se evalúa con el resto.

Al escribir el notebook se concretó la evaluación con alarmas, antes de ejecutar los buscadores:
- se miran los primeros 15 minutos de cada alarma (los de `explain_alarm()`), descritos con frases fijas (`src/rag/alarm.py`);
- dos patrones más: carga sin firma → F7, y válvula en carga con el motor en vacío → F5;
- se busca solo entre F1 y F7, porque el glosario no dice qué le pasa a la unidad.

## Resultados (`notebooks/06_rag.ipynb`, 28/10)

*Vuelto a ejecutar el 28/10/2026, con XGBoost y con las fichas y preguntas revisadas por el autor. Se ejecutó en el portátil de trabajo, en un entorno temporal con las versiones de `requirements.txt`. El XGBoost se regeneró con una copia del notebook 03, que dio las mismas salidas que la versión guardada. Los textos del notebook siguen siendo los del 24/09. Las cifras del 24/09 (Random Forest y fichas sin revisar) están en el historial de git.*

**Las fichas se distinguen poco entre sí:**
- K-Means (k = 8, sobre TF-IDF) tiene una pureza del 45 %. Solo dos clústeres son casi de una ficha: el del aceite (F3, 69 %) y el de las zonas de fuga de F2 (67 %, 6 fragmentos). El arranque (F4) se reparte en dos clústeres, y el resto son temas que cruzan fichas.
- Entre el 37 % y el 45 % de los fragmentos tiene como vecino más parecido uno de su misma ficha: Word2Vec propio 45 %, TF-IDF 44 % y vectores preentrenados 37 %.

**Con alarmas:**
- 39 situaciones de junio-julio (de XGBoost, de la regla y del Isolation Forest), que dan solo 12 descripciones distintas. Los 24 arranques comparten la misma descripción.
- **Ningún buscador es fiable con alarmas.** Acierto@1 por patrón:

  | Buscador | Acierto@1 |
  |---|---|
  | Vectores preentrenados | 47 % |
  | Zero-shot | 40 % |
  | TF-IDF | 37 % |
  | Word2Vec propio | 30 % |

  - Por alarma, el zero-shot llega al 71 % porque acierta los 24 arranques, cuya descripción repite el título de F4.
  - TF-IDF y Word2Vec ponen F7 en primer lugar en casi todas las descripciones.
- Describir solo lo anómalo sube TF-IDF al 67 % por patrón y al 87 % por alarma. Fue una prueba a posteriori y no se adopta.
- De las tres alarmas de firma B de XGBoost, la del 15/07 no muestra la firma en sus primeros 15 minutos. Con la alarma entera sí la muestra, pero ningún buscador da F2 ni F1.

**Con 30 preguntas de operario (25 con respuesta y 5 fuera de alcance):**

| Buscador | Acierto@1 | Acierto@3 |
|---|---|---|
| TF-IDF | 52 % (13) | 88 % (22) |
| Word2Vec propio | 56 % (14) | 100 % (25) |
| Vectores preentrenados | 68 % (17) | 84 % (21) |
| Zero-shot | 48 % (12) | 76 % (19) |

- **Ninguno domina, pero el orden ha cambiado.** Ahora:
  - los vectores preentrenados son los que más aciertan en el primer puesto;
  - el Word2Vec propio es el único que siempre pone una ficha correcta entre las tres primeras;
  - TF-IDF ya no es el mejor en ninguna de las dos métricas.
- Cada buscador acierta tipos distintos (acierto@1):
  - TF-IDF, las de señal (4 de 5) y las de acción (4 de 6); falla las de diagnóstico (1 de 6) y las de falsas alarmas (1 de 4);
  - el zero-shot acierta las 5 de señal y ninguna de las 4 de gravedad;
  - los vectores preentrenados, las 4 de gravedad y 5 de las 6 de acción.
- **Cuatro preguntas no las acierta ningún buscador:**
  - P01, la firma A típica;
  - P06, el aire que sopla por las torres;
  - P23, todas las señales a 0, que F6 ya no trata;
  - P25, los tres días de junio.
- **«No lo sé»:** las puntuaciones apenas separan las preguntas con respuesta de las que no tienen (medianas):

  | Buscador | Con respuesta | Sin respuesta |
  |---|---|---|
  | TF-IDF | 0,41 | 0,37 |
  | Vectores preentrenados | 0,73 | 0,65 |
  | Zero-shot | 0,35 | 0,31 |
  | Word2Vec propio | 0,94 | 0,95 |

  - El umbral de TF-IDF elegido con las preguntas impares es 0,44.
  - Con las pares, dice «no lo sé» a 2 de las 3 sin respuesta, y responde a 7 de las 12 con respuesta: en 4 de ellas acierta en el primer puesto.
  - Con 5 preguntas fuera de alcance, el umbral es orientativo.

## Bloque 5: la respuesta

- **Ante una alarma, la ficha la elige el patrón de señales** (`patron()`), que es transparente. La búsqueda por texto no aporta nada ahí. La respuesta se actualiza mientras dure la alarma. *Aprobado por el autor el 24/09.*
- **Ante una pregunta escrita, TF-IDF.** Se enseñan las tres primeras fichas como «compatibles» y se usa un umbral de «no lo sé» de 0,36 como punto de partida. *Aprobado por el autor el 25/09.*
  - **Pendiente de decidir por el autor:** la elección se apoyaba en que TF-IDF era el mejor entre los tres primeros (92 %) y el único que separaba algo las preguntas sin respuesta. Con la ejecución del 28/10 ya no es así. A su favor sigue que enseña las palabras que la pregunta comparte con la ficha.
  - **El umbral también lo decide el autor:** el sistema usa 0,36, y el método del notebook da 0,44 (el 13/10 y el 28/10). Lo que haría el asistente con TF-IDF ante las 30 preguntas, recalculado aparte el 28/10 (no está en ningún notebook):

    | Umbral | Con respuesta (25): «no lo sé» | Enseña una correcta | Ninguna correcta | Sin respuesta (5): «no lo sé» |
    |---|---|---|---|---|
    | 0,36 | 9 | 14 | 2 | 2 |
    | 0,44 | 13 | 11 | 1 | 4 |

- **Hecho el 25/09** en `src/rag/answer.py`, con `notebooks/07_asistente.ipynb`. Cifras del 25/09, con el Random Forest; se reescriben al volver a ejecutar el notebook 07:
  - las 6 alarmas de firma A se reconocen desde el minuto 15;
  - las 2 de firma B, a los 30 y a los 165 minutos, gracias a la actualización;
  - con las preguntas, cuando responde, enseña una ficha correcta 17 de 18 veces; se calla en 7 de las 25 que tenían respuesta.

## Bloques

| Bloque | Qué | Estado |
|---|---|---|
| 1 | Base de conocimiento simplificada, con recomendaciones de los manuales | Hecho el 24/09; puesto al día el 13/10 (tramos congelados y XGBoost). Revisado por el autor en octubre |
| 2 | Preprocesado y los cuatro buscadores | Hecho el 24/09 |
| 3 | Preguntas de evaluación | Hecho el 24/09: 30 preguntas de operario, redactadas por Claude a petición del autor. Redacción retocada por el autor el 28/10 |
| 4 | Comparativa y evaluación en `notebooks/06_rag.ipynb` | Hecho el 24/09, con alarmas y con preguntas. Vuelto a ejecutar el 28/10 con las fichas y preguntas revisadas. **Falta reescribir sus textos**, que son los del 24/09 |
| 5 | Respuesta con plantilla, a una alarma (patrón de señales y `explain_alarm()`) y a una pregunta (TF-IDF) | Hecho el 25/09: `src/rag/answer.py` y `notebooks/07_asistente.ipynb`. **Falta decidir buscador y umbral, y volver a ejecutar el notebook 07** |
| 6 | Carga a SQL (`Base_Conocimiento_RAG`, `Fragmentos_RAG`) | Hecho el 27/09: `python -m src.rag.to_sql` (8 fichas, 96 fragmentos). **Falta volver a cargarlas** con las fichas revisadas (99 fragmentos), en el portátil de SQL Server |

## Decisiones del autor (24/09/2026)

- Simplificar el plan a nivel de TFM, con un solo tipo de usuario.
- Comparar buscadores del temario, incluido un Transformer zero-shot.
- Respuesta con plantilla fija, sin modelo generativo.
- Recomendaciones sacadas de manuales públicos, citadas y revisadas por el autor.
- Las preguntas de evaluación las redacta Claude con lenguaje coloquial de operario.
- Ante una alarma, la ficha la elige el patrón de señales, y la respuesta se actualiza mientras dure la alarma.
- Ante una pregunta escrita, TF-IDF (25/09).
- Quitar el campo `revisada` de las fichas, del código y de la tabla `Base_Conocimiento_RAG`, porque las fichas ya están revisadas (28/10).
