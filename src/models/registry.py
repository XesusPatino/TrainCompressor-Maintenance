"""Registro de modelos: guardado y carga con los metadatos de la tabla `Modelos`.

Un modelo sin su umbral, su lista de variables, su corte temporal y su
etiqueta no es reproducible, y una predicción que no se puede reconstruir no
sirve en mantenimiento. Por eso todo viaja en el mismo fichero `.joblib`,
con los mismos campos que la tabla `Modelos` del esquema SQL
(`sql/01_schema.sql`), de modo que dar de alta un modelo en la base de datos
sea copiar su diccionario de metadatos.

Lo usan el modelo supervisado (`supervised.py`) y el detector de anomalías
(`anomaly.py`), y lo usará la API para cargar cualquiera de los dos sin
saber de qué tipo es.
"""

from __future__ import annotations

from datetime import datetime

import joblib

from src.config import (
    ALARM_MERGE_GAP_MINUTES,
    ALARM_MIN_DURATION_MINUTES,
    MODELS_DIR,
)

# Valores admitidos por la restricción CK_Modelos_tipo del esquema SQL.
TIPOS_MODELO = {"supervisado", "anomalia"}


def save_model(model, *, nombre: str, tipo_modelo: str, algoritmo: str,
               threshold: float, features: list, metricas: dict,
               split_fecha_corte: str, etiqueta: str,
               periodo_entrenamiento: list, version: str = "1.0",
               extra: dict | None = None):
    """Guarda un modelo con sus metadatos en `artifacts/models/`.

    Args:
        model: estimador entrenado.
        nombre: nombre legible (columna `nombre` de `Modelos`).
        tipo_modelo: "supervisado" o "anomalia".
        algoritmo: nombre del algoritmo; también da nombre al fichero.
        threshold: umbral de decisión con el que se evaluó.
        features: variables de entrada, en el orden en que las espera.
        metricas: métricas de evaluación (columna JSON `metricas`).
        split_fecha_corte: fin del periodo de entrenamiento.
        etiqueta: etiqueta usada al entrenar, o "ninguna".
        periodo_entrenamiento: [inicio, fin) del entrenamiento.
        version: versión del modelo.
        extra: metadatos propios del tipo de modelo.

    Returns:
        Ruta del `.joblib` generado.
    """
    if tipo_modelo not in TIPOS_MODELO:
        raise ValueError(f"tipo_modelo debe ser uno de {TIPOS_MODELO}")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    slug = algoritmo.lower().replace(" ", "_")
    ruta = MODELS_DIR / f"{tipo_modelo}_{slug}_v{version}.joblib"

    metadatos = {
        "nombre": nombre,
        "version": version,
        "tipo_modelo": tipo_modelo,
        "algoritmo": algoritmo,
        "fecha_entrenamiento": datetime.now().isoformat(timespec="seconds"),
        "split_tipo": "temporal",
        "split_fecha_corte": split_fecha_corte,
        "etiqueta": etiqueta,
        "periodo_entrenamiento": periodo_entrenamiento,
        "politica_alarma": {
            "merge_gap_minutes": ALARM_MERGE_GAP_MINUTES,
            "min_duration_minutes": ALARM_MIN_DURATION_MINUTES,
        },
        "metricas": metricas,
    }
    if extra:
        metadatos.update(extra)

    joblib.dump(
        {"modelo": model, "umbral": threshold, "variables": features,
         "metadatos": metadatos},
        ruta,
    )
    return ruta


def load_model(ruta) -> dict:
    """Carga un modelo guardado con `save_model`.

    Returns:
        Diccionario con `modelo`, `umbral`, `variables` y `metadatos`.
    """
    return joblib.load(ruta)
