"""Configuración central del proyecto.

Único lugar donde se declaran rutas, señales y ventanas de fallo. Cualquier
notebook o módulo importa de aquí en lugar de repetir constantes: si cambia
la ubicación del dataset o se corrige una descripción, se toca un solo
fichero y el cambio se propaga al EDA, al modelado, al esquema SQL y al
dashboard.

Las descripciones de las señales son traducción fiel de
`docs/Data Description_Metro.pdf`, fuente de verdad del dataset.
"""

import os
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
# Modelo supervisado de referencia: el que elige notebooks/03_modelo_supervisado.ipynb
# con su procedimiento de selección. Lo cargan los notebooks 04 a 07, la base
# (como modelo activo) y la API. Hasta el 13/10/2026 era el Random Forest; al
# quitar los tramos congelados, el mismo procedimiento eligió XGBoost.
SUPERVISED_MODEL_FILE = "supervisado_xgboost_v1.0.joblib"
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
#         -> Panel neumático -> Depósitos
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
            "Presión de los depósitos de aire, que están aguas abajo del "
            "panel neumático. Debería ser próxima a la del panel (TP3)."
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

# Orden físico del circuito de aire, para agrupar señales en las figuras y
# dibujar el esquema del dashboard. Sigue el esquema de la unidad de Davari
# et al. (DSAA 2021, fig. 4): el aire seco sale de las torres al panel
# neumático, y del panel a los depósitos, que ya están fuera de la unidad
# (`Caudal_impulses` cuenta el aire que va «de la unidad a los depósitos»).
# Hasta el 01/10/2026 los depósitos iban antes del panel.
SUBSYSTEM_ORDER = [
    "Motor",
    "Compresor",
    "Separador ciclónico",
    "Torres secadoras",
    "Panel neumático",
    "Depósitos",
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
# Ventanas de fallo reportadas por el experto de la operadora
# ---------------------------------------------------------------------------
# Davari et al., DSAA 2021, Tabla II (DOI 10.1109/DSAA53316.2021.9564181).
# Resumen del paper en docs/papers/davari2021_dsaa.md.
#
# Son los 21 fallos de la APU que un experto de Metro do Porto reportó entre
# abril y julio de 2020. Las cuatro ventanas de UCI son un subconjunto: UCI
# publicó solo las que escalaron a parte de mantenimiento.
#
# Tres advertencias antes de usarlas como etiqueta:
#   - El tipo de fallo NO viene desglosado. El paper habla de "fallos de la
#     APU" y reconoce que no todos son fugas de aire, de ahí "apu_failure".
#   - Varias ventanas son la misma avería partida a medianoche (#2-#3,
#     #9-#10, #12-#13, #16-#18). Para evaluar por episodio hay que fundirlas
#     con `merge_contiguous_windows()`: quedan 16 episodios independientes.
#   - Solo cubren abril-julio. En febrero, marzo y agosto la etiqueta sigue
#     siendo incompleta.
#
# Por eso NO sustituyen a FAILURE_WINDOWS como etiqueta por defecto: se usan
# de forma explícita (`label_failures(data, EXPERT_FAILURE_WINDOWS)`) y la
# decisión de con cuál entrenar se toma en el módulo de modelado.
#
# Formato: (inicio, fin, tipo, severidad). La tabla original usa fechas
# M/D/AAAA; aquí están ya en ISO.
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

# Periodo que cubre el informe del experto. Fuera de él, una alarma sin
# ventana asociada no puede darse por falsa: simplemente no hay referencia.
EXPERT_COVERAGE = ("2020-04-01", "2020-08-01")

# ---------------------------------------------------------------------------
# Zonas grises: carga anómala que ninguna fuente etiqueta
# ---------------------------------------------------------------------------
# Periodos con el compresor en carga casi permanente, dentro del periodo que
# cubre el informe del experto, pero sin ventana en ninguna fuente
# (experiments/03_ventanas_experto.py). El EDA (notebooks/01_eda.ipynb,
# sección 11) encontró después que los dos son tramos congelados del
# registro: el sistema de adquisición repite la misma lectura durante horas,
# así que no son carga real del compresor. Ni avería ni operación normal:
# no son datos. Por eso:
#   - Se EXCLUYEN del entrenamiento: enseñar al modelo que horas de carga
#     continua son "normales" sería entrenar con una etiqueta dudosa.
#   - En la evaluación, una alarma sobre ellos se cuenta aparte: ni acierto
#     ni falsa alarma segura. Se reportan las dos lecturas.
#
# Desde el 13/10/2026 el cálculo de variables quita todos los tramos
# congelados (`mask_frozen_stretches()`, en src/data/loader.py), y en la tabla
# de variables estos periodos se quedan en 8 minutos: los últimos de junio
# (25/06, 05:27-05:34), ya con datos reales tras el fin del tramo. La
# evaluación se repitió así (fases 3 a 5) y la lista se mantiene, decidido por
# el autor el 19/10/2026: quitarla devolvería esos 8 minutos al entrenamiento
# y obligaría a repetir todo para nada. Los periodos se marcaron por las
# alarmas de la regla, en minutos, y no coinciden al segundo con los tramos
# (`frozen_stretches()`).
UNLABELED_ANOMALIES = [
    ("2020-04-20 05:51", "2020-04-21 01:16", "tramo congelado del registro, tras la intervención de UCI #1"),
    ("2020-06-22 15:40", "2020-06-25 05:34", "tramo congelado del registro, 62 horas"),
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

# Política de alarma: cómo se convierte una predicción minuto a minuto en
# episodios de alarma (`mask_to_episodes` en src/models/evaluation.py).
# Huecos más cortos que el primero no rompen una alarma; alarmas más cortas
# que el segundo se descartan como ruido. Es la misma que usa la línea base
# de reglas, para que la comparación sea justa, y debe declararse junto a
# cualquier resultado.
ALARM_MERGE_GAP_MINUTES = 60
ALARM_MIN_DURATION_MINUTES = 15

# ---------------------------------------------------------------------------
# Muestreo
# ---------------------------------------------------------------------------
# La documentación declara 15.169.480 puntos adquiridos a 1 Hz, pero el CSV
# publicado contiene 1.516.948 filas: exactamente la décima parte. El fichero
# distribuido está diezmado 10:1 respecto a la adquisición original.
# Verificado sobre los timestamps: la mediana entre muestras es de 10 s.
SAMPLING_SECONDS = 10

# Tramos congelados (notebooks/01_eda.ipynb, sección 2.4): el sistema de
# adquisición repite la misma lectura durante horas. Se buscan como rachas de
# al menos este número de lecturas seguidas (5 minutos a 10 s) con las siete
# analógicas idénticas a la anterior. Con datos reales no hay término medio:
# fuera de los tramos, las siete nunca repiten más de una lectura seguida.
FROZEN_MIN_READINGS = 30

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
#
# Con la etiqueta del experto (EXPERT_FAILURE_WINDOWS) el mismo corte deja
# 10 episodios para entrenar (abril-mayo, todos de firma A) y 6 para evaluar
# (junio-julio: 3 de firma A y 3 de firma B). Es la partición que usa el
# modelo supervisado (src/models/supervised.py).
SUPERVISED_SPLIT_DATE = "2020-06-01"
ANOMALY_TRAIN_END = "2020-03-01"

RANDOM_SEED = 42

# ---------------------------------------------------------------------------
# Base de datos (SQL Server)
# ---------------------------------------------------------------------------
# Cada portátil tiene su propia instancia, y no se sincronizan: la base se
# regenera con los scripts de sql/ y `python -m src.data.ingest_sql`. Los
# valores por defecto son los del portátil personal (SQL Server 2025 Express
# y ODBC Driver 18). En el de trabajo se cambian con variables de entorno:
#   TFM_DB_SERVER=(localdb)\MSSQLLocalDB
#   TFM_DB_DRIVER=ODBC Driver 17 for SQL Server
DB_SERVER = os.environ.get("TFM_DB_SERVER", r"localhost\SQLEXPRESS")
DB_DRIVER = os.environ.get("TFM_DB_DRIVER", "ODBC Driver 18 for SQL Server")
DB_NAME = "TFM_MetroPT"
SQL_DIR = PROJECT_ROOT / "sql"
EQUIPO_CODIGO = "APU-METRO-01"   # el equipo que da de alta sql/02_datos_maestros.sql

# ---------------------------------------------------------------------------
# API (fase 9) y dashboard (fase 10)
# ---------------------------------------------------------------------------
# Dónde escucha la API (`api/main.py`), para el dashboard. Solo en el propio
# portátil: es una prueba de concepto local, sin usuarios. Se escribe
# 127.0.0.1 y no localhost: uvicorn escucha solo por IPv4, y en Windows
# «localhost» prueba antes IPv6 y tarda unos 2 s en rendirse en cada
# conexión (medido el 28/09/2026: 2,2 s por petición frente a 0,2 s).
API_URL = os.environ.get("TFM_API_URL", "http://127.0.0.1:8000")
