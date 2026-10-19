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
| F6 | Registro congelado | no avería |
| F7 | Carga casi permanente sin firma de avería | sin explicar |
| F8 | Qué significa cada señal | glosario |

**F8 no es un fichero:** `knowledge.py` la genera a partir de `SIGNAL_INFO` (`src/config.py`), para no copiar la descripción de las señales en dos sitios.

## Pendiente de la revisión del autor

**Ninguna ficha está revisada todavía** (`revisada: no` en F1-F7). Todas las ha escrito Claude, y los cambios de octubre también. El autor las revisará después del EDA y los modelos, que es lo que está mirando ahora: este apartado recoge qué cambió y qué conviene mirar con más cuidado.

**Cambios del 13/10/2026** (los tramos congelados fuera y XGBoost como modelo de referencia):
- **F6, reescrita entera:** ahora es «Registro congelado» (antes, «Caída del bloque de señales digitales», que resultó ser parte de los tramos congelados).
- **F7, reescrita:** sus dos casos documentados eran tramos congelados. Ahora cita los días 12 y 29 de marzo.
- **F1, F2, F4 y F5:** cifras y frases puestas al día con XGBoost.
- **Pregunta P25** de la evaluación: espera F6 en lugar de F7 (nota en `docs/rag/evaluacion/preguntas_autor.md`).

**Cambios del 19/10/2026** (los fallos que se habían detectado al revisar el proyecto):
- **F1, gravedad:** empieza por la gravedad de los partes de UCI («high stress»), y la frase «la unidad no tiene redundancia» es ahora idéntica a la de F2 y F3, para que la respuesta no la repita.
- **F3:** añadido que `Oil_level` está activa el 91 % del tiempo y no sirve como indicador.
- **F4:** ya no dice que ninguna alarma de arranque fue avería (el 17 de julio lo fue), y no da el número de arranques normales, que depende de cómo se cuenten los huecos cortos del registro.
- **F8 (`SIGNAL_INFO`):** `Reservoirs` es «la presión de los depósitos, que están aguas abajo del panel», y no «presión aguas abajo de los depósitos» (ver `docs/rag/fuentes.md`).

**Para mirar con más cuidado:**
- **El efecto de F6 y F7 en el asistente.** «Cómo se ve» de F7 repite el vocabulario de «todo normal» de las descripciones de alarma, y por eso F7 sale primera en casi todas. Con las fichas nuevas, la búsqueda por palabras acierta menos. No se ha retocado para recuperar las cifras, porque sería ajustar las fichas a la evaluación.
- **F3 habla de «compresor de tornillo»** (con fuente `DOE-SB`), y ninguna fuente dice de qué tipo es el compresor de MetroPT-3.
- **El umbral de «no lo sé»**: el sistema usa 0,36, y con las fichas nuevas el mismo método da 0,44. La decisión es del autor.
