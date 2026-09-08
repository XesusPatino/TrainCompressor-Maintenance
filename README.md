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
| Prescriptiva | redacta la recomendación de mantenimiento | RAG (embeddings + LLM acotado) |

Todo ello expuesto por una API REST y consumido desde un dashboard, con las predicciones persistidas en SQL Server para trazabilidad y auditoría.

## Estado del proyecto

| Módulo | Estado |
|---|---|
| EDA y caracterización del dataset | **completado** — `notebooks/01_eda.ipynb` |
| Esquema SQL Server | pendiente |
| Modelo supervisado binario (comparativa de algoritmos) | pendiente |
| Isolation Forest (detección de anomalías) | pendiente |
| SHAP sobre ambos modelos | pendiente |
| Asistente RAG prescriptivo | pendiente |
| API REST (FastAPI) | pendiente |
| Dashboard (Streamlit) | pendiente |

## El dataset

[MetroPT-3](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset) (UCI ML Repository, ID 791): telemetría del compresor de un tren en explotación en Oporto.

| | |
|---|---|
| Volumen | 1.516.948 filas × 15 señales (7 analógicas + 8 digitales) |
| Rango | 2020-02-01 → 2020-09-01 |
| Muestreo | 10 s (0,1 Hz) — verificado sobre los timestamps; la ficha de UCI se contradice al respecto |
| Cobertura | ~176 días de datos sobre 213 de calendario (331 huecos de más de un minuto) |
| Calidad | sin valores nulos; señales digitales binarias limpias |
| Etiqueta | **no viene en el CSV**: se construye cruzando los partes de mantenimiento (4 incidencias, todas fuga de aire) → 1,97 % de clase positiva |

El CSV pesa 218 MB y **no está versionado**: vive en la carpeta padre (`10_TFM/`). `src/config.py` resuelve la ruta, así que no hace falta tocar código para reubicarlo.

## Decisiones metodológicas

- **Split temporal, nunca aleatorio.** Con una muestra cada 10 s, un split aleatorio deja instantes contiguos de la misma incidencia a ambos lados del corte: el modelo memoriza vecinos temporales en lugar de aprender el fallo, y las métricas se disparan a valores irreales.
- **Nunca *accuracy* como métrica principal.** Con un 1,97 % de positivos, predecir siempre "normal" acierta el 98 % sin detectar una sola fuga. Se evalúa con ROC-AUC, F1 por clase y matriz de confusión.
- **Clasificación binaria.** Solo hay un modo de fallo documentado.
- **Features derivadas por tramo continuo**, respetando los huecos del registro.
- **El LLM del módulo RAG es intercambiable** (OpenAI / Ollama local) y se limita a redactar lo ya recuperado de la base de conocimiento: no inventa recomendaciones. En mantenimiento industrial, una alucinación no es un error inocuo.

## Estructura

```
TFM_IA/
├── src/
│   ├── config.py        rutas, señales y ventanas de fallo (fuente única de verdad)
│   ├── data/            carga, etiquetado, continuidad temporal, features
│   ├── models/          entrenamiento y evaluación
│   ├── xai/             explicabilidad (SHAP)
│   └── rag/             recuperación semántica y generación acotada
├── notebooks/           análisis y experimentación
├── sql/                 esquema de SQL Server
├── api/                 FastAPI: /predict, /explain, /prescribe
├── dashboard/           Streamlit
├── artifacts/           modelos y figuras generados (no versionado)
└── docs/                documentación del dataset, anteproyecto y plantillas
```

## Puesta en marcha

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
jupyter lab notebooks/01_eda.ipynb
```

Requiere Python 3.11. Las dependencias de los módulos aún no abordados (RAG, API, dashboard) están declaradas y comentadas en `requirements.txt`: se descomentan al llegar a cada fase para no arrastrar instalaciones pesadas antes de tiempo.

El dataset debe estar en `../MetroPT3(AirCompressor).csv` respecto a esta carpeta. Se descarga del [repositorio de UCI](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset).
