"""Configuracion central del proyecto.

Unico lugar donde se declaran rutas, nombres de senales y las ventanas de
fallo documentadas. Cualquier notebook o modulo debe importar de aqui en
lugar de repetir constantes: si manana cambia la ubicacion del dataset,
se toca un solo fichero.
"""

from pathlib import Path

# --- Rutas -----------------------------------------------------------------
# El dataset (218 MB) vive fuera del repositorio, en la carpeta padre, para
# no versionar ficheros grandes en git.
PROJECT_ROOT = Path(__file__).resolve().parents[1]      # .../TFM_IA
DATA_DIR = PROJECT_ROOT.parent                          # .../10_TFM
DATA_CSV = DATA_DIR / "MetroPT3(AirCompressor).csv"

ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
MODELS_DIR = ARTIFACTS_DIR / "models"
FIGURES_DIR = ARTIFACTS_DIR / "figures"
DOCS_DIR = PROJECT_ROOT / "docs"

# --- Senales del compresor -------------------------------------------------
# Ortografia verificada contra el CSV real y descripciones tomadas de
# docs/Data Description_Metro.pdf (fuente de verdad del dataset).
# Ojo: "DV_eletric" va sin la "c" en el dataset original; se respeta tal cual.
ANALOG_COLS = [
    "TP2",              # presion en el compresor (bar)
    "TP3",              # presion generada en el panel neumatico (bar)
    "H1",               # presion por caida al descargar el filtro separador
                        # ciclonico (bar)
    "DV_pressure",      # caida de presion al descargar los secadores (bar).
                        # Una lectura de cero indica compresor EN CARGA.
    "Reservoirs",       # presion aguas abajo de los depositos (bar); deberia
                        # ser proxima a TP3 -> redundancia esperada
    "Motor_current",    # corriente de una fase del motor trifasico (A):
                        # ~0 A apagado, ~4 A en vacio, ~7 A en carga,
                        # ~9 A en arranque
    "Oil_temperature",  # temperatura del aceite del compresor (C)
]

DIGITAL_COLS = [
    "COMP",             # valvula de admision de aire: activa cuando NO hay
                        # admision (compresor apagado o en vacio)
    "DV_eletric",       # valvula de salida del compresor: activa en carga
                        # (sic: el dataset lo escribe sin la "c")
    "Towers",           # torre secadora en uso: 0 = torre 1, 1 = torre 2
    "MPG",              # arranca el compresor en carga al bajar la presion
                        # de la APU de 8,2 bar; activa a su vez COMP
    "LPS",              # presostato de baja: se activa por debajo de 7 bar
    "Pressure_switch",  # detecta la descarga en las torres de secado
    "Oil_level",        # activo cuando el aceite esta POR DEBAJO del minimo
    "Caudal_impulses",  # cuenta los impulsos de caudal de aire de la APU
                        # a los depositos
]

# Orden real de las columnas en el CSV: Oil_temperature precede a
# Motor_current, al contrario de como suele listarse en la ficha de UCI.
TIMESTAMP_COL = "timestamp"
SENSOR_COLS = ANALOG_COLS + DIGITAL_COLS

# --- Ventanas de fallo -----------------------------------------------------
# El dataset NO trae columna de fallo. Estas cuatro incidencias proceden de
# los partes de mantenimiento publicados por UCI; las cuatro son fuga de aire
# de alto estres, por lo que el problema es binario (normal / fuga).
FAILURE_WINDOWS = [
    ("2020-04-18 00:00", "2020-04-18 23:59", "air_leak"),
    ("2020-05-29 23:30", "2020-05-30 06:00", "air_leak"),
    ("2020-06-05 10:00", "2020-06-07 14:30", "air_leak"),
    ("2020-07-15 14:30", "2020-07-15 19:00", "air_leak"),
]

TARGET_COL = "failure"

# --- Muestreo --------------------------------------------------------------
# La documentacion oficial declara 15.169.480 puntos adquiridos a 1 Hz, pero
# el CSV publicado contiene 1.516.948 filas: exactamente la decima parte. El
# fichero distribuido esta diezmado 10:1 respecto a la adquisicion original.
# Verificado sobre los timestamps: la mediana entre muestras es de 10 s.
SAMPLING_SECONDS = 10
