"""Modelo supervisado binario: avería / operación normal.

Diseño fijado ANTES de mirar el conjunto de evaluación (ver CLAUDE.md y
`notebooks/03_eda_incidencias.ipynb`):

- **Etiqueta de entrenamiento:** la del informe del experto (DSAA 2021), con
  10 episodios en el periodo de entrenamiento frente a los 2 de UCI.
- **Entrenamiento: abril-mayo.** Es lo que cubre el informe del experto antes
  del corte. Febrero y marzo quedan fuera: sin informe, sus días sospechosos
  entrarían como "normales" sin serlo.
- **Evaluación: junio-julio**, con partición temporal estricta
  (`SUPERVISED_SPLIT_DATE`). Nunca aleatoria.
- **Zonas grises** (`UNLABELED_ANOMALIES`): fuera del entrenamiento; en la
  evaluación, sus alarmas se cuentan aparte.
- **Umbral de decisión** elegido por validación cruzada por bloques
  temporales dentro del entrenamiento, maximizando el F1 por episodio. El
  0,5 por defecto no tiene ningún significado con un 6 % de positivos.
- **Modelo elegido** por su F1 en esa validación, no en la evaluación. En la
  evaluación se reportan los tres.

La métrica principal es la evaluación por episodio de
`src/models/evaluation.py`. Las métricas por muestra se calculan, pero son
secundarias: están saturadas (ver `02_features.ipynb`).
"""

from __future__ import annotations

from datetime import datetime

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.config import (
    ALARM_MERGE_GAP_MINUTES,
    ALARM_MIN_DURATION_MINUTES,
    EXPERT_COVERAGE,
    EXPERT_FAILURE_WINDOWS,
    FAILURE_WINDOWS,
    MODELS_DIR,
    RANDOM_SEED,
    SUPERVISED_SPLIT_DATE,
    TARGET_COL,
    TIMESTAMP_COL,
    UNLABELED_ANOMALIES,
)
from src.data.features import build_feature_table, feature_columns
from src.data.loader import label_failures, load_data, merge_contiguous_windows
from src.models.evaluation import evaluate_episodes, mask_to_episodes

# Etiqueta de UCI, guardada junto a la del experto para evaluar contra ambas.
# Empieza por "failure", así que `feature_columns()` nunca la usará como
# variable de entrada.
UCI_COL = "failure_uci"

# Umbral de `DV_pressure` (bar, mediana con el compresor en carga) que separa
# la firma A de la B (`notebooks/03_eda_incidencias.ipynb`, sección 5).
SIGNATURE_DV_PRESSURE = 0.5

# Rejilla de umbrales de probabilidad para la validación cruzada.
THRESHOLD_GRID = np.round(np.arange(0.05, 0.96, 0.05), 2)


# ---------------------------------------------------------------------------
# Datos
# ---------------------------------------------------------------------------
def in_windows(timestamps: pd.Series, windows) -> np.ndarray:
    """Marca los instantes que caen dentro de alguna ventana (inicio, fin, ...)."""
    ts = pd.Series(pd.DatetimeIndex(timestamps))
    mascara = np.zeros(len(ts), dtype=bool)
    for inicio, fin, *_ in windows:
        mascara |= ((ts >= pd.Timestamp(inicio)) & (ts <= pd.Timestamp(fin))).to_numpy()
    return mascara


def build_dataset() -> pd.DataFrame:
    """Tabla de variables a un minuto con las dos etiquetas.

    `failure` es la etiqueta del experto (21 ventanas); `failure_uci`, la de
    UCI (4 averías). Las variables se construyen igual que en
    `02_features.ipynb`, con `build_feature_table()`.

    Returns:
        Tabla de variables con `failure` y `failure_uci`.
    """
    tabla = build_feature_table(label_failures(load_data(), EXPERT_FAILURE_WINDOWS))
    tabla[UCI_COL] = in_windows(tabla[TIMESTAMP_COL], FAILURE_WINDOWS).astype(int)
    return tabla


def model_features(tabla: pd.DataFrame, exclude=()) -> list:
    """Variables de entrada, con la opción de quitar algunas para una ablación."""
    return [c for c in feature_columns(tabla) if c not in set(exclude)]


