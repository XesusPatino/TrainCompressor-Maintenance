<div align="center">

# Mantenimiento predictivo y prescriptivo del compresor de un tren

**Trabajo Fin de Máster · Máster en Inteligencia Artificial**<br>
<sub>Sistema Integrado de Mantenimiento Predictivo y Prescriptivo en Entornos MES mediante Aprendizaje Automático, XAI y Recuperación de Información: Aplicación al Compresor de un Tren (MetroPT-3)</sub><br><br>
*Detecta la fuga de aire con horas de margen, explica por qué salta la alarma y le dice al operario qué comprobar.*

![Python](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![XGBoost](https://img.shields.io/badge/XGBoost-189FDD)
![SHAP](https://img.shields.io/badge/SHAP-FF0D57)
![spaCy](https://img.shields.io/badge/spaCy-09A3D5?logo=spacy&logoColor=white)
![SQL Server](https://img.shields.io/badge/SQL_Server-CC2927?logo=microsoftsqlserver&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)

</div>

<p align="center">
  <img src="docs/img/dashboard/panel_esquema.png" alt="Esquema de la unidad de producción de aire en el dashboard, el 15 de julio de 2020, durante una avería" width="100%">
</p>

<details>
<summary><b>Más capturas</b></summary>
<br>
<p align="center">
  <img src="docs/img/dashboard/esquema_3_firma_a.png" alt="Avería de firma A: DV_pressure alta en las torres secadoras" width="49%">
  <img src="docs/img/dashboard/esquema_5_firma_b.png" alt="Avería de firma B: cae la presión del panel y salta el presostato de baja" width="49%">
  <img src="docs/img/dashboard/panel_probabilidad.png" alt="Probabilidad de avería frente al umbral" width="49%">
  <img src="docs/img/dashboard/panel_alarmas.png" alt="Alarmas de junio y julio, con su patrón y su ficha" width="49%">
</p>
</details>

## La idea

El compresor de un tren de Metro do Porto registra 15 señales cada 10 segundos: presiones, corriente del motor, temperatura del aceite y el estado de sus válvulas y presostatos. Con siete meses de esa telemetría ([MetroPT-3](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset), de febrero a agosto de 2020), este TFM construye lo que haría con ella un sistema MES: **detectar la avería, explicarla y recomendar qué hacer**, dejando cada paso guardado en una base de datos.

> 🎯 **La vara de medir la puso la operadora:** detectar la avería al menos **dos horas** antes de que el tren quede fuera de servicio.

## Qué hace

| | |
|---|---|
| 🚨 **Detecta** | Un XGBoost que reconoce la firma de la fuga: el compresor deja de alternar entre carga y vacío y se queda comprimiendo sin parar. |
| 🔍 **Explica** | SHAP reparte cada alarma entre las señales físicas que la producen: el ciclo de trabajo, `DV_pressure`, la corriente del motor… |
| 🛠️ **Recomienda** | Un asistente que elige la ficha de avería por el patrón de señales y responde con una plantilla fija: qué se ve, con qué es compatible, qué comprobar y qué gravedad tiene. |
| 💬 **Responde preguntas** | El operario escribe en su lenguaje y el asistente le enseña las tres fichas más parecidas (TF-IDF), con confianza alta o baja. |
| 📚 **No inventa nada** | Sin modelo generativo: cada frase de la respuesta sale de una ficha y cita su fuente. |
| 🗄️ **Lo registra todo** | SQL Server guarda la telemetría, las predicciones, sus motivos y la decisión del operario, que vuelve a la etiqueta. |
| 📺 **Lo enseña** | Un dashboard que reproduce junio y julio de 2020 con un reloj simulado, a través de una API REST. |

## Resultados

Entrenado con abril y mayo, y evaluado con junio y julio, por avería y no por muestra.

| | |
|---|---|
| **Averías detectadas** | **6 de 6**, también las 3 de un tipo que el modelo no vio al entrenar |
| **Falsas alarmas** | **1** en dos meses, y no es falsa: el 8 de junio la avería seguía sin reparar |
| **Precisión por episodio** | **0,86** |
| **Margen** | **9 y 78 horas** antes de la intervención en las dos averías documentadas del periodo, frente a las 2 que pide la operadora |

Con solo seis averías de evaluación, el 6 de 6 es compatible con un acierto real desde el 54 % (intervalo de confianza del 95 %).

## Cómo funciona

```mermaid
flowchart LR
    T["📄 Telemetría<br/>MetroPT-3"] --> X["🚨 XGBoost<br/>detecta"]
    X --> S["🔍 SHAP<br/>explica"]
    S --> R["🛠️ Asistente<br/>recomienda"]
    F["📚 Fichas<br/>con fuentes"] --> R
    X --> D[("🗄️ SQL Server")]
    S --> D
    D --> A["⚙️ API REST<br/>FastAPI"]
    R --> A
    A -- "alarma, motivos y fichas" --> P["📺 Dashboard<br/>Streamlit"]
    P -- "decisión del operario" --> A
```

- **El AUC no sirve para decidir.** Todos los métodos, reglas incluidas, dan un ROC-AUC de entre 0,977 y 0,996. Mandan las métricas de la operadora: averías detectadas, falsas alarmas al mes y margen.
- **Partición temporal, nunca aleatoria.** Con una lectura cada 10 segundos, un corte al azar dejaría la misma avería a los dos lados.
- **Dos etiquetas.** El CSV no trae la avería. Se construye con los 4 partes de mantenimiento de UCI y con las 21 ventanas que registró el experto de la operadora (Davari et al., 2021), que forman 16 episodios.
- **El registro se congela a ratos.** En nueve tramos, unas 170 horas, repite la misma lectura. Se detectan y se quitan del análisis y del modelo.
- **Ante una alarma, la ficha la eligen las señales,** no un buscador. Ante una pregunta, TF-IDF: de las cuatro técnicas de lenguaje natural comparadas, es la que mejor sale en la prueba final y la única que explica por qué elige cada ficha.

## Las fases

Un notebook por fase, con el código común en `src/`.

| Notebook | Qué |
|---|---|
| [01 · Análisis exploratorio](notebooks/01_eda.ipynb) | La avería tiene una firma física: el compresor deja de ciclar |
| [02 · Variables](notebooks/02_features.ipynb) | El ciclo de trabajo, por tramo continuo del registro |
| [03 · Modelo supervisado](notebooks/03_modelo_supervisado.ipynb) | Regresión logística, Random Forest y XGBoost, evaluados por avería |
| [04 · Isolation Forest](notebooks/04_isolation_forest.ipynb) | Un detector sin etiquetas: detecta, pero con demasiadas falsas alarmas |
| [05 · SHAP](notebooks/05_shap.ipynb) | Qué ha aprendido el modelo y por qué salta cada alarma |
| [06 · Buscadores](notebooks/06_rag.ipynb) | Cuatro técnicas de lenguaje natural, con alarmas reales y 58 preguntas de operario |
| [07 · Asistente](notebooks/07_asistente.ipynb) | La respuesta que ve el operario |

## Stack

| | |
|---|---|
| **Datos y modelos** | pandas, scikit-learn y XGBoost |
| **Explicabilidad** | SHAP |
| **Lenguaje natural** | spaCy, TF-IDF, Word2Vec (gensim) y un Transformer zero-shot (transformers) |
| **Base de datos** | SQL Server 2025 Express, o LocalDB |
| **API** | FastAPI |
| **Dashboard** | Streamlit y Plotly |

## Ponerlo en marcha

<details>
<summary>Instalación en local, con SQL Server</summary>
<br>

Necesitas Python 3.11, SQL Server Express o LocalDB ([`sql/README.md`](sql/README.md)) y el [CSV de MetroPT-3](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset), en `../MetroPT3(AirCompressor).csv`.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python -m src.data.ingest_sql        # crea la base y carga la telemetría
python -m src.rag.to_sql             # carga las fichas del asistente
python -m src.models.replay          # reproduce junio y julio de 2020

python -m uvicorn api.main:app       # API en http://localhost:8000/docs
python -m streamlit run dashboard/app.py   # en otro terminal: http://localhost:8501
```

Qué es cada parte del dashboard y cómo se usa, en la [guía del dashboard](docs/guia-dashboard.md).

</details>

## Estructura

<details>
<summary>Cómo está organizado el código</summary>
<br>

```
src/
  data/         carga, etiquetado, variables y carga a SQL Server
  models/       supervisado, anomalías, evaluación por avería y reproducción
  xai/          explicabilidad con SHAP
  rag/          asistente: fichas, preprocesado, buscadores y respuesta
  sistema.py    lo que sabe el sistema en un minuto dado
notebooks/      uno por fase
sql/            esquema, datos maestros y vistas
api/            FastAPI
dashboard/      Streamlit
docs/           guía del dashboard, fichas del asistente y documentación del dataset
```

</details>

<div align="center">
<sub>Trabajo Fin de Máster de <a href="https://github.com/XesusPatino">@XesusPatino</a> · Datos: MetroPT-3 (UCI Machine Learning Repository)</sub>
</div>
