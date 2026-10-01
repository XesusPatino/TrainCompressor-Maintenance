# Sistema Integrado de Mantenimiento Predictivo y Prescriptivo en Entornos MES

**TFM — Máster en Inteligencia Artificial**
Aplicación al compresor de un sistema ferroviario (dataset MetroPT-3)

*Xesús Patiño Martínez*

---

## Qué hace

A partir de la telemetría real del compresor de un tren, el sistema **detecta** cuándo se está produciendo una fuga de aire, **explica** en qué señales se apoya esa detección, y **recomienda** al operario qué revisar.

Tres capas encadenadas:

| Capa | Qué aporta | Tecnología |
|---|---|---|
| Predictiva | clasifica el estado del compresor (normal / fuga) | scikit-learn, XGBoost, Isolation Forest |
| Explicativa | atribuye la predicción a señales concretas | SHAP |
| Prescriptiva | recomienda qué comprobar, con sus fuentes | RAG (spaCy, TF-IDF, Word2Vec, Transformer zero-shot) |

Todo ello expuesto por una API REST y consumido desde un dashboard, con las predicciones persistidas en SQL Server (Express o LocalDB, gratuitos, en local) para trazabilidad y auditoría.

## Estado del proyecto

| Módulo | Estado |
|---|---|
| EDA y caracterización del dataset | **completado** — [`notebooks/01_eda.ipynb`](notebooks/01_eda.ipynb) |
| Base de datos (SQL Server) | **completado**: esquema ([`sql/`](sql/)) y carga ([`src/data/ingest_sql.py`](src/data/ingest_sql.py)) en SQL Server 2025 Express, verificada contra el código |
| Variables derivadas (ciclo de trabajo) | **completado** — [`notebooks/02_features.ipynb`](notebooks/02_features.ipynb) |
| EDA de las 21 ventanas del experto | **completado** — [`notebooks/03_eda_incidencias.ipynb`](notebooks/03_eda_incidencias.ipynb) |
| Modelo supervisado binario (comparativa de algoritmos) | **completado** — [`notebooks/04_modelo_supervisado.ipynb`](notebooks/04_modelo_supervisado.ipynb) |
| Isolation Forest (detección de anomalías) | **completado** — [`notebooks/05_isolation_forest.ipynb`](notebooks/05_isolation_forest.ipynb); no aporta como alarma |
| SHAP sobre ambos modelos | **completado** — [`notebooks/06_shap.ipynb`](notebooks/06_shap.ipynb) |
| Asistente RAG prescriptivo | **completado**: base de conocimiento ([`docs/rag/fichas/`](docs/rag/fichas/)), buscadores y su evaluación ([`notebooks/07_rag.ipynb`](notebooks/07_rag.ipynb)) y respuesta con plantilla ([`notebooks/08_asistente.ipynb`](notebooks/08_asistente.ipynb)). Queda la revisión técnica de las fichas por el autor. Plan en [`src/rag/plan_rag.md`](src/rag/plan_rag.md) |
| API REST (FastAPI) | **completado**: junio-julio reproducidos desde la base ([`src/models/replay.py`](src/models/replay.py)), con el mismo resultado que el notebook 04; API con `/predict`, `/explain` y `/prescribe` sobre un reloj simulado, verificada contra el notebook 08, y `/confirmar` para que el operario confirme o descarte cada alarma ([`api/main.py`](api/main.py), lógica en [`src/sistema.py`](src/sistema.py)) |
| Dashboard (Streamlit) | **en curso**: versión 2 ([`dashboard/app.py`](dashboard/app.py)), un panel de telemetría en oscuro: esquema de la unidad de producción de aire con cada pieza en rojo o naranja según la alarma y la gravedad de su ficha, alarmas con la decisión del operario, gráficas, reloj simulado y asistente. Solo habla con la API |
| Memoria | **por empezar**: plan con el índice según la guía del máster y la revisión del proyecto fase a fase en [`docs/plan-memoria.md`](docs/plan-memoria.md) |