def temporal_split(tabla: pd.DataFrame):
    """Partición temporal: abril-mayo para entrenar, junio-julio para evaluar.

    Las zonas grises se quitan del entrenamiento, pero se conservan en la
    evaluación para contar sus alarmas aparte.

    Returns:
        (entrenamiento, evaluación), cada uno con el índice reiniciado.
    """
    inicio, fin = (pd.Timestamp(t) for t in EXPERT_COVERAGE)
    corte = pd.Timestamp(SUPERVISED_SPLIT_DATE)
    ts = tabla[TIMESTAMP_COL]
    gris = in_windows(ts, UNLABELED_ANOMALIES)

    train = tabla[(ts >= inicio) & (ts < corte) & ~gris]
    test = tabla[(ts >= corte) & (ts < fin)]
    return train.reset_index(drop=True), test.reset_index(drop=True)


def expert_episodes(start=None, end=None) -> list:
    """Episodios del experto (ventanas unidas) que caen dentro de un periodo."""
    episodios = [(a, b) for a, b, _ in merge_contiguous_windows(EXPERT_FAILURE_WINDOWS)]
    start = pd.Timestamp(start) if start is not None else pd.Timestamp.min
    end = pd.Timestamp(end) if end is not None else pd.Timestamp.max
    return [(a, b) for a, b in episodios if a >= start and a < end]


def uci_episodes(start=None, end=None) -> list:
    """Averías de UCI que caen dentro de un periodo, con su índice (0-3)."""
    start = pd.Timestamp(start) if start is not None else pd.Timestamp.min
    end = pd.Timestamp(end) if end is not None else pd.Timestamp.max
    return [
        (i, pd.Timestamp(a), pd.Timestamp(b))
        for i, (a, b, _) in enumerate(FAILURE_WINDOWS)
        if start <= pd.Timestamp(a) < end
    ]


def episode_signature(tabla: pd.DataFrame, episodes: list) -> list:
    """Firma A o B de cada episodio, con la regla de `03_eda_incidencias`.

    A: `DV_pressure` alta con el compresor en carga (aire escapando por la
    descarga de las torres). B: `DV_pressure` normal (pérdida aguas abajo).

    Un episodio sin minutos en carga dentro de la tabla se marca como
    "sin datos" y no como B. Antes caía en B por defecto (`NaN > 0,5` es
    falso), y eso habría ocultado justo el tipo de error que corrigió
    `MAX_MIN_PERIODS`: un episodio borrado de la tabla habría seguido
    contando en el recall de la firma B como si se hubiera evaluado.
    """
    firmas = []
    for a, b in episodes:
        x = tabla[(tabla[TIMESTAMP_COL] >= a) & (tabla[TIMESTAMP_COL] <= b)]
        en_carga = x[x["DV_eletric"] > 0.5]
        if en_carga.empty:
            firmas.append("sin datos")
            continue
        mediana = en_carga["DV_pressure"].median()
        firmas.append("A" if mediana > SIGNATURE_DV_PRESSURE else "B")
    return firmas


# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------
def make_models(pos_weight: float) -> dict:
    """Los tres algoritmos a comparar, con hiperparámetros fijos.

    No se hace búsqueda de hiperparámetros: con 10 episodios de
    entrenamiento, ajustarlos sería ajustar a esos 10 episodios. Se eligen
    valores conservadores y se regulariza en los tres. El desbalance (6 % de
    positivos) se compensa con pesos de clase, no con remuestreo: el
    remuestreo sintético inventaría minutos de avería que nunca existieron.

    Args:
        pos_weight: cociente negativos/positivos del entrenamiento, para XGBoost.

    Returns:
        Diccionario {nombre: estimador sin entrenar}.
    """
    from xgboost import XGBClassifier  # import diferido: dependencia pesada

    return {
        "Regresión logística": make_pipeline(
            StandardScaler(),
            LogisticRegression(C=0.1, class_weight="balanced", max_iter=5000,
                               random_state=RANDOM_SEED),
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=300, min_samples_leaf=20, max_features="sqrt",
            class_weight="balanced_subsample", n_jobs=-1, random_state=RANDOM_SEED,
        ),
        "XGBoost": XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.05, subsample=0.8,
            colsample_bytree=0.8, min_child_weight=5, scale_pos_weight=pos_weight,
            eval_metric="logloss", n_jobs=-1, random_state=RANDOM_SEED,
        ),
    }


