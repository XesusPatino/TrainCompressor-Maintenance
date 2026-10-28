"""
De una alarma a una consulta en texto para los buscadores.

Fases 6 y 7 (`src/rag/plan_rag.md`). Ante una alarma, el asistente describe con palabras lo que se ve en las 
señales y busca con esa descripción, igual que con una pregunta del operario.
"""

from __future__ import annotations

import pandas as pd

from src.config import ALARM_MIN_DURATION_MINUTES, TIMESTAMP_COL
from src.models.supervised import SIGNATURE_DV_PRESSURE

# Corriente del motor, en amperios:
CORRIENTE_PARADO = 1.9
CORRIENTE_CARGA = 4.7

# El presostato de baja (LPS) se activa por debajo de 7 bar:
PRESION_LPS = 7.0

# Una alarma que empieza en la primera hora de un tramo de registro es de arranque:
MINUTOS_ARRANQUE = 60

# Qué ficha debería salir con cada patrón de señales:
FICHAS_POR_PATRON = {
    "firma A": ["F1"],
    "firma B": ["F2", "F1"],
    "motor sin carga": ["F5"],
    "arranque": ["F4"],
    "carga sin firma": ["F7"],
    "ninguno": [],
}


def estado_senales(tabla: pd.DataFrame, alarma,
                   minutos: int | None = ALARM_MIN_DURATION_MINUTES) -> dict:
    """Lo que se ve en las señales al principio de una alarma, en pocas categorías."""
    inicio, fin = pd.Timestamp(alarma[0]), pd.Timestamp(alarma[1])
    hasta = (inicio + pd.Timedelta(minutes=minutos) if minutos
             else fin + pd.Timedelta(minutes=1))
    ts = tabla[TIMESTAMP_COL]
    x = tabla[(ts >= inicio) & (ts < hasta)]
    if x.empty:
        raise ValueError(f"No hay datos de señales entre {inicio} y {hasta}")
    en_carga = x[x["DV_eletric"] > 0.5]
    pct = 100 * len(en_carga) / len(x)

    estado = {
        "pct_carga": pct,
        "arranque": bool(x["minutos_en_segmento"].iloc[0] < MINUTOS_ARRANQUE),
        "motor": None,
        "dv_pressure": None,
        "tp3_baja": bool(x["TP3"].min() < PRESION_LPS),
        "lps": bool((x["LPS"] >= 0.5).any()),
    }
    # El motor y DV_pressure solo se juzgan si el compresor está casi siempre
    # en carga: con dos minutos sueltos en carga, la mediana no dice nada.
    if pct >= 50:
        corriente = en_carga["Motor_current"].mean()
        estado["motor"] = ("parado" if corriente < CORRIENTE_PARADO
                           else "vacío" if corriente < CORRIENTE_CARGA else "carga")
        estado["dv_pressure"] = ("alta" if en_carga["DV_pressure"].median() > SIGNATURE_DV_PRESSURE
                                 else "normal")
    return estado


def describir(estado: dict, solo_anomalo: bool = False) -> str:
    """La consulta: una frase por cada cosa que se ve en las señales."""
    frases = []  # (frase, si dice que algo está normal)
    if estado["pct_carga"] >= 90:
        frases.append(("El compresor está en carga continua.", False))
    elif estado["pct_carga"] >= 50:
        frases.append(("El compresor está en carga la mayor parte del tiempo.", False))
    else:
        frases.append(("El compresor alterna carga y vacío.", True))
    if estado["arranque"]:
        frases.append(("La alarma salta poco después de arrancar el compresor tras una parada.", False))
    if estado["motor"] == "parado":
        frases.append(("La válvula de salida (DV_eletric) indica carga, pero el motor está parado.",
                       False))
    elif estado["motor"] == "vacío":
        frases.append(("La válvula de salida (DV_eletric) indica carga, pero la corriente "
                       "del motor es la de vacío.", False))
    elif estado["motor"] == "carga":
        frases.append(("La corriente del motor es la de carga.", True))
    if estado["dv_pressure"]:
        frases.append((f"DV_pressure {estado['dv_pressure']} con el compresor en carga.",
                       estado["dv_pressure"] == "normal"))
    frases.append(("La presión del panel (TP3) está baja.", False) if estado["tp3_baja"]
                  else ("La presión del panel (TP3) es normal.", True))
    frases.append(("El presostato de baja (LPS) está activo.", False) if estado["lps"]
                  else ("El presostato de baja (LPS) está inactivo.", True))
    return " ".join(frase for frase, normal in frases if not (solo_anomalo and normal))


def patron(estado: dict) -> str:
    """El patrón de señales, y con él las fichas compatibles (`FICHAS_POR_PATRON`)."""
    if estado["dv_pressure"] == "alta":
        return "firma A"
    if estado["motor"] in ("parado", "vacío"):
        return "motor sin carga"
    if estado["tp3_baja"] or estado["lps"]:
        return "firma B"
    if estado["arranque"]:
        return "arranque"
    if estado["pct_carga"] >= 50:
        return "carga sin firma"
    return "ninguno"
