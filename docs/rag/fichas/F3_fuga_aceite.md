---
id: F3
titulo: Fuga de aceite del compresor
tipo: averia
subsistema: Compresor
senales: Oil_level, Oil_temperature, Motor_current, TP2
categoria_sql: lubricacion
estado: borrador
validado_por:
fecha_validacion:
---

## Descripción

- Fuga de aceite en el compresor de la unidad de producción de aire. [MPT22]
- `Oil_level` se activa cuando el nivel de aceite del compresor está por debajo de lo esperado. [UCI-DD]
- `Oil_temperature` es la temperatura del aceite del compresor. [UCI-DD]

## Firma observable

- En el caso de 2022, la temperatura del aceite mostró patrones irregulares desde las 12:00, y también aparecieron patrones extraños en el sistema de aire. [MPT22]
- En MetroPT-3 no hay ningún caso documentado de esta avería, así que no hay firma medida en este dataset. [DSAA21] [UCI-DD]
- En MetroPT-3, la temperatura del aceite sube en los 16 episodios del experto, entre 6,1 y 17,1 °C por encima de la media normal de su mes. Una temperatura alta del aceite, por sí sola, no distingue esta ficha de una fuga de aire (inferencia de ese dato). [NB03]

## Casos documentados

- MetroPT (2022), avería 3, en una unidad del mismo tipo de la misma operadora: del 30/05/2022 a las 12:00 al 02/06/2022 a las 06:18. [MPT22]

## Consecuencias documentadas

- Por diseño del equipo, no había ningún sistema de señalización relacionado con el aceite que avisara al maquinista. [MPT22]
- La fuga causó daños graves en el motor del compresor; con el compresor inoperativo cayó la presión de aire y el tren tuvo que retirarse de la vía. [MPT22]

## Gravedad

- PENDIENTE: el caso documentado acabó con daños graves y retirada del tren. Falta que el autor decida cómo se traslada a una alarma.

## Qué comprobar

- PENDIENTE: {tecnico} ninguna fuente descargada trata la fuga de aceite de un compresor ferroviario.
- PENDIENTE: {puesto_mando} qué hacer al recibir la alarma.
- PENDIENTE: {maquinista} qué hacer al recibir la alarma.

## Nivel de evidencia

- Avería documentada en otra unidad del mismo tipo (2022). Sin ningún caso en MetroPT-3: el modelo no la ha visto nunca. [MPT22] [DSAA21]
