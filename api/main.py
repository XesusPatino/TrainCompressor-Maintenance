"""API REST del sistema (fase 9, bloque 2).

Solo traduce peticiones web a los métodos de `src.sistema.Sistema`, que es
donde está la lógica. Todas las consultas llevan un `momento` de 2020, el
reloj simulado de la reproducción: la respuesta es lo que sabía el sistema
en ese minuto.

Lanzar desde la raíz del proyecto, en PowerShell o en un terminal normal (la
consola Bash de Claude Code no llega a SQL Server):

    .venv/Scripts/python -m uvicorn api.main:app

Tarda unos 25 segundos en arrancar. Documentación interactiva, donde se puede
probar cada endpoint: http://localhost:8000/docs. Solo escucha en el propio
portátil y no tiene usuarios: es una prueba de concepto local.
"""

from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field

# Es lo primero que carga pandas, y al importarse carga antes `src`, que en
# Windows lo necesita (ver src/__init__.py).
from src.sistema import Sistema

MOMENTO = Query(description="Minuto del reloj simulado, entre el 1 de junio y el 31 de julio "
                            "de 2020. Ejemplo: 2020-07-15T15:00",
                examples=["2020-07-15T15:00"])


@asynccontextmanager
async def arranque(app: FastAPI):
    """Carga el sistema una sola vez, al arrancar: modelo, variables del periodo y fichas."""
    app.state.sistema = Sistema()
    yield


app = FastAPI(
    title="Mantenimiento predictivo y prescriptivo · MetroPT-3",
    description="Detección de averías del compresor (XGBoost), sus motivos (SHAP) y "
                "qué hacer (asistente con fichas y fuentes), sobre la reproducción de junio-julio de 2020.",
    version="1.0",
    lifespan=arranque,
)


def _sistema(peticion: Request) -> Sistema:
    return peticion.app.state.sistema


def _responder(funcion, *argumentos):
    """Un momento fuera del periodo o sin datos es un error del cliente (422), con su motivo."""
    try:
        return funcion(*argumentos)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


class Pregunta(BaseModel):
    pregunta: str = Field(min_length=3, max_length=500,
                          examples=["¿Por qué el compresor no para de cargar?"])


@app.get("/", summary="Qué hay cargado")
def resumen(peticion: Request):
    """Modelo activo, periodo reproducido, política de alarma y base de conocimiento."""
    return _sistema(peticion).resumen()


@app.get("/predict", summary="Probabilidad de avería y alarma activa")
def predict(peticion: Request, momento: datetime = MOMENTO):
    """La predicción guardada del último minuto con datos y, si la hay, la alarma activa:
    desde cuándo y cuántos minutos lleva. Si el registro está congelado, desde cuándo
    (`registro_congelado`): sus lecturas no son datos del compresor."""
    return _responder(_sistema(peticion).estado, momento)


@app.get("/explain", summary="Por qué ha saltado")
def explain(peticion: Request, momento: datetime = MOMENTO):
    """Motivos SHAP por señal física: los de la alarma activa (sus 15 primeros minutos) y
    los del último minuto con datos."""
    return _responder(_sistema(peticion).explicar, momento)


@app.get("/prescribe", summary="Qué hacer ante la alarma activa")
def prescribe_alarma(peticion: Request, momento: datetime = MOMENTO):
    """Respuesta del asistente con plantilla fija: qué se ve, motivos, fichas compatibles,
    qué comprobar, gravedad y fuentes. Se actualiza con los minutos que lleva la alarma."""
    return _responder(_sistema(peticion).respuesta_alarma, momento)


@app.post("/prescribe", summary="Pregunta escrita del operario")
def prescribe_pregunta(peticion: Request, cuerpo: Pregunta):
    """Las tres fichas más parecidas (TF-IDF), cada una con su frase más parecida y sus
    fuentes, o «no lo sé»."""
    return _responder(_sistema(peticion).respuesta_pregunta, cuerpo.pregunta)


class Decision(BaseModel):
    momento: datetime = Field(examples=["2020-06-05T10:30"])
    averia: bool = Field(description="true: el operario confirma la avería; false: es una falsa alarma")


@app.post("/confirmar", summary="El operario confirma o descarta la alarma activa")
def confirmar(peticion: Request, cuerpo: Decision):
    """La decisión queda en `Historico_Incidencias` (origen «confirmacion_operario»). Una avería
    confirmada entra en la etiqueta de la vista `vw_TelemetriaEtiquetada`, y así podría usarse para
    reentrenar: es el bucle de retroalimentación. Es lo único que escribe la API."""
    return _responder(_sistema(peticion).confirmar, cuerpo.momento, cuerpo.averia)


@app.get("/alarmas", summary="Alarmas hasta un momento")
def alarmas(peticion: Request, momento: datetime = MOMENTO):
    """Las alarmas confirmadas hasta ese momento, con la política de 60 y 15 minutos: duración,
    probabilidad máxima, diagnóstico del asistente y decisión del operario."""
    return _responder(_sistema(peticion).alarmas, momento)


@app.get("/serie", summary="Señales y probabilidad minuto a minuto")
def serie(peticion: Request,
          desde: datetime = Query(examples=["2020-07-15T12:00"]),
          hasta: datetime = Query(examples=["2020-07-15T20:00"])):
    """Las 15 señales, el % en carga de la última hora y la probabilidad, para las gráficas.
    Como mucho 7 días por petición."""
    return _responder(_sistema(peticion).serie, desde, hasta)
