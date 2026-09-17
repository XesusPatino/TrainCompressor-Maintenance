"""Configuración central del proyecto.

Único lugar donde se declaran rutas, señales y ventanas de fallo. Cualquier
notebook o módulo importa de aquí en lugar de repetir constantes: si cambia
la ubicación del dataset o se corrige una descripción, se toca un solo
fichero y el cambio se propaga al EDA, al modelado, al esquema SQL y al
dashboard.

Las descripciones de las señales son traducción fiel de
`docs/Data Description_Metro.pdf`, fuente de verdad del dataset.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
# El dataset (218 MB) vive fuera del repositorio, en la carpeta padre, para
# no versionar ficheros grandes en git.
PROJECT_ROOT = Path(__file__).resolve().parents[1]      # .../TFM_IA
DATA_DIR = PROJECT_ROOT.parent                          # .../10_TFM
DATA_CSV = DATA_DIR / "MetroPT3(AirCompressor).csv"

ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
MODELS_DIR = ARTIFACTS_DIR / "models"
FIGURES_DIR = ARTIFACTS_DIR / "figures"
DOCS_DIR = PROJECT_ROOT / "docs"

TIMESTAMP_COL = "timestamp"
TARGET_COL = "failure"

# ---------------------------------------------------------------------------
# Diccionario de señales
# ---------------------------------------------------------------------------
# Ortografía verificada contra el CSV real. Ojo: "DV_eletric" va sin la "c"
# en el dataset original y se respeta tal cual para no romper la trazabilidad
# con la fuente.
#
# El campo `subsistema` sitúa cada sensor en el circuito de aire, de la
# aspiración a los depósitos:
#   Motor -> Compresor -> Separador ciclónico -> Torres secadoras
#         -> Depósitos -> Panel neumático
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
        "descripcion": (
            "Presión generada por la caída de presión al descargar el filtro "
            "separador ciclónico."
        ),
    },
    "DV_pressure": {
        "tipo": "analógica",
        "unidad": "bar",
        "subsistema": "Torres secadoras",
        "descripcion": (
            "Caída de presión al descargar los secadores de las torres. Una "
            "lectura de cero indica que el compresor trabaja EN CARGA."
        ),
    },
    "Reservoirs": {
        "tipo": "analógica",
        "unidad": "bar",
        "subsistema": "Depósitos",
        "descripcion": (
            "Presión aguas abajo de los depósitos. Debería ser próxima a la "
            "del panel neumático (TP3)."
        ),
    },
    "Motor_current": {
        "tipo": "analógica",
        "unidad": "A",
        "subsistema": "Motor",
        "descripcion": (
            "Corriente de una fase del motor trifásico: ~0 A parado, ~4 A en "
            "vacío, ~7 A en carga y ~9 A en el arranque."
        ),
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
        "descripcion": (
            "Válvula de admisión de aire. Activa cuando NO hay admisión, es "
            "decir, con el compresor parado o trabajando en vacío."
        ),
    },
    "DV_eletric": {
        "tipo": "digital",
        "unidad": "0/1",
        "subsistema": "Compresor",
        "descripcion": (
            "Válvula de salida del compresor. Activa en carga; inactiva con "
            "el compresor parado o en vacío."
        ),
    },
    "Towers": {
        "tipo": "digital",
        "unidad": "0/1",
        "subsistema": "Torres secadoras",
        "descripcion": (
            "Torre en servicio: 0 indica que seca la torre 1, y 1 que seca la "
            "torre 2. La otra torre drena entretanto la humedad extraída."
        ),
    },
    "MPG": {
        "tipo": "digital",
        "unidad": "0/1",
        "subsistema": "Compresor",
        "descripcion": (
            "Arranca el compresor en carga abriendo la válvula de admisión "
            "cuando la presión de la unidad cae por debajo de 8,2 bar. Activa "
            "a su vez el sensor COMP."
        ),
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
        "descripcion": (
            "Nivel de aceite. Activo cuando el aceite está POR DEBAJO del "
            "valor esperado."
        ),
    },
    "Caudal_impulses": {
        "tipo": "digital",
        "unidad": "0/1",
        "subsistema": "Depósitos",
        "descripcion": (
            "Cuenta los impulsos generados por el caudal de aire que va de la "
            "unidad de producción a los depósitos."
        ),
    },
}

ANALOG_COLS = [c for c, i in SIGNAL_INFO.items() if i["tipo"] == "analógica"]
DIGITAL_COLS = [c for c, i in SIGNAL_INFO.items() if i["tipo"] == "digital"]
SENSOR_COLS = ANALOG_COLS + DIGITAL_COLS

# Orden físico del circuito de aire, para agrupar señales en las figuras.
SUBSYSTEM_ORDER = [
    "Motor",
    "Compresor",
    "Separador ciclónico",
    "Torres secadoras",
    "Depósitos",
    "Panel neumático",
]

# ---------------------------------------------------------------------------
# Ventanas de fallo
# ---------------------------------------------------------------------------
# El dataset NO trae columna objetivo: UCI lo publica sin etiquetar y aporta
# aparte los partes de mantenimiento. Las cuatro incidencias son del mismo
# tipo (fuga de aire, severidad alta), por lo que el problema es binario.
FAILURE_WINDOWS = [
    ("2020-04-18 00:00", "2020-04-18 23:59", "air_leak"),
    ("2020-05-29 23:30", "2020-05-30 06:00", "air_leak"),
    ("2020-06-05 10:00", "2020-06-07 14:30", "air_leak"),
    ("2020-07-15 14:30", "2020-07-15 19:00", "air_leak"),
]

# ---------------------------------------------------------------------------
# Referencia operativa
# ---------------------------------------------------------------------------
# Momento en que se intervino el equipo tras cada incidencia, en el mismo
# orden que FAILURE_WINDOWS (Davari et al., SAC '24, Tabla 1). Es la
# referencia para medir la antelación: lo que importa no es avisar antes de
# que empiece la fuga, sino a tiempo de retirar el tren sin romper el
# servicio.
#
# Ojo: el PDF de UCI transcribe la segunda como "30 Apr", que es una errata
# por 30 de mayo.
MAINTENANCE_TIMES = [
    "2020-04-19 01:00",
    "2020-05-30 12:00",
    "2020-06-08 16:00",
    "2020-07-16 00:00",
]

# Requisito fijado por Metro do Porto: detectar la avería al menos dos horas
# antes de que el tren quede fuera de servicio, para poder retirarlo de la
# vía con seguridad (Veloso et al., Scientific Data 9:764, 2022).
REQUIRED_LEAD_HOURS = 2

# ---------------------------------------------------------------------------
# Muestreo
# ---------------------------------------------------------------------------
# La documentación declara 15.169.480 puntos adquiridos a 1 Hz, pero el CSV
# publicado contiene 1.516.948 filas: exactamente la décima parte. El fichero
# distribuido está diezmado 10:1 respecto a la adquisición original.
# Verificado sobre los timestamps: la mediana entre muestras es de 10 s.
SAMPLING_SECONDS = 10

# ---------------------------------------------------------------------------
# Partición temporal (propuesta; se valida en el módulo de modelado)
# ---------------------------------------------------------------------------
# UCI sugiere entrenar con el primer mes y evaluar con el resto. Eso sirve
# para detección de anomalías no supervisada -- febrero no contiene ninguna
# incidencia, así que es un mes "limpio" ideal para aprender la normalidad --
# pero NO para clasificación supervisada: un conjunto de entrenamiento sin un
# solo positivo no permite aprender la clase fuga.
#
# Para el modelo supervisado se corta de forma que queden dos incidencias a
# cada lado: #1 (18 abr) y #2 (29 may) para entrenar, #3 (5-7 jun) y #4
# (15 jul) para evaluar. El corte respeta el orden temporal y evita la fuga
# de información de un split aleatorio.
SUPERVISED_SPLIT_DATE = "2020-06-01"
ANOMALY_TRAIN_END = "2020-03-01"

RANDOM_SEED = 42
