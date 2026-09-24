# Plan del asistente RAG (paso 9)

*Redactado el 24/09/2026. Se apoya en `investigacion_rag.md`, en la misma carpeta, y en los hechos verificados de `CLAUDE.md`.*

## Estado (24/09/2026)

| Bloque | Estado | Resultado |
|---|---|---|
| B0 · Corpus v0 | **Hecho en parte** | 9 documentos descargados, con título y licencia comprobados sobre cada fichero: `docs/rag/fuentes.md`. Las 3 patentes son imágenes sin texto. 6 documentos quedan pendientes: 3 bloquean la descarga automática y 3 hojas de datos no tienen enlace vigente. |
| B1 · Fichas y cargador | **Hecho, en borrador** | 7 fichas en `docs/rag/fichas/`, todas en `estado: borrador`. `src/rag/knowledge.py` las carga y rechaza cualquier viñeta sin fuente del catálogo; comprobado con 6 casos que deben fallar. **Falta la validación del autor (D2).** |
| B2 · Evaluación | **Plantilla lista** | `docs/rag/evaluacion/preguntas_autor.md`, para que el autor escriba sus preguntas (D4). Los casos de alarma aún no están escritos. |
| B3-B7 | Pendientes | — |

**Lo que las fichas no pueden decir todavía.** De las acciones por perfil, solo el perfil técnico tiene algo en F1 y F2, y es un borrador sacado de fuentes industriales. Todo lo demás de «Qué comprobar» y toda la «Gravedad» está **PENDIENTE**: ninguna fuente descargada describe el procedimiento de Metro do Porto. Hasta que el autor lo valide o aparezca una fuente, el asistente responderá con la observación y las averías compatibles, y remitirá al técnico.

**Regla de todo el paso: no se inventa nada.** Cada afirmación que llegue al operario tiene que salir de una fuente citada:

- los datos y notebooks del proyecto,
- un paper,
- un manual,
- o una validación explícita del autor.

Cuando no hay fuente, el asistente lo dice. Los campos de la base de conocimiento que nadie ha podido respaldar quedan marcados como **pendientes** y no se muestran.

---

## 1. Qué tiene que hacer el asistente

**Entrada:** una alarma del Random Forest, con tres cosas:
- su explicación por señal física (`explain_alarm()`, `notebooks/06_shap.ipynb`),
- un resumen de las señales durante la alarma,
- opcionalmente, una pregunta libre del usuario.

**Salida:** una respuesta con plantilla fija.

| Apartado | De dónde sale |
|---|---|
| Qué se observa | Señales y motivos SHAP de la alarma. Es determinista, sin LLM. |
| Con qué averías es compatible | Tabla firma → fichas (sección 3). Siempre «compatible con», nunca «es». |
| Qué gravedad tiene | Solo lo que diga una ficha con fuente. |
| Qué se puede comprobar | Solo lo que diga una ficha con fuente. |
| Cuándo escalar | Regla fija en el código, no decidida por el LLM. Su contenido se redacta desde fuentes y lo valida el autor (D2). |
| Fuentes | Identificador de cada ficha y fragmento usados. |

**Por qué hacen falta las señales crudas además de SHAP.** El Random Forest no usa `LPS` (ninguno de sus 300 árboles corta por él) y apenas usa `TP3` (`06_shap.ipynb`, pregunta 2).

Por eso los motivos SHAP de una avería de firma B se quedan en «ciclo + corriente» y no la distinguen de una A sin `DV_pressure`. Lo que delata la firma B está en las señales: `TP3` baja y `LPS` activo.

---

## 2. Arquitectura

```
alarma ──► [1] observación ──► [2] consulta ──► [3] recuperación ──► [4] respuesta
            señales + SHAP      texto + firma     fichas + fragmentos    plantilla + citas
                                                          ▲
                                              [0] base de conocimiento
                                              fichas (capa 1) + fuentes (capa 2)
```