def temporal_blocks(timestamps: pd.Series, n_blocks: int = 4,
                    embargo_hours: int = 24) -> list:
    """Particiones de validación cruzada por bloques temporales contiguos.

    Cada bloque se valida con un modelo entrenado en los demás, dejando un
    embargo a ambos lados: las variables usan ventanas de hasta 6 horas, y
    sin ese margen el entrenamiento vería minutos pegados a los validados.

    Con abril-mayo y cuatro bloques de unas dos semanas, cada bloque contiene
    al menos un episodio del experto.

    Args:
        timestamps: marcas temporales del entrenamiento.
        n_blocks: número de bloques.
        embargo_hours: margen excluido a cada lado del bloque de validación.

    Returns:
        Lista de (índices de entrenamiento, índices de validación).
    """
    ts = pd.Series(pd.DatetimeIndex(timestamps))
    bordes = pd.date_range(ts.min(), ts.max(), periods=n_blocks + 1)
    embargo = pd.Timedelta(hours=embargo_hours)
    folds = []
    for k, (a, b) in enumerate(zip(bordes[:-1], bordes[1:])):
        ultimo = k == n_blocks - 1
        val = (ts >= a) & ((ts <= b) if ultimo else (ts < b))
        entreno = (ts < a - embargo) | (ts > b + embargo)
        folds.append((np.flatnonzero(entreno), np.flatnonzero(val)))
    return folds


def oof_probabilities(model, X: pd.DataFrame, y: pd.Series, folds: list) -> np.ndarray:
    """Probabilidades fuera de muestra: cada minuto, predicho por un modelo
    que no lo vio al entrenar."""
    proba = np.full(len(X), np.nan)
    for entreno, val in folds:
        m = clone(model).fit(X.iloc[entreno], y.iloc[entreno])
        proba[val] = m.predict_proba(X.iloc[val])[:, 1]
    return proba


def to_alarms(timestamps, proba, threshold: float) -> list:
    """Convierte probabilidades en episodios de alarma con la política común."""
    return mask_to_episodes(
        timestamps, np.asarray(proba) >= threshold,
        merge_gap_minutes=ALARM_MERGE_GAP_MINUTES,
        min_duration_minutes=ALARM_MIN_DURATION_MINUTES,
    )


def threshold_curve(timestamps, proba, observed: list, grid=THRESHOLD_GRID) -> pd.DataFrame:
    """F1, recall y precisión por episodio para cada umbral de la rejilla."""
    filas = []
    for umbral in grid:
        met = evaluate_episodes(to_alarms(timestamps, proba, umbral), observed)
        filas.append({"umbral": umbral, "f1": met["f1"], "recall": met["recall"],
                      "precision": met["precision"], "alarmas": met["n_alarmas"]})
    return pd.DataFrame(filas)


def choose_threshold(curva: pd.DataFrame) -> float:
    """Umbral con mejor F1 por episodio. En caso de empate, el más alto:
    a igual acierto, menos alarmas."""
    mejor = curva["f1"].max()
    return float(curva.loc[curva["f1"] == mejor, "umbral"].max())


# ---------------------------------------------------------------------------
# Evaluación
# ---------------------------------------------------------------------------
def _solapa(x, y) -> bool:
    return x[0] <= y[1] and y[0] <= x[1]


def classify_alarms(alarms: list, observed: list, gray=UNLABELED_ANOMALIES) -> dict:
    """Separa las alarmas en aciertos, falsas y alarmas sobre zonas grises."""
    grises = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b, *_ in gray]
    aciertos, en_gris, falsas = [], [], []
    for p in alarms:
        if any(_solapa(p, o) for o in observed):
            aciertos.append(p)
        elif any(_solapa(p, g) for g in grises):
            en_gris.append(p)
        else:
            falsas.append(p)
    return {"aciertos": aciertos, "zona_gris": en_gris, "falsas": falsas}


