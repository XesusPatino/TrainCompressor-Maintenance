---
id: F7
titulo: Carga casi permanente sin firma de avería
tipo: sin_explicar
subsistema: Compresor
senales: DV_eletric, Motor_current, DV_pressure, TP3, LPS, Oil_temperature
categoria_sql:
estado: borrador
validado_por:
fecha_validacion:
---

## Descripción

- El compresor pasa horas casi siempre en carga, pero sin la firma A (`DV_pressure` normal) ni la B (`TP3` normal y `LPS` inactivo), y ninguna fuente registra una avería en ese periodo. [NB03] [DSAA21]

## Firma observable

- Del 22 de junio a las 15:40 al 25 de junio a las 05:34 (62 h): al menos un 79 % del tiempo en carga, `DV_pressure` normal, `TP3` en 8,51 bar y `LPS` inactivo. [NB03]
- El Random Forest se queda en una probabilidad de 0,60, por debajo del umbral de 0,70: la corriente de carga real (5,58 A) empuja hacia la alarma, y `DV_pressure` y el aceite (1 °C por debajo de su referencia) frenan. [NB06]

## Casos documentados

- El bloque del 22-25 de junio, analizado en detalle. El informe del experto cubre junio y no tiene ninguna ventana en esas fechas. [NB03] [DSAA21]
- Hay otra zona sin etiqueta, del 20/04 a las 05:51 al 21/04 a las 01:16: carga continua justo después de la intervención de la avería UCI #1. No se ha analizado con el mismo detalle. [CFG]

## Consecuencias documentadas

- PENDIENTE: no hay ninguna consecuencia registrada.

## Gravedad

- PENDIENTE: sin explicación. Puede ser una avería no documentada o un régimen de operación distinto; el asistente debe decir que no se sabe.

## Qué comprobar

- PENDIENTE: {puesto_mando,tecnico,maquinista} ninguna fuente explica este comportamiento.

## Nivel de evidencia

- Observado en MetroPT-3; causa desconocida. [NB03]