| Pieza | Qué hace | Unidad del máster | Módulo previsto |
|---|---|---|---|
| 0. Base de conocimiento | Carga las fichas y los documentos y los parte en fragmentos | — | `src/rag/knowledge.py` |
| Preprocesado | Normalización, regex de unidades y códigos de señal, lematización, glosario es/en | UD1.1, UD1.2 | `src/rag/preprocess.py` |
| 1-2. Observación y consulta | De la alarma a un texto de consulta y un filtro por firma | — | `src/rag/query.py` |
| 3. Recuperación | TF-IDF / BM25, Word2Vec propio, embeddings de Transformers, híbrido | UD1.3, UD1.4, UD2.1, UD2.3 | `src/rag/retrieval.py` |
| 4. Respuesta | Plantilla fija. Primero extractiva, sin LLM; después, LLM intercambiable que solo redacta lo recuperado | UD2.3 | `src/rag/generate.py` |
| Evaluación | recall@k, MRR, abstención, fidelidad y seguridad | — | `src/rag/evaluation.py` |
| Notebook | Comparativa de recuperadores y análisis de errores | — | `notebooks/07_rag.ipynb` |

**Dónde vive cada cosa:**
- Las **fichas** son contenido propio con citas: van a `docs/rag/fichas/` y se versionan.
- Las **fuentes descargadas** van a `docs/rag/fuentes/`. Las que tienen copyright se excluyen en `.gitignore`, como `docs/papers/*.pdf`.
- Un **catálogo** (`docs/rag/fuentes.md`) registra para cada fuente la URL, la licencia, la fecha de consulta y si se puede redistribuir.

**SQL.** El texto canónico irá a `Base_Conocimiento_RAG` y `Fragmentos_RAG` cuando exista la base (paso 4). Mientras tanto, el RAG lee de ficheros, igual que los modelos leen el CSV. Hay que ampliar la restricción `CK_Conocimiento_categoria`: no admite las fichas que no son avería (arranque, sensor, adquisición). Se hará al cargar, en el bloque 7.

---

## 3. Base de conocimiento, capa 1: fichas de modo de fallo

Una ficha por modo de fallo o por situación que explique una falsa alarma. Todas tienen los mismos campos, y cada campo lleva su fuente o queda como **pendiente**:

- componente,
- descripción,
- firma observable en las señales, con valores medidos,
- casos documentados,
- consecuencias documentadas,
- qué comprobar,
- gravedad,
- fuentes,
- nivel de evidencia,
- validado por.

| Ficha | Qué cubre | Fuente disponible hoy | Campos que quedan pendientes |
|---|---|---|---|
| F1 · Purgas del secador (válvula piloto) | Fuga de aire por las purgas con el compresor trabajando | *Scientific Data* 9:764 (avería 2 de 2022); firma A de `03_eda_incidencias` | Qué comprobar; gravedad (un caso siguió en servicio, pero el paper dice que la avería de la APU obliga a retirar el tren) |
| F2 · Fuga en consumidores («clients») | Tubería que alimenta frenos, suspensión, etc. | *Scientific Data* 9:764 (avería 1 de 2022: tren retirado) | Qué comprobar |
| F3 · Fuga de aceite del compresor | Aceite; `Oil_level` y `Oil_temperature` | *Scientific Data* 9:764 (avería 3 de 2022); ficha de MetroPT-3 para `Oil_level` | Qué comprobar. Firma observable: **no hay ningún caso en MetroPT-3** |
| F4 · Arranque tras una parada | Recarga normal de los depósitos; no es avería | `05_isolation_forest` (24 de 29 falsas del IF deslizante), `06_shap`, pregunta 6 | — |
| F5 · «En carga» con el motor parado | `DV_eletric` activa con `Motor_current` ~0 A; no es una fuga | `04_modelo_supervisado` (3 de 4 falsas de la regla) | Causa física: no está determinada |
| F6 · Caída del bloque digital | Las 8 digitales a 0 a la vez durante <= 40 s; fallo de adquisición | `03_eda_incidencias`, sección 11 | — |
| F7 · Carga casi permanente sin firma | Zona gris del 22-25 de junio | `03_eda_incidencias`, sección 10 | Todo lo causal: **sin explicación**, y así debe responderse |

**Tabla firma → fichas compatibles.** Lo que decide qué fichas se buscan:

| Observación en la alarma | Fichas compatibles | Base |
|---|---|---|
| `DV_pressure` alta en carga (mediana > 0,5 bar, `SIGNATURE_DV_PRESSURE`) | F1 | Lectura física de `DV_pressure` y avería 2 de 2022. Hipótesis. |
| `LPS` activo (presión < 7 bar, por definición del sensor) o `TP3` bajo | F2 y F1 | Las dos averías de 2022 dan caídas de presión con `LPS` |
| Carga casi permanente sin ninguna de las dos | F7 (y F1/F2 sin descartar) | Zona gris |
| Motor a ~0 A con `DV_eletric` activa | F5 | `04_modelo_supervisado` |
| Alarma en los primeros minutos de un tramo | F4 | `05`, `06` |

