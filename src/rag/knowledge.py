"""Base de conocimiento del asistente: carga y validación de las fichas.

Paso 9, bloque B1 (`src/rag/plan_rag.md`). Las fichas de modo de fallo
(`docs/rag/fichas/`) son el núcleo curado del asistente, y su regla es que
**no contienen nada inventado**: cada afirmación cita una fuente del catálogo
(`docs/rag/fuentes.md`) o se marca como `PENDIENTE:`. Este módulo convierte
esa regla en una comprobación. Una ficha con una afirmación sin fuente, una
fuente que no está en el catálogo o una señal que no existe en el dataset no
se carga.

El formato está documentado en `docs/rag/fichas/README.md`. Es Markdown con
una cabecera `clave: valor`, legible por el autor para validarlo y sin
dependencias para leerlo.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from src.config import DOCS_DIR, SIGNAL_INFO, SUBSYSTEM_ORDER

RAG_DOCS_DIR = DOCS_DIR / "rag"
FICHAS_DIR = RAG_DOCS_DIR / "fichas"
CATALOG_PATH = RAG_DOCS_DIR / "fuentes.md"

# Secciones obligatorias de cada ficha, en este orden.
SECTIONS = (
    "Descripción",
    "Firma observable",
    "Casos documentados",
    "Consecuencias documentadas",
    "Gravedad",
    "Qué comprobar",
    "Nivel de evidencia",
)
# Única sección cuyas viñetas se dirigen a un perfil de usuario (decisión D1).
PROFILE_SECTION = "Qué comprobar"

TIPOS = {"averia", "no_averia", "sin_explicar"}
ESTADOS = {"borrador", "validada"}

# Perfiles de usuario (decisión D1). Sin perfil explícito, el asistente
# responde al puesto de mando, que decide si el tren sigue o se retira.
PROFILES = ("maquinista", "puesto_mando", "tecnico")
DEFAULT_PROFILE = "puesto_mando"

# Subsistemas del circuito de aire, más la adquisición de datos, que no es
# parte del compresor pero origina una de las falsas alarmas (F6).
SUBSYSTEMS = set(SUBSYSTEM_ORDER) | {"Adquisición de datos"}

# Valores admitidos por la restricción CK_Conocimiento_categoria de
# `sql/01_schema.sql`. Es el mismo dominio en otro lenguaje, no una constante
# de Python duplicada: si cambia el esquema, cambia aquí. Vacío = la ficha
# necesita una categoría nueva, que se añadirá al esquema en el bloque B7.
SQL_CATEGORIES = {
    "fugas_aire", "filtros", "valvulas", "purgas_secadores",
    "lubricacion", "motor", "procedimiento_general",
}

PENDING_MARK = "PENDIENTE:"
_HEADER_FIELDS = (
    "id", "titulo", "tipo", "subsistema", "senales", "categoria_sql",
    "estado", "validado_por", "fecha_validacion",
)
_CITATION = re.compile(r"\[([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*)\]")
_PROFILE_TAG = re.compile(r"^\{([a-z_,\s]+)\}\s*")
_CATALOG_ID = re.compile(r"^\|\s*`([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*)`\s*\|")


class InvalidFichaError(ValueError):
    """Una ficha que incumple el formato o la regla de citar fuentes."""


@dataclass(frozen=True)
class Claim:
    """Una viñeta de una ficha: una afirmación con sus fuentes.

    `pending` indica que ninguna fuente la respalda todavía; en ese caso el
    asistente no la muestra. `profiles` solo tiene valor en la sección
    «Qué comprobar».
    """

    text: str
    sources: tuple = ()
    pending: bool = False
    profiles: tuple = ()

    @property
    def plain_text(self) -> str:
        """El texto sin las marcas de cita, para indexarlo o mostrarlo."""
        return _CITATION.sub("", self.text).strip()


@dataclass
class Ficha:
    """Una ficha de modo de fallo ya validada contra el formato."""

    id: str
    titulo: str
    tipo: str
    subsistema: str
    senales: tuple
    categoria_sql: str
    estado: str
    validado_por: str
    fecha_validacion: str
    sections: dict = field(default_factory=dict)
    path: Path | None = None

    @property
    def validated(self) -> bool:
        """Solo una ficha validada por el autor llega a la respuesta final (D2)."""
        return self.estado == "validada"

    @property
    def sources(self) -> set:
        """Todas las fuentes que cita la ficha."""
        return {s for claims in self.sections.values() for c in claims for s in c.sources}

    def claims(self, section: str, profile: str | None = None,
               include_pending: bool = False) -> list:
        """Viñetas de una sección, filtradas por perfil y por pendientes.

        Args:
            section: una de `SECTIONS`.
            profile: si se da, en «Qué comprobar» solo quedan las viñetas
                dirigidas a ese perfil. En el resto de secciones no filtra.
            include_pending: si False (por defecto), quita las pendientes.
        """
        resultado = []
        for claim in self.sections[section]:
            if claim.pending and not include_pending:
                continue
            if profile and claim.profiles and profile not in claim.profiles:
                continue
            resultado.append(claim)
        return resultado

    def text(self, include_pending: bool = False) -> str:
        """Texto de la ficha para indexarla: título y viñetas sin citas.

        Las pendientes quedan fuera por defecto: indexar «PENDIENTE: qué hacer
        al recibir la alarma» haría que la ficha se recuperara por algo que
        no dice.
        """
        partes = [self.titulo]
        for section in SECTIONS:
            for claim in self.claims(section, include_pending=include_pending):
                partes.append(claim.plain_text)
        return "\n".join(partes)


# ---------------------------------------------------------------------------
# Catálogo de fuentes
# ---------------------------------------------------------------------------
def load_catalog_ids(path: Path = CATALOG_PATH) -> set:
    """Identificadores de fuente declarados en el catálogo.

    Son los de la primera columna de sus tablas, escritos como código
    (`MPT22`). Es la lista contra la que se valida cada cita de las fichas.
    """
    ids = set()
    for linea in Path(path).read_text(encoding="utf-8").splitlines():
        m = _CATALOG_ID.match(linea)
        if m:
            ids.add(m.group(1))
    if not ids:
        raise InvalidFichaError(f"El catálogo {path} no declara ninguna fuente")
    return ids


# ---------------------------------------------------------------------------
# Lectura de una ficha
# ---------------------------------------------------------------------------
def _split_header(texto: str, errores: list):
    lineas = texto.splitlines()
    if not lineas or lineas[0].strip() != "---":
        errores.append("falta la cabecera entre líneas '---'")
        return {}, lineas
    try:
        fin = next(i for i in range(1, len(lineas)) if lineas[i].strip() == "---")
    except StopIteration:
        errores.append("la cabecera no se cierra con '---'")
        return {}, lineas
    cabecera = {}
    for linea in lineas[1:fin]:
        if not linea.strip():
            continue
        clave, sep, valor = linea.partition(":")
        if not sep:
            errores.append(f"línea de cabecera sin 'clave: valor': {linea!r}")
            continue
        cabecera[clave.strip()] = valor.strip()
    return cabecera, lineas[fin + 1:]


def _parse_claim(texto: str, section: str, catalog: set, errores: list) -> Claim:
    pendiente = texto.startswith(PENDING_MARK)
    cuerpo = texto[len(PENDING_MARK):].strip() if pendiente else texto

    perfiles = ()
    m = _PROFILE_TAG.match(cuerpo)
    if m:
        perfiles = tuple(p.strip() for p in m.group(1).split(",") if p.strip())
        cuerpo = cuerpo[m.end():]
        desconocidos = set(perfiles) - set(PROFILES)
        if desconocidos:
            errores.append(f"[{section}] perfiles desconocidos {sorted(desconocidos)}")
        if section != PROFILE_SECTION:
            errores.append(f"[{section}] solo «{PROFILE_SECTION}» lleva perfiles")
    elif section == PROFILE_SECTION:
        errores.append(f"[{section}] viñeta sin perfiles: {texto[:60]!r}")

    fuentes = tuple(dict.fromkeys(_CITATION.findall(cuerpo)))
    for fuente in fuentes:
        if fuente not in catalog:
            errores.append(f"[{section}] fuente {fuente!r} no está en el catálogo")
    if not fuentes and not pendiente:
        errores.append(f"[{section}] viñeta sin fuente ni {PENDING_MARK!r}: {texto[:60]!r}")

    return Claim(text=cuerpo, sources=fuentes, pending=pendiente, profiles=perfiles)


def parse_ficha(path: Path, catalog: set | None = None) -> Ficha:
    """Lee y valida una ficha.

    Raises:
        InvalidFichaError: con la lista completa de problemas, no solo el
            primero, para que el autor pueda corregirlos de una vez.
    """
    path = Path(path)
    catalog = load_catalog_ids() if catalog is None else catalog
    errores = []
    cabecera, cuerpo = _split_header(path.read_text(encoding="utf-8"), errores)

    for clave in _HEADER_FIELDS:
        if clave not in cabecera:
            errores.append(f"falta el campo de cabecera {clave!r}")
    for clave in set(cabecera) - set(_HEADER_FIELDS):
        errores.append(f"campo de cabecera desconocido {clave!r}")

    ficha_id = cabecera.get("id", "")
    if ficha_id and not path.stem.startswith(ficha_id + "_"):
        errores.append(f"el id {ficha_id!r} no coincide con el fichero {path.name!r}")
    if cabecera.get("tipo") not in TIPOS:
        errores.append(f"tipo {cabecera.get('tipo')!r} no está en {sorted(TIPOS)}")
    if cabecera.get("estado") not in ESTADOS:
        errores.append(f"estado {cabecera.get('estado')!r} no está en {sorted(ESTADOS)}")
    if cabecera.get("subsistema") not in SUBSYSTEMS:
        errores.append(f"subsistema {cabecera.get('subsistema')!r} desconocido")
    categoria = cabecera.get("categoria_sql", "")
    if categoria and categoria not in SQL_CATEGORIES:
        errores.append(f"categoria_sql {categoria!r} no admitida por el esquema")
    senales = tuple(s.strip() for s in cabecera.get("senales", "").split(",") if s.strip())
    for senal in senales:
        if senal not in SIGNAL_INFO:
            errores.append(f"la señal {senal!r} no existe en el dataset")
    if cabecera.get("estado") == "validada" and not (
            cabecera.get("validado_por") and cabecera.get("fecha_validacion")):
        errores.append("una ficha validada necesita validado_por y fecha_validacion")

    # Secciones y viñetas. Una línea sangrada continúa la viñeta anterior.
    secciones, actual, bullet = {}, None, None

    def close_bullet():
        if bullet is not None:
            secciones[actual].append(_parse_claim(" ".join(bullet), actual, catalog, errores))

    for linea in cuerpo:
        if linea.startswith("## "):
            close_bullet()
            bullet = None
            actual = linea[3:].strip()
            if actual in secciones:
                errores.append(f"sección repetida {actual!r}")
            secciones[actual] = []
        elif linea.startswith("- "):
            close_bullet()
            if actual is None:
                errores.append(f"viñeta fuera de sección: {linea[:60]!r}")
                bullet = None
            else:
                bullet = [linea[2:].strip()]
        elif linea.startswith(("  ", "\t")) and bullet is not None and linea.strip():
            bullet.append(linea.strip())
        elif linea.strip():
            close_bullet()
            bullet = None
            errores.append(f"texto fuera de una viñeta: {linea[:60]!r}")
    close_bullet()

    if tuple(secciones) != SECTIONS:
        errores.append(f"secciones {list(secciones)}; se esperaban, en orden, {list(SECTIONS)}")
    for nombre, bullets in secciones.items():
        if not bullets:
            errores.append(f"la sección {nombre!r} está vacía")

    if errores:
        detalle = "\n  - ".join(errores)
        raise InvalidFichaError(f"{path.name}:\n  - {detalle}")

    return Ficha(
        id=ficha_id,
        titulo=cabecera["titulo"],
        tipo=cabecera["tipo"],
        subsistema=cabecera["subsistema"],
        senales=senales,
        categoria_sql=categoria,
        estado=cabecera["estado"],
        validado_por=cabecera["validado_por"],
        fecha_validacion=cabecera["fecha_validacion"],
        sections=secciones,
        path=path,
    )


def load_fichas(directory: Path = FICHAS_DIR, catalog: set | None = None) -> dict:
    """Carga todas las fichas de la carpeta, ordenadas por id.

    Raises:
        InvalidFichaError: si alguna ficha no es válida (con los problemas de
            todas ellas) o si dos fichas comparten id.
    """
    catalog = load_catalog_ids() if catalog is None else catalog
    fichas, errores = {}, []
    for path in sorted(Path(directory).glob("F*_*.md")):
        try:
            ficha = parse_ficha(path, catalog)
        except InvalidFichaError as e:
            errores.append(str(e))
            continue
        if ficha.id in fichas:
            errores.append(f"id repetido {ficha.id!r} en {path.name}")
        fichas[ficha.id] = ficha
    if errores:
        raise InvalidFichaError("\n".join(errores))
    return dict(sorted(fichas.items(), key=lambda kv: int(kv[0][1:])))


def summary(fichas: dict):
    """Estado de cada ficha: qué tiene respaldado y qué falta.

    Returns:
        DataFrame con una fila por ficha.
    """
    import pandas as pd

    filas = []
    for f in fichas.values():
        todas = [c for claims in f.sections.values() for c in claims]
        filas.append({
            "id": f.id,
            "titulo": f.titulo,
            "tipo": f.tipo,
            "estado": f.estado,
            "afirmaciones": sum(not c.pending for c in todas),
            "pendientes": sum(c.pending for c in todas),
            "fuentes": ", ".join(sorted(f.sources)),
            "perfiles con acción": ", ".join(
                p for p in PROFILES if f.claims(PROFILE_SECTION, profile=p)
            ) or "ninguno",
        })
    return pd.DataFrame(filas).set_index("id")


if __name__ == "__main__":
    import pandas as pd

    pd.set_option("display.width", 200, "display.max_colwidth", 60)
    print(summary(load_fichas()).to_string())
