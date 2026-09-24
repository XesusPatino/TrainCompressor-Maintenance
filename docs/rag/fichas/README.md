# Fichas de modo de fallo (capa 1 de la base de conocimiento)

Una ficha por avería, o por situación que explica una falsa alarma. Es el núcleo curado del asistente: los documentos de `docs/rag/fuentes/` respaldan y amplían, pero lo que llega al usuario sale de aquí. Plan completo en `src/rag/plan_rag.md`.

`src/rag/knowledge.py` carga y valida estas fichas. **Una ficha que no pasa la validación no se carga.**

## Formato

Cabecera entre dos líneas `---`, con un campo `clave: valor` por línea:

| Campo | Valores |
|---|---|
| `id` | `F1`, `F2`… Coincide con el prefijo del nombre del fichero |
| `titulo` | Texto libre |
| `tipo` | `averia` · `no_averia` · `sin_explicar` |
| `subsistema` | Uno de `SUBSYSTEM_ORDER` (`src/config.py`) o `Adquisición de datos` |
| `senales` | Señales del dataset, separadas por comas; deben existir en `SIGNAL_INFO` |
| `categoria_sql` | Categoría de `Base_Conocimiento_RAG`, o vacío si hay que ampliar la restricción del esquema (bloque B7) |
| `estado` | `borrador` · `validada` |
| `validado_por`, `fecha_validacion` | Vacíos hasta que el autor valide la ficha (decisión D2) |

Después, siete secciones `##`, todas obligatorias y en este orden:

1. `## Descripción`
2. `## Firma observable`
3. `## Casos documentados`
4. `## Consecuencias documentadas`
5. `## Gravedad`
6. `## Qué comprobar`
7. `## Nivel de evidencia`

## Reglas

- **Cada viñeta (`- `) cita al menos una fuente** con su identificador entre corchetes, p. ej. `[MPT22]`, **o empieza por `PENDIENTE:`**. Los identificadores válidos son los de `docs/rag/fuentes.md`. El cargador rechaza la ficha si una viñeta no cumple ninguna de las dos cosas.
- **`PENDIENTE:`** marca lo que ninguna fuente respalda todavía. El asistente no lo muestra: en su lugar responde «consultar al técnico».
- **Perfiles (decisión D1).** Cada viñeta de `## Qué comprobar` empieza con los perfiles a los que va dirigida, entre llaves: `{tecnico}`, `{puesto_mando}`, `{maquinista}`, o varios separados por comas. Una viñeta sin perfiles no es válida.
- **Solo `estado: validada` llega a la respuesta final.** Las fichas en `borrador` sí participan en la evaluación de la recuperación, que mide si se encuentra la ficha correcta, no si su contenido es definitivo.
- **Lenguaje:** «compatible con», nunca «es», cuando se relaciona una firma observada con un componente. Ver `investigacion_rag.md`, sección del hallazgo clave.

## Fichas

| Id | Título | Tipo | Estado |
|---|---|---|---|
| F1 | Fuga de aire por las purgas del secador | avería | borrador |
| F2 | Fuga de aire en la tubería de los consumidores | avería | borrador |
| F3 | Fuga de aceite del compresor | avería | borrador |
| F4 | Arranque tras una parada | no avería | borrador |
| F5 | «En carga» con el motor parado | no avería | borrador |
| F6 | Caída del bloque de señales digitales | no avería | borrador |
| F7 | Carga casi permanente sin firma de avería | sin explicar | borrador |