El umbral de la firma B **no se ajusta con datos**: abril-mayo no tiene ningún episodio B, así que cualquier umbral sobre `TP3` se ajustaría al conjunto de evaluación. Por eso se usa el propio `LPS`, cuyo umbral de 7 bar viene fijado en la documentación del sensor.

---

## 4. Base de conocimiento, capa 2: fuentes (corpus v0)

Documentos que respaldan y amplían las fichas. **La licencia y la disponibilidad de cada uno se comprueban al descargarlo** y se anotan en el catálogo. Las dos primeras filas ya están comprobadas; el resto viene de `investigacion_rag.md` y falta verificarlo.

| # | Documento | Aporta | Licencia | Estado |
|---|---|---|---|---|
| 1 | Veloso et al., *Scientific Data* 9:764 (2022) | Averías por componente, consecuencias, requisito de 2 h | CC BY 4.0 | **Verificado el 24/09** |
| 2 | `docs/Data Description_Metro.pdf` | Función de cada señal de MetroPT-3 | Documentación de UCI | En el repositorio |
| 3 | Hechos verificados del proyecto (`CLAUDE.md`, notebooks 03-06) | Firmas, falsas alarmas, zonas grises | Propio | En el repositorio |
| 4 | DOE / Compressed Air Challenge, *Sourcebook* y hojas técnicas | Fugas, secadores, mantenimiento | Público (gobierno de EE. UU.) | Por verificar |
| 5 | Hojas de datos IFM PT5414, LEM AT-B420L y WIKA TC12-M | Sensores de la unidad (citadas por el paper de MetroPT) | Documentación de fabricante | Por verificar |
| 6 | Purdue, *Air Compressor Systems for Passenger Rail Applications* | Unidad de aire en trenes de pasajeros | Acceso libre | Por verificar |
| 7 | APTA-BTS-BC-RP-010-20, *Troubleshooting Transit Bus Air Systems* | Diagnóstico de sistemas de aire | Gratuita, con copyright | Por verificar; hay que descargarla desde el navegador |
| 8 | 49 CFR 232 | Pruebas de fugas y regulación del compresor | Público | Por verificar |
| 9 | Patentes US 10493970, US 9333459 y US 7509233 | Secador ferroviario y diagnóstico del compresor | Público | Por verificar |
| 10 | Guías VADEN (compresor y secador), en español | Fallos, causas y soluciones en el idioma del usuario | Copyright; uso interno | Por verificar |
| 11 | Barros et al. (2020), reglas de alerta sobre esta unidad | Posibles reglas de la operadora | Springer; de pago | **Sin leer**: no se usa hasta tenerlo |

**Lo que no entra:** normas de pago (APTA RT-VIM-S-003-02, EN 13452, ISO 8573-1), que solo se citan en la memoria, y cualquier documento cuya licencia no esté clara.

---

## 5. Evaluación, fijada antes de escribir el código de recuperación

**Conjunto de referencia (*gold set*).** Se escribe en el bloque 2 y no se toca después. Tiene dos partes:

1. **Casos de alarma.** Cada alarma real, con las fichas que *deben* recuperarse según la tabla firma → fichas:
   - Las 8 alarmas del Random Forest en junio-julio, 7 aciertos y la del 8 de junio, que es la UCI #3 sin reparar. Firma A en las seis de junio y B en las dos de julio.
   - Las 4 falsas alarmas genuinas de la regla `pct_carga_60min >= 50`. Tres son con el motor parado (F5); la cuarta, con el motor a corriente de vacío, no tiene ficha, y lo correcto es no forzar una. Además, una muestra de las 24 falsas de arranque del IF deslizante (F4), la zona gris del 22-25 de junio (F7) y las caídas del bloque digital (F6).
   - **Desarrollo con abril-mayo y evaluación con junio-julio**, la misma partición que el modelo. Así, ninguna decisión del RAG se ajusta con los casos con los que se evalúa.
2. **Preguntas libres del usuario**, con las fichas relevantes y **preguntas fuera de alcance**, donde lo correcto es «no lo sé». Las escribe el autor antes de ver el sistema (D4).

