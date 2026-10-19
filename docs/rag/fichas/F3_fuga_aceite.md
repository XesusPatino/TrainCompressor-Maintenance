---
id: F3
titulo: Fuga de aceite del compresor
tipo: averia
senales: Oil_level, Oil_temperature, Motor_current, TP2
revisada: no
---

## Qué es

- Fuga de aceite en el compresor de la unidad de producción de aire. [MPT22]
- En un compresor de tornillo con inyección de aceite, el aceite lubrica los rodamientos y los rotores, hace de sello y retira la mayor parte del calor de la compresión. [DOE-SB]
- `Oil_level` se activa cuando el nivel de aceite del compresor está por debajo de lo esperado, y `Oil_temperature` es la temperatura del aceite. [UCI-DD]
- Pero en MetroPT-3 `Oil_level` está activa el 91 % del tiempo, y no casa con esa definición: o la ficha del dataset describe la señal al revés, o el aceite estuvo bajo casi todo el periodo. Por eso no sirve como indicador. [NB01]

## Cómo se ve en las señales

- En el caso de 2022, la temperatura del aceite mostró patrones irregulares, señal de un problema en el sistema de aceite. [MPT22]
- En MetroPT-3 no hay ningún caso documentado de esta avería, así que no hay una firma medida en este dataset. [DSAA21] [UCI-DD]
- La temperatura del aceite sube en todas las averías de MetroPT-3, entre 6 y 17 °C por encima de lo normal en su mes: una temperatura alta, por sí sola, no distingue esta avería de una fuga de aire. [NB01]

## Qué comprobar

- El nivel de aceite del compresor: se inspecciona a diario y se rellena o se cambia según las especificaciones del fabricante. [CAC-F5]
- Si hay fugas de aceite en el compresor o en el motor. [CAC-F5]
- La temperatura de trabajo: un equipo que trabaja más caliente de lo especificado necesita servicio, y en los compresores de tornillo lubricados la temperatura de descarga del aire en operación normal está por debajo de 200 °F (unos 93 °C). [DOE-SB]
- El aceite y su filtro se cambian según el fabricante, y se recomienda tomar muestras del aceite para analizarlo. [DOE-SB]

## Gravedad

- Alta: en el caso documentado de 2022, la fuga dañó gravemente el motor del compresor, la presión de aire cayó y el tren tuvo que retirarse de la vía. [MPT22]
- Por diseño, esa unidad no tenía ninguna señal de aceite que avisara al maquinista. [MPT22]
- La unidad de producción de aire no tiene redundancia, y su avería obliga a retirar el tren para repararlo. [MPT22]

## Casos documentados

- MetroPT (2022), en una unidad del mismo tipo de la misma operadora: del 30/05/2022 a las 12:00 al 02/06/2022 a las 06:18. [MPT22]
- El modelo de este proyecto no ha visto nunca esta avería, porque no hay ningún caso en MetroPT-3. [DSAA21] [UCI-DD]