## El dataset

[MetroPT-3](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset) (UCI ML Repository, ID 791): telemetría del compresor de un tren en explotación en Oporto.

| | |
|---|---|
| Volumen | 1.516.948 filas × 15 señales (7 analógicas + 8 digitales) |
| Rango | 2020-02-01 → 2020-09-01 |
| Muestreo | 10 s (0,1 Hz), verificado sobre los timestamps: el CSV publicado está diezmado 10:1 frente al 1 Hz adquirido |
| Cobertura | ~176 días de datos sobre 213 de calendario (331 huecos de más de un minuto) |
| Calidad | sin valores nulos; señales digitales binarias limpias |
| Etiqueta | **no viene en el CSV**: se construye cruzando los partes de mantenimiento (4 incidencias, todas fuga de aire) → 1,97 % de clase positiva. Etiqueta ampliada: 21 ventanas de fallo reportadas por el experto de la operadora entre abril y julio (16 episodios), publicadas en Davari et al., DSAA 2021 |

El CSV pesa 218 MB y **no está versionado**: vive en la carpeta padre (`10_TFM/`). `src/config.py` resuelve la ruta, así que no hace falta tocar código para reubicarlo.

## Qué reveló el análisis exploratorio

**La fuga tiene una firma física inequívoca: el compresor deja de ciclar.** En condiciones normales alterna entre carga y vacío y pasa un 14 % del tiempo comprimiendo. Durante las cuatro incidencias documentadas, sin excepción, pasa entre el 97 % y el 100 %: el aire se escapa tan rápido que nunca alcanza la presión de corte y el regulador jamás ordena volver a vacío.

Hay un contrasentido que conviene señalar, porque es fácil equivocarse: los **arranques por hora bajan** durante la avería, de 2,8 a prácticamente cero. No es que el compresor arranque más, es que no llega a parar. Un contador de arranques usado como indicador de fuga daría exactamente la señal contraria a la correcta.

**Un ROC-AUC alto no probará nada.** `DV_pressure` alcanza por sí sola un AUC de 0,99 y `Oil_temperature` de 0,98, sin modelo de por medio. Cualquiera puede llegar a 0,99 con una variable y un umbral, así que la evaluación se apoyará en incidencias no vistas, antelación de la detección y revisión de falsos positivos, no en la métrica agregada.

**La avería no se anuncia, pero se detecta a tiempo.** Solo una de las cuatro (la del 15 de julio) muestra degradación progresiva previa; las otras tres aparecen de golpe. Ahora bien, el requisito que fijó la operadora del metro es **detectar la avería al menos dos horas antes de que el tren quede fuera de servicio**, y medido contra esa referencia el margen es de **entre 11,5 y 77,7 horas en las cuatro incidencias**. Es detección temprana, no predicción — y es exactamente lo que la empresa pedía.

**La etiqueta está incompleta.** Hay al menos cinco días con carga casi permanente, indistinguible de la de las incidencias documentadas, que no aparecen en ningún parte de mantenimiento. Los partes registran las averías que alguien documentó, no todas las que ocurrieron: la precisión medida será una cota inferior de la real.

**Y el informe del experto lo confirma.** Davari et al. (*DSAA 2021*) publican los 21 fallos que registró el experto de la operadora entre abril y julio. De los cinco días sospechosos, los tres que caen en ese periodo (12 abr, 13 may y 20 may) están en su lista. Evaluada contra esa etiqueta, una simple regla de umbral sobre el % de tiempo en carga detecta 15 de 16 episodios, y su precisión pasa de 0,17 a 0,62: más de la mitad de sus «falsas alarmas» eran averías reales ([`experiments/03_ventanas_experto.py`](experiments/03_ventanas_experto.py)).

