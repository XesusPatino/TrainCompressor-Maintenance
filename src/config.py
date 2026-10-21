"""
Configuración del proyecto:

Declaración de rutas, señales, ventanas de fallo, partición temporal y parámetros de la base de datos.
En vez de repetir las variables constantes, se propagan por los módulos.

Las descripciones de las señales son traducción directa de `docs/Data Description_Metro.pdf`.
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# RUTAS:
PROJECT_ROOT = Path(__file__).resolve().parents[1]      
DATA_DIR = PROJECT_ROOT.parent                     
DATA_CSV = DATA_DIR / "MetroPT3(AirCompressor).csv"

ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
MODELS_DIR = ARTIFACTS_DIR / "models"
SUPERVISED_MODEL_FILE = "supervisado_xgboost_v1.0.joblib"
FIGURES_DIR = ARTIFACTS_DIR / "figures"
DOCS_DIR = PROJECT_ROOT / "docs"

TIMESTAMP_COL = "timestamp"
TARGET_COL = "failure"
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# DICCIONARIO DE SEÑALES:
# Motor -> Compresor -> Separador ciclónico -> Torres secadoras -> Panel neumático -> Depósitos
SIGNAL_INFO = {
    "TP2": {
        "tipo": "analógica",
        "unidad": "bar",
        "subsistema": "Compresor",
        "descripcion": "Presión medida en el compresor.",
    },
    "TP3": {
        "tipo": "analógica",
        "unidad": "bar",
        "subsistema": "Panel neumático",
        "descripcion": "Presión generada en el panel neumático.",
    },
    "H1": {
        "tipo": "analógica",
        "unidad": "bar",
        "subsistema": "Separador ciclónico",
        "descripcion": "Presión generada por la caída de presión al descargar el filtro separador ciclónico."
    },
    "DV_pressure": {
        "tipo": "analógica",
        "unidad": "bar",
        "subsistema": "Torres secadoras",
        "descripcion": "Caída de presión al descargar los secadores de las torres. Una lectura de cero indica que el compresor trabaja EN CARGA."
    },
    "Reservoirs": {
        "tipo": "analógica",
        "unidad": "bar",
        "subsistema": "Depósitos",
        "descripcion": "Presión de los depósitos de aire, que están aguas abajo del panel neumático. Debería ser próxima a la del panel (TP3)."
    },
    "Motor_current": {
        "tipo": "analógica",
        "unidad": "A",
        "subsistema": "Motor",
        "descripcion": "Corriente de una fase del motor trifásico: ~0 A parado, ~4 A en vacío, ~7 A en carga y ~9 A en el arranque."
    },
    "Oil_temperature": {
        "tipo": "analógica",
        "unidad": "°C",
        "subsistema": "Compresor",
        "descripcion": "Temperatura del aceite del compresor.",
    },
    "COMP": {
        "tipo": "digital",
        "unidad": "0/1",
        "subsistema": "Compresor",
        "descripcion": "Válvula de admisión de aire. Activa cuando NO hay admisión, es decir, con el compresor parado o trabajando en vacío."
    },
    "DV_eletric": {
        "tipo": "digital",
        "unidad": "0/1",
        "subsistema": "Compresor",
        "descripcion": "Válvula de salida del compresor. Activa en carga; inactiva con el compresor parado o en vacío."
    },
    "Towers": {
        "tipo": "digital",
        "unidad": "0/1",
        "subsistema": "Torres secadoras",
        "descripcion": "Torre en servicio: 0 indica que seca la torre 1, y 1 que seca la torre 2. La otra torre drena entretanto la humedad extraída."
    },
    "MPG": {
        "tipo": "digital",
        "unidad": "0/1",
        "subsistema": "Compresor",
        "descripcion": "Arranca el compresor en carga abriendo la válvula de admisión cuando la presión de la unidad cae por debajo de 8,2 bar. Activa a su vez el sensor COMP."
    },
    "LPS": {
        "tipo": "digital",
        "unidad": "0/1",
        "subsistema": "Panel neumático",
        "descripcion": "Presostato de baja: se activa por debajo de 7 bar.",
    },
    "Pressure_switch": {
        "tipo": "digital",
        "unidad": "0/1",
        "subsistema": "Torres secadoras",
        "descripcion": "Detecta la descarga en las torres de secado de aire.",
    },
    "Oil_level": {
        "tipo": "digital",
        "unidad": "0/1",
        "subsistema": "Compresor",
        "descripcion": "Nivel de aceite. Activo cuando el aceite está POR DEBAJO del valor esperado."
    },
    "Caudal_impulses": {
        "tipo": "digital",
        "unidad": "0/1",
        "subsistema": "Depósitos",
        "descripcion": "Cuenta los impulsos generados por el caudal de aire que va de la unidad de producción a los depósitos."
    },
}

ANALOG_COLS = [c for c, i in SIGNAL_INFO.items() if i["tipo"] == "analógica"]
DIGITAL_COLS = [c for c, i in SIGNAL_INFO.items() if i["tipo"] == "digital"]
SENSOR_COLS = ANALOG_COLS + DIGITAL_COLS

# Circuito de aire, para agrupar señales en las figuras y dibujar el esquema del dashboard. 
# Sigue el esquema de la unidad de Davari et al. (DSAA 2021, fig. 4).
SUBSYSTEM_ORDER = [
    "Motor",
    "Compresor",
    "Separador ciclónico",
    "Torres secadoras",
    "Panel neumático",
    "Depósitos",
]
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# VENTANAS DE FALLO UCI:
# El dataset NO trae columna objetivo, viene aparte en un pdf de UCI.
FAILURE_WINDOWS = [
    ("2020-04-18 00:00", "2020-04-18 23:59", "air_leak"),
    ("2020-05-29 23:30", "2020-05-30 06:00", "air_leak"),
    ("2020-06-05 10:00", "2020-06-07 14:30", "air_leak"),
    ("2020-07-15 14:30", "2020-07-15 19:00", "air_leak"),
]
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# VENATANAS DE FALLO EXPERTO:
# Davari et al., DSAA 2021, Tabla II.
EXPERT_FAILURE_WINDOWS = [
    ("2020-04-12 11:50", "2020-04-12 23:30", "apu_failure", "alta"),    # 1
    ("2020-04-18 00:00", "2020-04-18 23:59", "apu_failure", "alta"),    # 2  = UCI #1
    ("2020-04-19 00:00", "2020-04-19 01:30", "apu_failure", "alta"),    # 3  = UCI #1
    ("2020-04-29 03:20", "2020-04-29 04:00", "apu_failure", "alta"),    # 4
    ("2020-04-29 22:00", "2020-04-29 22:20", "apu_failure", "alta"),    # 5
    ("2020-05-13 14:00", "2020-05-13 23:59", "apu_failure", "alta"),    # 6
    ("2020-05-18 05:00", "2020-05-18 05:30", "apu_failure", "alta"),    # 7
    ("2020-05-19 10:10", "2020-05-19 11:00", "apu_failure", "alta"),    # 8
    ("2020-05-19 22:10", "2020-05-19 23:59", "apu_failure", "alta"),    # 9
    ("2020-05-20 00:00", "2020-05-20 20:00", "apu_failure", "alta"),    # 10
    ("2020-05-23 09:50", "2020-05-23 10:10", "apu_failure", "alta"),    # 11
    ("2020-05-29 23:30", "2020-05-29 23:59", "apu_failure", "alta"),    # 12 = UCI #2
    ("2020-05-30 00:00", "2020-05-30 06:00", "apu_failure", "alta"),    # 13 = UCI #2
    ("2020-06-01 15:00", "2020-06-01 15:40", "apu_failure", "alta"),    # 14
    ("2020-06-03 10:00", "2020-06-03 11:00", "apu_failure", "alta"),    # 15
    ("2020-06-05 10:00", "2020-06-05 23:59", "apu_failure", "alta"),    # 16 = UCI #3
    ("2020-06-06 00:00", "2020-06-06 23:59", "apu_failure", "alta"),    # 17 = UCI #3
    ("2020-06-07 00:00", "2020-06-07 14:30", "apu_failure", "alta"),    # 18 = UCI #3
    ("2020-07-08 17:30", "2020-07-08 19:00", "apu_failure", "alta"),    # 19
    ("2020-07-15 14:30", "2020-07-15 19:00", "apu_failure", "media"),   # 20 = UCI #4
    ("2020-07-17 04:30", "2020-07-17 05:30", "apu_failure", "alta"),    # 21
]

# Periodo que cubre el informe del experto:
EXPERT_COVERAGE = ("2020-04-01", "2020-08-01")
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# ZONAS GRISES:
# Periodos con el compresor en carga casi permanente, que no son carga real del compresor (tramos congelados). 
# Por eso:
#   - Se EXCLUYEN del entrenamiento: sería entrenar con una etiqueta dudosa.
#   - En la evaluación, una alarma sobre ellos se cuenta aparte.
UNLABELED_ANOMALIES = [
    ("2020-04-20 05:51", "2020-04-21 01:16", "tramo congelado del registro, tras la intervención de UCI #1"),
    ("2020-06-22 15:40", "2020-06-25 05:34", "tramo congelado del registro, 62 horas"),
]
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# REFERENCIA DE MANTENIMIENTO:
# Momento en que se intervino el equipo tras cada incidencia, para poder medir la anticipación de la alarma.
MAINTENANCE_TIMES = [
    "2020-04-19 01:00",
    "2020-05-30 12:00",
    "2020-06-08 16:00",
    "2020-07-16 00:00",
]

# Requisito fijado por Metro do Porto: detectar la avería al menos dos horas antes de que el tren quede fuera de servicio.
REQUIRED_LEAD_HOURS = 2

# Política de alarma: cómo se pasa de la decisión de cada minuto a alarmas
# - Dos minutos sobre el umbral separados por 60 min o menos son la misma alarma.
# - Una alarma de menos de 15 min se descarta como ruido.
ALARM_MERGE_GAP_MINUTES = 60
ALARM_MIN_DURATION_MINUTES = 15
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# MUESTREO Y TRAMOS CONGELADOS:
# El fichero distribuido está diezmado 10:1.
SAMPLING_SECONDS = 10

# Tramo congelado: 30 lecturas seguidas o más (5 min) con las siete analógicas idénticas a la anterior. 
# El registro repite el mismo dato; es un fallo de los datos, no del compresor, y se quita antes de calcular las variables.
FROZEN_MIN_READINGS = 30
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# PARTICIÓN TEMPORAL:
# UCI sugiere entrenar con el primer mes y evaluar con el resto, pero febrero no tiene anomalías así que
# no nos vale para enrenar el modelo supervisado. Vamos a dividir de forma que queden dos incidencias de 
# UCI a cada lado: #1 (18 abr) y #2 (29 may) para entrenar, #3 (5-7 jun) y #4 (15 jul) para evaluar. 
# Con la etiqueta del experto (EXPERT_FAILURE_WINDOWS) el mismo corte deja 10 episodios para entrenar 
# (abril-mayo, todos de firma A) y 6 para evaluar (junio-julio: 3 de firma A y 3 de firma B). Es la 
# partición que usa el modelo supervisado.
SUPERVISED_SPLIT_DATE = "2020-06-01"
ANOMALY_TRAIN_END = "2020-03-01"

RANDOM_SEED = 42
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# BASE DE DATOS (SQL Server):
DB_SERVER = os.environ.get("TFM_DB_SERVER", r"localhost\SQLEXPRESS")
DB_DRIVER = os.environ.get("TFM_DB_DRIVER", "ODBC Driver 18 for SQL Server")
DB_NAME = "TFM_MetroPT"
SQL_DIR = PROJECT_ROOT / "sql"
EQUIPO_CODIGO = "APU-METRO-01" 
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# API y DASHBOARD:
# Solo va a funcionar el local donde está la base de datos claro.
API_URL = os.environ.get("TFM_API_URL", "http://127.0.0.1:8000")
# ---------------------------------------------------------------------------