**Métricas:**

| Capa | Métrica |
|---|---|
| Recuperación | recall@k (k = 1, 3, 5) y MRR, por recuperador |
| Abstención | % de preguntas fuera de alcance que responde «no lo sé» |
| Fidelidad | Cada frase de la respuesta lleva una cita que existe entre los fragmentos recuperados (comprobación automática) |
| Seguridad | La regla de escalado se cumple en el 100 % de los casos (tests) |
| Utilidad | Revisión del autor, como ingeniero MES, con una rúbrica escrita antes de ver las respuestas |

---

## 6. Bloques de desarrollo

Cada bloque se propone, se confirma y se cierra antes de pasar al siguiente, como el resto del proyecto.

| Bloque | Contenido | Dependencias nuevas | Bloqueado por |
|---|---|---|---|
| **B0** | Descarga del corpus v0 con catálogo | — | Permiso de descarga (D3) |
| **B1** | Formato de las fichas (con perfiles, D1); F4-F7 (fuentes internas) y F1-F3 (*Scientific Data*); cargador `knowledge.py` | Ninguna | Validación del autor (D2) antes de usarlas en respuestas |
| **B2** | Conjunto de referencia y métricas (`evaluation.py`) | Ninguna | Preguntas libres del autor (D4); los casos de alarma no esperan |
| **B3** | Preprocesado y recuperación TF-IDF / BM25; primera medición | spaCy y sus modelos es/en, si se aprueba (D5) | — |
| **B4** | Observación y consulta desde la alarma (`query.py`), conectada con `explain_alarm()` | Ninguna | — |
| **B5** | Word2Vec propio, Transformers e híbrido; comparativa en `07_rag.ipynb` | gensim, sentence-transformers (torch, unos 2,5 GB) | D5 |
| **B6** | Respuesta: primero extractiva, sin LLM; después, LLM intercambiable con la regla de seguridad | Ollama u OpenAI | D6 |
| **B7** | Carga a SQL (`Base_Conocimiento_RAG`, `Fragmentos_RAG`) y ampliación de las categorías | pyodbc | Paso 4 (base de datos) |

**B1, B2 y B4 no necesitan ninguna dependencia nueva**, y B3 solo spaCy. Se puede avanzar mientras se deciden el LLM y los embeddings.

---

## 7. Decisiones del autor

**Tomadas el 24/09/2026:**

| # | Decisión | Qué implica |
|---|---|---|
| D1 | **Usuario final: los tres perfiles** (maquinista, puesto de mando y técnico de mantenimiento), **seleccionables**. Por defecto, **puesto de mando**. | Cada campo de acción de una ficha indica para qué perfiles vale, y la respuesta se filtra por perfil. Un perfil sin acciones respaldadas recibe solo la observación, la gravedad y la indicación de escalar. |
| D2 | **Fuentes citadas y validación del autor.** Claude redacta cada campo solo desde fuentes citadas; el autor, como ingeniero MES, valida cada ficha. | Cada ficha lleva `validado_por` y fecha. Lo que no tenga fuente queda **pendiente** y el asistente responde «consultar al técnico». Una ficha sin validar no pasa a la respuesta final (sí a la evaluación de recuperación). |
| D3 | **Claude descarga el corpus**, con un permiso único sobre la lista completa (nombre, origen y tamaño). | Lo que no se pueda descargar de forma automática (p. ej. APTA) lo baja el autor desde el navegador. |
| D4 | **El autor escribe las preguntas libres, antes de ver el sistema.** Claude le da la plantilla y los tipos de pregunta, no las preguntas. | Evita el sesgo de evaluar con preguntas hechas a la medida del sistema. |

**Pendientes:**

| # | Decisión | Por qué importa |
|---|---|---|
| D5 | **Dependencias de PLN:** spaCy (ligero) y sentence-transformers (torch, unos 2,5 GB) | Sin Transformers no hay comparativa con UD2.3 |
| D6 | **LLM:** Ollama local (gratis, sin internet) u OpenAI (de pago por uso) | El autor pidió coste cero; OpenAI no lo es |
| D7 | **Escribir a los autores de MetroPT** (INESC TEC) para pedir la marca y el modelo de la unidad y, si es posible, extractos de los partes | Es la única vía para acciones específicas de esta unidad |
