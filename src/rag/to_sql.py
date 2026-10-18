"""Carga de las fichas del asistente en SQL Server (fase 8, base de datos).

Una fila por ficha en `Base_Conocimiento_RAG` y una por frase en
`Fragmentos_RAG`, con su sección y sus fuentes: es el texto auditable de cada
respuesta del asistente. El buscador (TF-IDF) no se guarda; se reconstruye en
memoria desde las fichas al arrancar. `leer_fichas_sql()` hace el camino
inverso, para la API.

Uso, desde la raíz del proyecto y después de `python -m src.data.ingest_sql`:

    python -m src.rag.to_sql

Se vuelve a ejecutar cada vez que cambia una ficha: sustituye lo que hubiera.
"""

from __future__ import annotations

from contextlib import closing

import pyodbc

from src.data.ingest_sql import conectar
from src.rag.knowledge import cargar_fichas


def cargar_fichas_sql(con: pyodbc.Connection, fichas: list | None = None) -> tuple:
    """Sustituye las fichas de la base por las de `docs/rag/fichas/` (y el glosario F8).

    Returns:
        (fichas cargadas, fragmentos cargados).
    """
    fichas = cargar_fichas() if fichas is None else fichas
    cursor = con.cursor()
    cursor.execute("DELETE FROM dbo.Base_Conocimiento_RAG")  # arrastra sus fragmentos (ON DELETE CASCADE)
    n_fragmentos = 0
    for ficha in fichas:
        documento = cursor.execute(
            "INSERT INTO dbo.Base_Conocimiento_RAG (codigo, titulo, tipo, senales_relacionadas, revisada) "
            "OUTPUT INSERTED.documento_id VALUES (?, ?, ?, ?, ?)",
            ficha["id"], ficha["titulo"], ficha["tipo"], ", ".join(ficha["senales"]),
            int(ficha["revisada"] == "sí"),
        ).fetchval()
        orden = 0
        for seccion, vinetas in ficha["secciones"].items():
            for texto, fuentes in vinetas:
                orden += 1
                cursor.execute(
                    "INSERT INTO dbo.Fragmentos_RAG (documento_id, orden, seccion, texto, fuentes) "
                    "VALUES (?, ?, ?, ?, ?)",
                    documento, orden, seccion, texto, ", ".join(fuentes),
                )
        n_fragmentos += orden
    con.commit()
    return len(fichas), n_fragmentos


def leer_fichas_sql(con: pyodbc.Connection) -> list:
    """Las fichas tal como están en la base, con el formato de `knowledge.cargar_fichas()`.

    Es el camino inverso de `cargar_fichas_sql`, y lo que usa la API: el
    asistente responde con el texto guardado en la base, que es el que queda
    auditado. Solo se leen las fichas activas.

    Returns:
        Lista de fichas, ordenada por código (F1 a F8).
    """
    fichas = {}
    for d in con.execute("SELECT documento_id, codigo, titulo, tipo, senales_relacionadas, revisada "
                         "FROM dbo.Base_Conocimiento_RAG WHERE activo = 1 ORDER BY codigo").fetchall():
        fichas[d.documento_id] = {
            "id": d.codigo,
            "titulo": d.titulo,
            "tipo": d.tipo,
            "senales": [s.strip() for s in (d.senales_relacionadas or "").split(",") if s.strip()],
            "revisada": "sí" if d.revisada else "no",
            "secciones": {},
        }
    for f in con.execute("SELECT documento_id, seccion, texto, fuentes FROM dbo.Fragmentos_RAG "
                         "ORDER BY documento_id, orden").fetchall():
        if f.documento_id in fichas:
            fichas[f.documento_id]["secciones"].setdefault(f.seccion, []).append(
                (f.texto, f.fuentes.split(", ")))
    return list(fichas.values())


if __name__ == "__main__":
    with closing(conectar()) as con:
        n_fichas, n_fragmentos = cargar_fichas_sql(con)
    print(f"{n_fichas} fichas y {n_fragmentos} fragmentos cargados en la base")
