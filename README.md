<div align="center">

# Predictive and prescriptive maintenance for a train compressor

**Master's thesis · Master in Artificial Intelligence**<br>
<sub>Integrated Predictive and Prescriptive Maintenance System for MES Environments using Machine Learning, XAI and Information Retrieval: Application to a Train Compressor (MetroPT-3)</sub><br><br>
*Detects air leaks hours in advance, explains why each alarm fires and tells the operator what to check.*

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
  <img src="docs/img/dashboard/panel_esquema.png" alt="Diagram of the air production unit in the dashboard on 15 July 2020, during a failure" width="100%">
</p>

<details>
<summary><b>More screenshots</b></summary>
<br>
<p align="center">
  <img src="docs/img/dashboard/esquema_3_firma_a.png" alt="Signature A failure: high DV_pressure at the drying towers" width="49%">
  <img src="docs/img/dashboard/esquema_5_firma_b.png" alt="Signature B failure: the panel pressure drops and the low-pressure switch trips" width="49%">
  <img src="docs/img/dashboard/panel_probabilidad.png" alt="Failure probability against the threshold" width="49%">
  <img src="docs/img/dashboard/panel_alarmas.png" alt="June and July alarms, with their pattern and their knowledge card" width="49%">
</p>
</details>

## The idea

The compressor of a Metro do Porto train logs 15 signals every 10 seconds: pressures, motor current, oil temperature and the state of its valves and pressure switches. Using seven months of that telemetry ([MetroPT-3](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset), February to August 2020), this thesis builds what an MES would do with it: **detect the failure, explain it and recommend what to do**, storing every step in a database.

> 🎯 **The bar was set by the operator:** detect the failure at least **two hours** before the train has to be taken out of service.

The notebooks, the code comments and the documentation are in Spanish.

## What it does

| | |
|---|---|
| 🚨 **Detects** | An XGBoost model that recognises the signature of a leak: the compressor stops cycling between load and idle and keeps compressing non-stop. |
| 🔍 **Explains** | SHAP splits each alarm across the physical signals behind it: the duty cycle, `DV_pressure`, the motor current… |
| 🛠️ **Recommends** | An assistant that picks the failure card from the signal pattern and answers with a fixed template: what is seen, what it is compatible with, what to check and how serious it is. |
| 💬 **Answers questions** | The operator types in their own words, and the assistant shows the three closest cards (TF-IDF), with high or low confidence. |
| 📚 **Makes nothing up** | No generative model: every sentence of the answer comes from a card and cites its source. |
| 🗄️ **Logs everything** | SQL Server stores the telemetry, the predictions, their reasons and the operator's decision, which feeds back into the label. |
| 📺 **Shows it** | A dashboard that replays June and July 2020 on a simulated clock, through a REST API. |

## Results

Trained on April and May, evaluated on June and July, per failure and not per sample.

| | |
|---|---|
| **Failures detected** | **6 out of 6**, including the 3 of a type the model never saw during training |
| **False alarms** | **1** in two months, and it is not really false: on 8 June the failure had still not been repaired |
| **Per-episode precision** | **0.86** |
| **Lead time** | **9 and 78 hours** before the repair in the two documented failures of the period, against the 2 hours the operator requires |

With only six failures to evaluate on, 6 out of 6 is compatible with a true detection rate as low as 54 % (95 % confidence interval).

## How it works

```mermaid
flowchart LR
    T["📄 Telemetry<br/>MetroPT-3"] --> X["🚨 XGBoost<br/>detects"]
    X --> S["🔍 SHAP<br/>explains"]
    S --> R["🛠️ Assistant<br/>recommends"]
    F["📚 Cards<br/>with sources"] --> R
    X --> D[("🗄️ SQL Server")]
    S --> D
    D --> A["⚙️ REST API<br/>FastAPI"]
    R --> A
    A -- "alarm, reasons and cards" --> P["📺 Dashboard<br/>Streamlit"]
    P -- "operator's decision" --> A
```

- **AUC is useless for choosing a model.** Every method, simple rules included, scores a ROC-AUC between 0.977 and 0.996. What counts are the operator's metrics: failures detected, false alarms per month and lead time.
- **Time-based split, never random.** With one reading every 10 seconds, a random split would put the same failure on both sides.
- **Two labels.** The CSV has no failure column. The label is built from the 4 maintenance reports published by UCI and from the 21 windows logged by the operator's expert (Davari et al., 2021), which form 16 episodes.
- **The logger freezes at times.** In nine stretches, about 170 hours, it repeats the same reading. They are detected and removed from the analysis and from the model.
- **For an alarm, the signals pick the card,** not a search engine. For a typed question, TF-IDF: of the four natural language techniques compared, it does best on the final test and is the only one that can explain why it picks each card.

## The phases

One notebook per phase, with the shared code in `src/`.

| Notebook | What |
|---|---|
| [01 · Exploratory analysis](notebooks/01_eda.ipynb) | The failure has a physical signature: the compressor stops cycling |
| [02 · Features](notebooks/02_features.ipynb) | The duty cycle, per continuous stretch of the log |
| [03 · Supervised model](notebooks/03_modelo_supervisado.ipynb) | Logistic regression, Random Forest and XGBoost, evaluated per failure |
| [04 · Isolation Forest](notebooks/04_isolation_forest.ipynb) | A detector without labels: it detects, but with too many false alarms |
| [05 · SHAP](notebooks/05_shap.ipynb) | What the model has learnt and why each alarm fires |
| [06 · Search](notebooks/06_rag.ipynb) | Four natural language techniques, tested on real alarms and 58 operator questions |
| [07 · Assistant](notebooks/07_asistente.ipynb) | The answer the operator sees |

## Stack

| | |
|---|---|
| **Data and models** | pandas, scikit-learn and XGBoost |
| **Explainability** | SHAP |
| **Natural language** | spaCy, TF-IDF, Word2Vec (gensim) and a zero-shot Transformer (transformers) |
| **Database** | SQL Server 2025 Express, or LocalDB |
| **API** | FastAPI |
| **Dashboard** | Streamlit and Plotly |

## Getting started

<details>
<summary>Local setup, with SQL Server</summary>
<br>

You need Python 3.11, SQL Server Express or LocalDB ([`sql/README.md`](sql/README.md)) and the [MetroPT-3 CSV](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset), at `../MetroPT3(AirCompressor).csv`.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python -m src.data.ingest_sql        # creates the database and loads the telemetry
python -m src.rag.to_sql             # loads the assistant's cards
python -m src.models.replay          # replays June and July 2020

python -m uvicorn api.main:app       # API at http://localhost:8000/docs
python -m streamlit run dashboard/app.py   # in another terminal: http://localhost:8501
```

What each part of the dashboard does and how to use it is in the [dashboard guide](docs/guia-dashboard.md), in Spanish.

</details>

## Structure

<details>
<summary>How the code is organised</summary>
<br>

```
src/
  data/         loading, labelling, features and loading into SQL Server
  models/       supervised, anomaly detection, per-failure evaluation and replay
  xai/          explainability with SHAP
  rag/          assistant: cards, text preprocessing, search and answer
  sistema.py    what the system knows at a given minute
notebooks/      one per phase
sql/            schema, master data and views
api/            FastAPI
dashboard/      Streamlit
docs/           dashboard guide, assistant cards and dataset documentation
```

</details>

<div align="center">
<sub>Master's thesis by <a href="https://github.com/XesusPatino">@XesusPatino</a> · Data: MetroPT-3 (UCI Machine Learning Repository)</sub>
</div>
