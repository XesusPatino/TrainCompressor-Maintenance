# Fichas de la base de conocimiento

Una ficha por avería, o por situación que explica una falsa alarma. Es lo que el asistente busca y lo que muestra al operario. Plan completo en `src/rag/plan_rag.md`; el código que las lee es `src/rag/knowledge.py`.

## Formato

Una cabecera entre dos líneas `---`:

| Campo | Qué es |
|---|---|
| `id` | `F1`, `F2`… Coincide con el principio del nombre del fichero |
| `titulo` | Nombre corto de la avería o situación |
| `tipo` | `averia`, `no_averia` o `sin_explicar` |
| `senales` | Señales del dataset relacionadas, separadas por comas |
| `revisada` | `no` hasta que el autor la revise; después, `sí` |

Y cinco secciones, en este orden, cada una con viñetas (`- `):

1. `## Qué es`
2. `## Cómo se ve en las señales`
3. `## Qué comprobar`
4. `## Gravedad`
5. `## Casos documentados`

## Una sola regla

**Cada viñeta cita al menos una fuente** con su identificador entre corchetes, por ejemplo `[MPT22]`. Los identificadores están en `docs/rag/fuentes.md`. Si una viñeta no tiene fuente, o cita una que no está en el catálogo, la ficha no se carga.

Dos matices de redacción:

- Cuando se relaciona una firma de las señales con un componente, se dice **«compatible con»**, nunca «es»: ninguna fuente asigna un componente a las averías de MetroPT-3.
- «Qué comprobar» sale de manuales de **instalaciones industriales de aire comprimido**, no de un procedimiento ferroviario. La respuesta del asistente lo avisa.

Cada viñeta es un **fragmento**: la unidad que indexan los buscadores. Por eso cada una se escribe como una frase que se entiende sola.

## Fichas

| Id | Título | Tipo |
|---|---|---|
| F1 | Fuga de aire por las purgas del secador | avería |
| F2 | Fuga de aire en la tubería de los consumidores | avería |
| F3 | Fuga de aceite del compresor | avería |
| F4 | Arranque tras una parada | no avería |
| F5 | «En carga» con el motor parado | no avería |
| F6 | Caída del bloque de señales digitales | no avería |
| F7 | Carga casi permanente sin firma de avería | sin explicar |
| F8 | Qué significa cada señal | glosario |

**F8 no es un fichero:** `knowledge.py` la genera a partir de `SIGNAL_INFO` (`src/config.py`), para no copiar la descripción de las señales en dos sitios.
