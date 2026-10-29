# Fichas de la base de conocimiento

Una ficha por avería, o por situación que explica una falsa alarma. Es lo que el asistente busca y lo que muestra al operario. El código que las lee es `src/rag/knowledge.py`.

## Formato

Una cabecera entre dos líneas `---`:

| Campo | Qué es |
|---|---|
| `id` | `F1`, `F2`, … Coincide con el principio del nombre del fichero |
| `titulo` | Nombre corto de la avería |
| `tipo` | `averia`, `no_averia` o `sin_explicar` |
| `senales` | Señales del dataset relacionadas, separadas por comas |

Y cinco secciones, en este orden, cada una con viñetas (`- `):

1. `## Qué es`
2. `## Cómo se ve en las señales`
3. `## Qué comprobar`
4. `## Gravedad`
5. `## Casos documentados`

**Cada viñeta cita al menos una fuente** con su identificador entre corchetes, por ejemplo `[MPT22]`, de `docs/rag/fuentes.md`.

## Fichas

| Id | Título | Tipo |
|---|---|---|
| F1 | Fuga de aire por las purgas del secador | avería |
| F2 | Fuga de aire en la tubería de los consumidores | avería |
| F3 | Fuga de aceite del compresor | avería |
| F4 | Arranque tras una parada | no avería |
| F5 | "En carga" con el motor parado | no avería |
| F6 | Registro congelado | no avería |
| F7 | Carga casi permanente sin firma de avería | sin explicar |
| F8 | Qué significa cada señal | glosario |

**F8 no es un fichero:** `knowledge.py` la genera a partir de `SIGNAL_INFO` (`src/config.py`), para no copiar la descripción de las señales en dos sitios.