**Hay dos firmas de avería, no una** ([`notebooks/03_eda_incidencias.ipynb`](notebooks/03_eda_incidencias.ipynb)). En los 13 episodios de abril a junio, `DV_pressure` sube con el compresor en carga, compatible con aire escapando por la descarga de las torres secadoras; en los 3 de julio, `TP3` cae y salta el presostato de baja, compatible con una pérdida aguas abajo. La lectura física es una hipótesis: ninguna fuente da el componente de cada avería. Todos los episodios de entrenamiento son del primer tipo, y la evaluación incluye los del segundo.

## Resultado del modelo supervisado

Entrenado con abril-mayo (10 episodios del experto) y evaluado en junio-julio (6 episodios), con partición temporal y el protocolo por episodio de la operadora ([`notebooks/04_modelo_supervisado.ipynb`](notebooks/04_modelo_supervisado.ipynb)):

| Método | Episodios detectados | Falsas alarmas | Precisión |
|---|---|---|---|
| **Random Forest (referencia)** | 5/6 | 1 | 0,83 |
| Regresión logística | 5/6 | 1 | 0,83 |
| XGBoost | 4/6 | 1 | 0,80 |
| Regla `pct_carga_60min >= 50` | 6/6 | 5 | 0,55 |

El modelo cambia un episodio de recall por cuatro falsas alarmas menos en dos meses, y la única que da no es falsa: el 8 de junio el compresor sigue en carga continua con la avería UCI #3 aún sin reparar. Las dos averías de UCI del periodo se detectan con 9 y 78 horas de margen sobre la intervención, frente a las 2 que exige la operadora. Lo que se pierde es un episodio de la segunda firma, que el modelo no vio al entrenar.

## Resultado del detector de anomalías

Un Isolation Forest entrenado solo con la operación normal de febrero promete lo que al supervisado le falta: no necesita haber visto una avería para señalarla ([`notebooks/05_isolation_forest.ipynb`](notebooks/05_isolation_forest.ipynb)). En la práctica **no compensa**. En junio-julio, con el umbral calibrado igual que el del supervisado, la versión entrenada solo con febrero detecta 3 de 6 episodios, y la que se reentrena cada semana los detecta todos, pero con 29 falsas alarmas en dos meses. La mayoría de esas falsas alarmas son arranques del tren tras una parada, que para un detector sin etiquetas son tan raros como una avería.

Deja dos lecciones útiles: la versión que se reentrena cada semana **anticipa 13 horas** la única avería con degradación progresiva, y la avería de julio que se le escapa al supervisado se reconoce mejor con una sola variable física —carga continua al arrancar— que con un detector genérico. **El detector principal del sistema es el supervisado.**

## Qué ha aprendido el modelo (SHAP)

SHAP reparte cada predicción entre las variables que la producen, y sirve para dos cosas: auditar qué ha aprendido el modelo y explicarle al operario por qué salta cada alarma ([`notebooks/06_shap.ipynb`](notebooks/06_shap.ipynb)). Las variables se agrupan por la señal física de la que salen, porque SHAP reparte al azar el mérito entre variables que dicen lo mismo.

- **El modelo ha aprendido la física de la fuga.** El grupo que más pesa es el ciclo de trabajo: el compresor que no para.
- **Pero está atado al tipo de avería que vio al entrenar.** Con `DV_pressure` alta, la señal de la firma A, suma hasta +0,12 de probabilidad; en las averías de la firma B, donde `DV_pressure` es normal, resta hasta 0,22. La avería de julio que se escapa se queda en 0,55 por esa resta, con el umbral en 0,70.
- **Las señales propias de la firma B están en el modelo, pero no las usa.** Ninguno de sus 300 árboles corta por el presostato de baja (`LPS`), que en abril-mayo nunca se activó en una avería, y la presión del panel (`TP3`) apenas pesa. No es un problema de umbral: el modelo necesita ver esa avería al entrenar.
- **Lo que evita las falsas alarmas son tres frenos**: la corriente del motor, `DV_pressure` y la temperatura del aceite. El aceite, que el EDA señaló por su sesgo estacional, no detecta averías: solo frena falsas alarmas.
- **Cada alarma sale con dos o tres motivos físicos**, y los motivos distinguen las dos firmas: ciclo de trabajo y `DV_pressure` en la A, ciclo y corriente en la B. Es la entrada del asistente prescriptivo.
- **Las falsas alarmas del Isolation Forest en los arranques tienen una causa concreta**: al empezar cada tramo, dos variables de ciclo de una hora trabajan con 15 minutos de historia y hacen que todo arranque parezca anómalo. Queda como primera mejora de las variables.

