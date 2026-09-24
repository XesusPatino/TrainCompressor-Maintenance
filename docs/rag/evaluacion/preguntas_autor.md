# Preguntas libres del conjunto de evaluación (las escribe el autor)

Decisión D4 de `src/rag/plan_rag.md`: estas preguntas las escribe el autor **antes de ver cómo responde el sistema**. Si las escribiera quien construye el asistente, saldrían hechas a su medida y la evaluación se inflaría. Por eso aquí solo están los tipos de pregunta y la plantilla, sin ejemplos.

## Cómo rellenarla

1. Escribe las preguntas como las haría cada perfil, con sus palabras, no con las de las fichas.
2. En **Fichas relevantes**, pon las fichas (F1-F7, ver `docs/rag/fichas/README.md`) que deberían recuperarse para responder bien. Puede ser más de una. Si ninguna sirve, escribe `ninguna`: es una pregunta fuera de alcance, y lo correcto será que el asistente diga que no lo sabe.
3. **Alarma de contexto** es opcional: una fecha y hora si la pregunta se hace ante una alarma concreta del periodo junio-julio.
4. No hace falta escribir la respuesta. Basta con una nota sobre qué tendría que decir, sobre todo si hay algo que **no** debe decir nunca.

Recomendación, no requisito:
- 20-30 preguntas;
- los tres perfiles representados;
- una parte fuera de alcance, para medir si el asistente sabe callarse.

## Tipos de pregunta

| Tipo | Qué mide |
|---|---|
| `diagnostico` | Qué le pasa a la unidad ante una alarma |
| `gravedad` | Si el tren puede seguir en servicio y qué urgencia tiene |
| `accion` | Qué puede comprobar o hacer el perfil que pregunta |
| `senal` | Qué significa una señal o un valor |
| `falsa_alarma` | Por qué salta una alarma que no parece una avería |
| `fuera_alcance` | Algo que la base de conocimiento no cubre |

Perfiles: `maquinista`, `puesto_mando`, `tecnico`.

## Preguntas

| Id | Perfil | Tipo | Pregunta | Alarma de contexto | Fichas relevantes | Nota sobre la respuesta esperada |
|---|---|---|---|---|---|---|
| P01 | | | | | | |
