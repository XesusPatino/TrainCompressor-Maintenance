---
id: F7
titulo: Carga casi permanente sin firma de avería
tipo: sin_explicar
senales: DV_eletric, Motor_current, DV_pressure, TP3, LPS, Oil_temperature
revisada: no
---

## Qué es

- El compresor pasa horas casi siempre en carga, pero sin la firma A (`DV_pressure` normal) ni la B (`TP3` normal y `LPS` inactivo), y ninguna fuente registra una avería en ese periodo. [NB03] [DSAA21]
- Las fugas aumentan el tiempo que el compresor pasa trabajando. [DOE-T3]

## Cómo se ve en las señales

- Del 22 de junio a las 15:40 al 25 de junio a las 05:34 (62 horas): al menos un 79 % del tiempo en carga, `DV_pressure` normal, `TP3` en 8,51 bar y `LPS` inactivo. [NB03]
- El Random Forest se queda en una probabilidad de 0,60, por debajo del umbral de 0,70: la corriente de carga empuja hacia la alarma, y `DV_pressure` y el aceite la frenan. [NB06]

## Qué comprobar

- La causa no se conoce. Como las fugas hacen trabajar más al compresor, se puede empezar por las zonas de fuga habituales: acoplamientos, mangueras, racores, uniones de tubería, válvulas y reguladores. [DOE-T3]

## Gravedad

- Sin determinar: puede ser una avería no documentada o un régimen de operación distinto. [NB03]

## Casos documentados

- El bloque del 22 al 25 de junio: el informe del experto cubre junio y no tiene ninguna ventana en esas fechas. [NB03] [DSAA21]
- Otra zona sin etiqueta: del 20/04 a las 05:51 al 21/04 a las 01:16, casi 20 horas en carga continua justo después de la reparación de la avería UCI #1. [CFG]
