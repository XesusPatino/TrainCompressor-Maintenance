---
id: F2
titulo: Fuga de aire en la tubería de los consumidores
tipo: averia
senales: TP3, Reservoirs, LPS, DV_pressure, DV_eletric, Motor_current
revisada: no
---

## Qué es

- Fuga de aire en una tubería que alimenta a varios consumidores del tren, como los frenos o la suspensión. [MPT22]
- Uno de los consumidores de la unidad de producción de aire es la suspensión secundaria, que mantiene la altura del vehículo sea cual sea el número de pasajeros. [MPT22]
- `LPS` es el presostato de baja presión: se activa cuando la presión baja de 7 bar. [UCI-DD]
- Las fugas hacen fluctuar la presión del sistema y obligan al compresor a trabajar más tiempo, lo que acorta la vida del equipo. [DOE-T3]

## Cómo se ve en las señales

- En MetroPT-3, las averías de firma B (episodios 14 a 16, en julio) tienen `DV_pressure` normal, la presión del panel (`TP3`) con mínimos de 1,2 a 5,9 bar y `LPS` activo entre el 30 % y el 100 % del tiempo. [NB01] [DSAA21]
- Una caída de presión con `LPS` activo es compatible con esta avería, pero también con la del secador (F1), que en 2022 produjo caídas de presión con `LPS`. [MPT22] [NB01]
- El modelo no usa `LPS`, y `TP3` la usa como en la firma A, así que en la firma B le resta: en estas alarmas sus motivos son el ciclo de trabajo y la corriente del motor, y la firma B se reconoce mirando las señales. [NB05]

## Qué comprobar

- Las zonas de fuga más habituales: acoplamientos, mangueras, tubos, racores, uniones de tubería, desconexiones rápidas, válvulas, bridas y reguladores. [DOE-T3]
- Las líneas de aire, sobre todo las uniones, además de abrazaderas, válvulas, mangueras, reguladores, filtros y conexiones de manómetros. [CAC-F5]
- Las fugas se localizan con un detector acústico de ultrasonidos, que reconoce el silbido del aire, o con agua jabonosa aplicada con una brocha en las zonas sospechosas. [DOE-T3]
- Si hay varias fugas, conviene reparar primero las más grandes. [DOE-T3]

## Gravedad

- Alta: en el caso documentado de 2022, la tubería reventó, la presión cayó de forma catastrófica y el tren tuvo que retirarse de la operación. [MPT22]
- La unidad de producción de aire no tiene redundancia, y su avería obliga a retirar el tren para repararlo. [MPT22]
- La operadora pide detectar la avería al menos 2 horas antes de que el tren deje de estar operativo, para retirarlo de la vía con seguridad. [MPT22]

## Casos documentados

- MetroPT (2022), en una unidad del mismo tipo de la misma operadora: del 28/02/2022 a las 21:53 al 01/03/2022 a las 02:00, con una tubería reventada y una caída catastrófica de presión hacia las 23:00. [MPT22]
- En MetroPT-3 ninguna avería tiene el componente identificado. [DSAA21] [UCI-DD]
