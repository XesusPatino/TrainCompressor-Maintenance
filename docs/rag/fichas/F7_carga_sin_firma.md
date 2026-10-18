---
id: F7
titulo: Carga casi permanente sin firma de avería
tipo: sin_explicar
senales: DV_eletric, Motor_current, DV_pressure, TP3, LPS, Oil_temperature
revisada: no
---

## Qué es

- El compresor pasa la mayor parte del tiempo en carga, con el motor a corriente de carga, pero sin la firma A (`DV_pressure` normal) ni la B (`TP3` normal y `LPS` inactivo). [NB01]
- Las fugas aumentan el tiempo que el compresor pasa trabajando. [DOE-T3]

## Cómo se ve en las señales

- Carga casi continua y corriente de carga, con `DV_pressure` normal, `TP3` por encima de 7 bar y `LPS` inactivo. [NB01]
- Puede ser el principio de una avería de firma B: en esa firma, `LPS` solo está activo entre el 30 % y el 100 % del episodio, así que al principio la carga puede verse sin firma. [NB01]

## Qué comprobar

- Seguir las señales: si `TP3` cae o se activa `LPS`, la carga es compatible con la firma B; si sube `DV_pressure`, con la firma A. [NB01]
- Como las fugas hacen trabajar más al compresor, se puede empezar por las zonas de fuga habituales: acoplamientos, mangueras, racores, uniones de tubería, válvulas y reguladores. [DOE-T3]

## Gravedad

- Sin determinar: puede ser el principio de una avería o una demanda de aire mayor de lo habitual. [NB01]

## Casos documentados

- Los dos periodos que se tenían por casos de esta ficha, del 20 al 21 de abril y del 22 al 25 de junio, eran tramos congelados del registro (F6), no carga real. [NB01]
- Los días 12 y 29 de marzo, con carga casi permanente, caen fuera del periodo que cubre el informe del experto: no se sabe si fueron averías. [NB01] [DSAA21]