## El asistente: qué ficha encuentra cada técnica de PLN

El asistente busca en una base de conocimiento de 8 fichas (96 frases, cada una con su fuente) con cuatro técnicas del temario: TF-IDF, un Word2Vec entrenado con las fichas, vectores de palabra preentrenados en español y un Transformer zero-shot ([`notebooks/07_rag.ipynb`](notebooks/07_rag.ipynb)). Se evalúa de dos formas:
- con las 37 alarmas reales de junio-julio del Random Forest, la regla y el Isolation Forest, descritas con frases fijas a partir de las señales;
- con 30 preguntas en lenguaje de operario, 5 de ellas sin respuesta en la base.

- **Ningún buscador es fiable con alarmas.** TF-IDF acierta 2 de cada 3 patrones de señales, pero falla los arranques: las frases que dicen que todo está normal tapan la que dice que es un arranque. El Transformer solo acierta cuando la descripción repite el título de la ficha, y las medias de vectores diluyen la única palabra que distingue.
- **Por eso, ante una alarma, la ficha la eligen las propias señales.** El patrón de señales es transparente y se explica señal por señal; buscar por texto añade un paso que solo puede equivocarse.
- **La firma B se ve tarde.** A los 15 minutos de la alarma, `TP3` todavía no ha caído y `LPS` no se ha activado. La respuesta a una alarma se actualiza mientras dure.
- **Con preguntas escritas, ninguno domina.** Los cuatro aciertan a la primera entre el 52 % y el 64 %, y cada uno acierta tipos de pregunta distintos: el Transformer, las de diagnóstico; los vectores preentrenados, las de qué revisar; TF-IDF, las de señales. **TF-IDF pone la ficha correcta entre las tres primeras en el 92 % de las preguntas**, y es el único cuyas puntuaciones permiten, aunque con poco margen, decir «no lo sé». Es el que usa el asistente para las preguntas.

**La respuesta** ([`notebooks/08_asistente.ipynb`](notebooks/08_asistente.ipynb), [`src/rag/answer.py`](src/rag/answer.py)) sigue siempre la misma plantilla:
- **Ante una alarma:** qué se ve en las señales, por qué ha saltado (SHAP), con qué es compatible, qué comprobar, qué gravedad tiene y de dónde sale cada frase.
- **Ante una pregunta:** las tres fichas más parecidas, cada una con su frase más parecida y las palabras en común, o «no lo sé».

Con las alarmas reales, las 6 de firma A se reconocen desde el minuto 15, y las 2 de firma B, a los 30 y a los 165 minutos, gracias a que la respuesta se actualiza. Con las preguntas, cuando responde, enseña una ficha correcta 17 de 18 veces; a cambio, se calla en 7 de las 25 que tenían respuesta.

## Decisiones metodológicas

