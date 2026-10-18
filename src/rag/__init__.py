"""Asistente RAG de las fases 6 y 7: base de conocimiento, preprocesado, buscadores, alarmas y respuesta.

Nota para Windows: torch tiene que cargarse antes que pandas. Al importarse,
pandas carga pyarrow, y pyarrow 18.1.0 trae su propia copia de una biblioteca
de Visual C++ (`msvcp140.dll`, versión 14.28, de 2020). Si esa copia se carga
primero, torch no arranca (`WinError 1114` al cargar `c10.dll`), y spaCy
tampoco, porque importa torch por dentro. Si torch va primero, usa la del
sistema, que es más nueva, y todo funciona.

Por eso este paquete importa torch nada más cargarse: en un notebook o un
script que use el asistente, basta con importar `src.rag` antes que pandas.
"""

try:
    import torch
except OSError as error:
    raise ImportError(
        "torch no ha podido cargarse porque pandas se importó antes. Reinicia "
        "el kernel e importa src.rag antes que pandas (ver src/rag/__init__.py)."
    ) from error
else:
    del torch  # solo hacía falta cargarlo; el nombre no se usa aquí
