"""Código del TFM.

Nota para Windows. pandas carga pyarrow, y pyarrow 18.1.0 trae su propia
copia, antigua, de una biblioteca de Visual C++ (`msvcp140.dll`, 14.28). Si
se carga esa copia primero, no arrancan ni torch y spaCy (el asistente,
`src/rag/`) ni el driver ODBC 18 de SQL Server (`src/data/ingest_sql.py`):
fallan con `WinError 1114` o con «The driver did not supply an error!».

Por eso se carga aquí la versión del sistema, que es más nueva, antes que
nada. Basta con que el código que use torch, spaCy o la base de datos
importe `src` antes que pandas. Comprobado el 27/09/2026 con las tres.
"""

import os

if os.name == "nt":
    import ctypes

    ctypes.WinDLL("msvcp140.dll")  # la de C:\Windows\System32
