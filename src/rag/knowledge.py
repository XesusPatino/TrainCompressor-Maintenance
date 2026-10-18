"""Base de conocimiento del asistente: lee las fichas y las parte en fragmentos.

Fase 6 (`src/rag/plan_rag.md`). Las fichas (`docs/rag/fichas/`) son ficheros
Markdown con una cabecera y cinco secciones de viñetas. Cada viñeta es un
fragmento: la unidad que indexan los buscadores (`retrieval.py`).

La única regla que se comprueba es la del plan del asistente: **cada viñeta cita al menos
una fuente del catálogo** (`docs/rag/fuentes.md`), escrita entre corchetes,
p. ej. `[MPT22]`. Así ninguna frase que llegue al operario sale de la nada.
"""

from __future__ import annotations

import re

import pandas as pd

from src.config import DOCS_DIR, SIGNAL_INFO

FICHAS_DIR = DOCS_DIR / "rag" / "fichas"
CATALOGO = DOCS_DIR / "rag" / "fuentes.md"

SECCIONES = (
    "Qué es",
    "Cómo se ve en las señales",
    "Qué comprobar",
    "Gravedad",
    "Casos documentados",
)

# Una cita: identificador en mayúsculas entre corchetes, p. ej. [MPT22] o [UCI-DD].
CITA = re.compile(r"\[([A-Z][A-Z0-9-]*)\]")


def fuentes_del_catalogo(ruta=CATALOGO) -> dict:
    """Fuentes declaradas en el catálogo: {identificador: referencia}.

    Son las filas de sus tablas con un identificador entre comillas invertidas
    en la primera columna: `| `MPT22` | Veloso et al., ... |`. La referencia es
    la segunda columna, sin el formato de Markdown ni el nombre del fichero
    descargado que la cierra. La respuesta del asistente la usa para decir de
    dónde sale cada frase.
    """
    fuentes = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\|\s*`([A-Z][A-Z0-9-]*)`\s*\|([^|]*)\|", linea)
        if m:
            referencia = re.sub(r"\.?\s*`[^`]+\.pdf`\s*$", "", m.group(2).strip())
            fuentes[m.group(1)] = re.sub(r"[*`]", "", referencia).strip()
    return fuentes


def leer_ficha(ruta, catalogo) -> dict:
    """Lee una ficha y comprueba que cada viñeta cita una fuente del catálogo.

    Returns:
        Diccionario con los campos de la cabecera (`id`, `titulo`, `tipo`,
        `senales`, `revisada`) y `secciones`: {sección: [(texto, fuentes)]}.
        El texto va sin las citas; las fuentes, en su lista.

    Raises:
        ValueError: con todos los problemas de la ficha, no solo el primero.
    """
    _, cabecera, cuerpo = ruta.read_text(encoding="utf-8").split("---", 2)
    ficha = {}
    for linea in cabecera.strip().splitlines():
        clave, _, valor = linea.partition(":")
        ficha[clave.strip()] = valor.strip()
    ficha["senales"] = [s.strip() for s in ficha.get("senales", "").split(",") if s.strip()]

    errores = [f"la señal {s} no existe en el dataset" for s in ficha["senales"]
               if s not in SIGNAL_INFO]
    secciones, actual = {}, None
    for linea in cuerpo.splitlines():
        if linea.startswith("## "):
            actual = linea[3:].strip()
            secciones[actual] = []
        elif linea.startswith("- ") and actual:
            fuentes = CITA.findall(linea)
            if not fuentes:
                errores.append(f"viñeta sin fuente: «{linea[2:60]}…»")
            errores += [f"la fuente {f} no está en el catálogo" for f in fuentes
                        if f not in catalogo]
            secciones[actual].append((CITA.sub("", linea[2:]).strip(), fuentes))

    if tuple(secciones) != SECCIONES:
        errores.append(f"secciones {list(secciones)}; se esperaban {list(SECCIONES)}")
    errores += [f"la sección «{s}» está vacía" for s, vinetas in secciones.items() if not vinetas]
    if errores:
        raise ValueError(f"{ruta.name}: " + "; ".join(errores))

    ficha["secciones"] = secciones
    return ficha


def ficha_glosario() -> dict:
    """F8: qué significa cada señal, generada desde `SIGNAL_INFO`.

    No es un fichero para no copiar la descripción de las señales en dos
    sitios. Su fuente es la ficha oficial del dataset (`UCI-DD`), que es de
    donde se volcó `SIGNAL_INFO`.
    """
    vinetas = []
    for senal, info in SIGNAL_INFO.items():
        tipo = f"en {info['unidad']}" if info["tipo"] == "analógica" else "señal digital"
        texto = f"{senal} ({tipo}, {info['subsistema'].lower()}): {info['descripcion']}"
        vinetas.append((texto, ["UCI-DD"]))
    return {
        "id": "F8",
        "titulo": "Qué significa cada señal",
        "tipo": "glosario",
        "senales": list(SIGNAL_INFO),
        "revisada": "sí",
        "secciones": {"Qué es": vinetas},
    }


def cargar_fichas(carpeta=FICHAS_DIR) -> list:
    """Las fichas F1-F7 de la carpeta, más el glosario de señales (F8)."""
    catalogo = fuentes_del_catalogo()
    fichas = [leer_ficha(ruta, catalogo) for ruta in sorted(carpeta.glob("F*_*.md"))]
    return fichas + [ficha_glosario()]


def fragmentos(fichas: list) -> pd.DataFrame:
    """Una fila por viñeta: el corpus que indexan los buscadores."""
    filas = [
        {"ficha": f["id"], "titulo": f["titulo"], "tipo": f["tipo"],
         "seccion": seccion, "texto": texto, "fuentes": ", ".join(fuentes)}
        for f in fichas
        for seccion, vinetas in f["secciones"].items()
        for texto, fuentes in vinetas
    ]
    return pd.DataFrame(filas)


if __name__ == "__main__":
    tabla = fragmentos(cargar_fichas())
    resumen = tabla.groupby(["ficha", "titulo"]).size().rename("fragmentos")
    print(resumen.to_string())
    print(f"\nTotal: {len(tabla)} fragmentos")