def evaluate_test(test: pd.DataFrame, proba, threshold: float) -> dict:
    """Evaluación completa sobre junio-julio contra las dos etiquetas.

    Returns:
        Diccionario con las métricas por episodio (experto y UCI), el recall
        por firma, las falsas alarmas al mes con y sin zonas grises, y las
        métricas por muestra.
    """
    ts = test[TIMESTAMP_COL]
    inicio, fin = ts.min(), ts.max()
    meses = (fin - inicio).total_seconds() / 86400 / 30

    alarmas = to_alarms(ts, proba, threshold)
    experto = expert_episodes(inicio, fin)
    firmas = episode_signature(test, experto)
    uci = [(a, b) for _, a, b in uci_episodes(inicio, fin)]

    met_exp = evaluate_episodes(alarmas, experto)
    met_uci = evaluate_episodes(alarmas, uci)
    clases = classify_alarms(alarmas, experto)

    detectados = [any(_solapa(p, e) for p in alarmas) for e in experto]
    por_firma = {
        f: f"{sum(d for d, g in zip(detectados, firmas) if g == f)}/{firmas.count(f)}"
        for f in sorted(set(firmas))
    }

    return {
        "umbral": threshold,
        "alarmas": alarmas,
        "detectados": detectados,
        "firmas": firmas,
        "experto": met_exp,
        "uci": met_uci,
        "por_firma": por_firma,
        "falsas": len(clases["falsas"]),
        "zona_gris": len(clases["zona_gris"]),
        "falsas_mes": len(clases["falsas"]) / meses,
        "falsas_mes_con_gris": (len(clases["falsas"]) + len(clases["zona_gris"])) / meses,
        "precision_sin_gris": (met_exp["TP"] / (met_exp["TP"] + len(clases["falsas"]))
                               if met_exp["TP"] + len(clases["falsas"]) else np.nan),
        "roc_auc": roc_auc_score(test[TARGET_COL], proba),
        "pr_auc": average_precision_score(test[TARGET_COL], proba),
        "clases": clases,
    }


def summary_row(nombre: str, r: dict) -> dict:
    """Fila de la tabla comparativa a partir de `evaluate_test`."""
    e = r["experto"]
    return {
        "Modelo": nombre,
        "Umbral": r["umbral"],
        "Experto": f"{e['TP']}/{e['TP'] + e['FN']}",
        "Firma A": r["por_firma"].get("A", "—"),
        "Firma B": r["por_firma"].get("B", "—"),
        "UCI": f"{r['uci']['TP']}/{r['uci']['TP'] + r['uci']['FN']}",
        "Falsas": r["falsas"],
        "En zona gris": r["zona_gris"],
        "Falsas/mes": round(r["falsas_mes"], 2),
        "Precisión": round(r["precision_sin_gris"], 2),
        "F1 episodio": round(2 * r["precision_sin_gris"] * e["recall"]
                             / (r["precision_sin_gris"] + e["recall"]), 2)
                       if r["precision_sin_gris"] and e["recall"] else 0.0,
        "ROC-AUC (muestra)": round(r["roc_auc"], 3),
        "PR-AUC (muestra)": round(r["pr_auc"], 3),
    }