- **Split temporal, nunca aleatorio.** Con una muestra cada 10 s, un split aleatorio deja instantes contiguos de la misma incidencia a ambos lados del corte: el modelo memoriza vecinos temporales en lugar de aprender el fallo, y las métricas se disparan a valores irreales.
- **Nunca *accuracy* como métrica principal.** Con un 1,97 % de positivos, predecir siempre "normal" acierta el 98 % sin detectar una sola fuga. Y el ROC-AUC por muestra se satura por encima de 0,98 con casi cualquier variable, así que tampoco discrimina. **La métrica principal es la evaluación por episodio** que fijó la operadora: ¿se detectó la avería?, ¿cuántas falsas alarmas al mes?, ¿con cuánto margen antes de la intervención?
- **Clasificación binaria.** Solo hay un modo de fallo documentado. El informe del experto amplía las ventanas pero no desglosa el tipo de fallo, así que el planteamiento sigue siendo fallo / normal.
- **Features derivadas por tramo continuo**, respetando los huecos del registro.
- **El asistente no inventa nada.** Busca en una base de conocimiento con técnicas de PLN del temario del máster (limpieza con spaCy, TF-IDF, Word2Vec y un Transformer zero-shot) y responde con una plantilla fija: cada frase sale de una ficha y lleva su fuente. En mantenimiento industrial, una alucinación no es un error inocuo.

## Estructura

```
TFM_IA/
├── src/
│   ├── config.py        rutas, diccionario de señales y ventanas de fallo
│   ├── viz.py           paleta y estilo comunes a todas las figuras
│   ├── data/            carga, etiquetado, continuidad temporal, features
│   ├── models/          supervisado, anomalías, evaluación por episodio, registro de modelos y reproducción
│   ├── xai/             explicabilidad (SHAP)
│   └── rag/             asistente: fichas, preprocesado (spaCy), buscadores, alarmas y respuesta
├── notebooks/           01 EDA · 02 variables · 03 incidencias · 04 supervisado · 05 anomalías · 06 SHAP · 07 buscadores · 08 asistente
├── experiments/         pruebas independientes con su veredicto, fuera del pipeline
├── sql/                 esquema de SQL Server
├── api/                 FastAPI: /predict, /explain, /prescribe (la lógica, en src/sistema.py)
├── dashboard/           Streamlit: app.py, que solo habla con la API
├── artifacts/           modelos y figuras generados (no versionado)
└── docs/                documentación del dataset, anteproyecto, hoja de ruta, plan de la memoria, plantillas y fichas de papers
```

## Puesta en marcha

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
jupyter lab notebooks/01_eda.ipynb
```

Requiere Python 3.11. **Usar siempre este `.venv`**: las versiones de `requirements.txt` están fijadas porque con otras (pandas 3, scikit-learn 1.9) cambian algunas cifras secundarias de los modelos, y un modelo guardado con una versión de scikit-learn no se carga de forma fiable con otra. En Windows, el código que use el asistente, la base de datos o la API tiene que importar `src` antes que pandas (ver [`src/__init__.py`](src/__init__.py)).

**El sistema completo** (base de datos, reproducción y API), en PowerShell o en un terminal normal, con SQL Server instalado (ver [`sql/README.md`](sql/README.md)):

```bash
.venv/Scripts/python -m src.data.ingest_sql
```

```bash
.venv/Scripts/python -m src.rag.to_sql
```

```bash
.venv/Scripts/python -m src.models.replay
```

```bash
.venv/Scripts/python -m uvicorn api.main:app
```

```bash
.venv/Scripts/python -m streamlit run dashboard/app.py
```

- Los tres primeros montan la base, cargan las fichas y reproducen junio-julio de 2020. Tardan unos dos minutos en total, y basta con hacerlo una vez.
- El cuarto arranca la API, en unos 25 segundos. Su documentación, donde se puede probar cada endpoint, está en http://localhost:8000/docs. Carga las predicciones al arrancar: si se repite la reproducción, hay que reiniciarla.
- Todas las consultas a la API llevan un `momento` de 2020, el reloj simulado: por ejemplo, `http://localhost:8000/prescribe?momento=2020-07-15T17:21`.
- El último, en otro terminal y con la API ya arrancada, abre el dashboard en http://localhost:8501. **Qué es cada parte y cómo se usa, en la [guía del dashboard](docs/guia-dashboard.md).**

El dataset debe estar en `../MetroPT3(AirCompressor).csv` respecto a esta carpeta. Se descarga del [repositorio de UCI](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset).
