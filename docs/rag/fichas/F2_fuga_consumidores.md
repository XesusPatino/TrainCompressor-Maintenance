---
id: F2
titulo: Fuga de aire en la tubería de los consumidores
tipo: averia
subsistema: Panel neumático
senales: TP3, Reservoirs, LPS, DV_pressure, DV_eletric, Motor_current
categoria_sql: fugas_aire
estado: borrador
validado_por:
fecha_validacion:
---

## Descripción

- Fuga de aire en una tubería que alimenta a varios consumidores del sistema, como los frenos o la suspensión. [MPT22]
- Uno de los consumidores de la unidad de producción de aire es la suspensión secundaria, que mantiene la altura del vehículo sea cual sea el número de pasajeros. [MPT22]
- `LPS` se activa cuando la presión baja de 7 bar. [UCI-DD]

## Firma observable

- En MetroPT-3, los episodios 14 a 16 del informe del experto (firma B, julio) tienen `DV_pressure` normal, `TP3` con mínimos de 1,2 a 5,9 bar y `LPS` activo entre el 30 % y el 100 % del tiempo. [NB03] [DSAA21]
- Relacionar la firma B con esta ficha es una hipótesis: el caso de 2022 de la avería del secador (F1) también produjo caídas de presión con `LPS`, así que la firma B es compatible con las dos. [MPT22] [NB03]
- El Random Forest no usa `LPS` y apenas usa `TP3`: sus motivos SHAP en las alarmas de firma B son solo el ciclo de trabajo y la corriente del motor. La firma B se reconoce en las señales, no en la explicación del modelo. [NB06]

## Casos documentados

- MetroPT (2022), avería 1, en una unidad del mismo tipo de la misma operadora: del 28/02/2022 a las 21:53 al 01/03/2022 a las 02:00. Tubería reventada y caída catastrófica de presión hacia las 23:00. [MPT22]
- En MetroPT-3 no hay ningún caso con el componente identificado. [DSAA21] [UCI-DD]

## Consecuencias documentadas

- En el caso de 2022 se clasificó como avería grave y el tren tuvo que retirarse de la operación. [MPT22]
- La unidad de producción de aire no tiene redundancia: su avería supone la retirada inmediata del tren para repararlo. [MPT22]
- En una instalación industrial, las fugas hacen caer la presión del sistema. [DOE-SB] [DOE-T3]

## Gravedad

- PENDIENTE: el caso documentado se clasificó como avería grave con retirada del tren. Falta que el autor decida si eso se generaliza a toda alarma compatible con esta ficha.

## Qué comprobar

- {tecnico} Borrador desde una fuente industrial, no ferroviaria: las zonas de fuga más comunes son acoplamientos, mangueras, tubos, racores, uniones de tubería y reguladores de presión. [DOE-SB] [DOE-T3]
- PENDIENTE: {puesto_mando} qué hacer al recibir la alarma.
- PENDIENTE: {maquinista} qué hacer al recibir la alarma.

## Nivel de evidencia

- Avería documentada en otra unidad del mismo tipo (2022). Su correspondencia con la firma B de MetroPT-3 no está determinada: la firma es compatible también con F1. [MPT22] [NB03]