def run_comparison(tabla: pd.DataFrame, exclude=()) -> dict:
    """Pipeline completo para los tres modelos: validación cruzada, umbral,
    entrenamiento final y evaluación en junio-julio.

    Se usa igual para el experimento principal, para las ablaciones
    (`exclude`) y para comparar versiones de la tabla de variables, de modo
    que ninguna comparación se haga con un procedimiento distinto.

    Args:
        tabla: tabla de `build_dataset()`.
        exclude: variables a retirar (ablación).

    Returns:
        Diccionario con la tabla de validación cruzada, las curvas de umbral,
        las probabilidades fuera de muestra, los resultados en evaluación y
        los modelos entrenados.
    """
    train, test = temporal_split(tabla)
    feats = model_features(tabla, exclude)
    X, y, ts = train[feats], train[TARGET_COL], train[TIMESTAMP_COL]
    folds = temporal_blocks(ts)
    observados = expert_episodes(ts.min(), ts.max())
    pos_weight = float((y == 0).sum() / (y == 1).sum())

    cv, curvas, oof, resultados, modelos = [], {}, {}, {}, {}
    for nombre, estimador in make_models(pos_weight).items():
        p = oof_probabilities(estimador, X, y, folds)
        curva = threshold_curve(ts, p, observados)
        umbral = choose_threshold(curva)
        alarmas = to_alarms(ts, p, umbral)
        met = evaluate_episodes(alarmas, observados)
        meseta = curva.loc[curva["f1"] == curva["f1"].max(), "umbral"]
        cv.append({
            "Modelo": nombre,
            "Umbral": umbral,
            "F1 episodio": round(met["f1"], 3),
            "Detectados": f"{met['TP']}/{met['TP'] + met['FN']}",
            "Falsas": met["FP"],
            "PR-AUC fuera de muestra": round(average_precision_score(y, p), 4),
            "Umbrales con F1 máximo": len(meseta),
            "Umbral en el borde": bool(umbral in (THRESHOLD_GRID.min(), THRESHOLD_GRID.max())),
            "No detecta": ", ".join(
                f"{a:%d/%m} ({int((b - a).total_seconds() / 60)} min)"
                for a, b in observados if not any(_solapa(x, (a, b)) for x in alarmas)
            ) or "—",
        })
        modelo = clone(estimador).fit(X, y)
        resultados[nombre] = evaluate_test(test, modelo.predict_proba(test[feats])[:, 1], umbral)
        curvas[nombre], oof[nombre], modelos[nombre] = curva, p, modelo

    return {
        "cv": pd.DataFrame(cv).set_index("Modelo"),
        "curvas": curvas,
        "oof": oof,
        "resultados": resultados,
        "modelos": modelos,
        "variables": feats,
        "train": train,
        "test": test,
    }


def evaluate_rules(test: pd.DataFrame) -> dict:
    """Las dos reglas de la línea base, evaluadas igual que los modelos.

    Se expresan como una "probabilidad" con umbral 0,5 para reutilizar
    `evaluate_test`: `pct_carga_60min >= 50` equivale a `pct/100 >= 0,5`, y
    `racha_carga >= 60` a `racha/120 >= 0,5`. Al ser monótonas, las métricas
    por muestra también son las de la variable original.
    """
    return {
        "Regla pct_carga_60min >= 50": evaluate_test(test, test["pct_carga_60min"] / 100, 0.5),
        "Regla racha_carga >= 60": evaluate_test(test, test["racha_carga"] / 120, 0.5),
    }


# ---------------------------------------------------------------------------
# Serialización
# ---------------------------------------------------------------------------
def save_model(model, nombre: str, algoritmo: str, threshold: float,
               features: list, metricas: dict, version: str = "1.0"):
    """Guarda el modelo con los metadatos de la tabla `Modelos` del esquema SQL.

    Un modelo sin su umbral, su lista de variables, su corte temporal y su
    etiqueta no es reproducible. Todo viaja en el mismo fichero.

    Returns:
        Ruta del `.joblib` generado.
    """
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    slug = algoritmo.lower().replace(" ", "_")
    ruta = MODELS_DIR / f"supervisado_{slug}_v{version}.joblib"
    joblib.dump(
        {
            "modelo": model,
            "umbral": threshold,
            "variables": features,
            "metadatos": {
                "nombre": nombre,
                "version": version,
                "tipo_modelo": "supervisado",
                "algoritmo": algoritmo,
                "fecha_entrenamiento": datetime.now().isoformat(timespec="seconds"),
                "split_tipo": "temporal",
                "split_fecha_corte": SUPERVISED_SPLIT_DATE,
                "etiqueta": "informe_experto (DSAA 2021)",
                "periodo_entrenamiento": [EXPERT_COVERAGE[0], SUPERVISED_SPLIT_DATE],
                "politica_alarma": {
                    "merge_gap_minutes": ALARM_MERGE_GAP_MINUTES,
                    "min_duration_minutes": ALARM_MIN_DURATION_MINUTES,
                },
                "metricas": metricas,
            },
        },
        ruta,
    )
    return ruta
