---
id: F1
titulo: Fuga de aire por las purgas del secador
tipo: averia
subsistema: Torres secadoras
senales: DV_pressure, DV_eletric, TP3, LPS, Motor_current
categoria_sql: purgas_secadores
estado: borrador
validado_por:
fecha_validacion:
---

## Descripción

- Fallo de la válvula piloto neumática que abre los conductos de purga del secador mientras el compresor trabaja: el aire comprimido escapa por las purgas. [MPT22]
- `DV_pressure` mide la presión debida a la caída de presión que se produce cuando las torres del secador descargan; con el compresor en carga debe valer cero. [UCI-DD]
- En instalaciones industriales, las purgas de condensado abiertas están entre las zonas de fuga más comunes. [DOE-SB] [DOE-T3]

## Firma observable

- En MetroPT-3, los episodios 1 a 13 del informe del experto (firma A) tienen `DV_pressure` en carga entre 1,36 y 2,43 bar, frente a −0,02 bar en operación normal; el panel mantiene la presión y `LPS` no se activa. [NB03] [DSAA21]
- Relacionar la firma A con esta ficha es una hipótesis: `DV_pressure` distinta de cero en carga es compatible con aire escapando por la descarga de las torres, pero ninguna fuente asigna un componente a los episodios de MetroPT-3. [NB03] [MPT22]
- En el caso documentado de 2022 hubo grandes caídas de presión y se activó `LPS`: esta avería también puede presentarse con pérdida de presión, no solo con la firma A. [MPT22]
- Los motivos SHAP de las alarmas de firma A son el ciclo de trabajo y `DV_pressure` (entre 1,4 y 2,1 bar en los 15 primeros minutos), a veces con la corriente del motor. [NB06]

## Casos documentados

- MetroPT (2022), avería 2, en una unidad del mismo tipo de la misma operadora: ventana del 23/03/2022, de 14:54 a 15:24. Entre las 12:00 y las 14:00, grandes caídas de presión y alarma de baja presión para el maquinista (`LPS`); el compresor intenta compensar. Tras las 15:00 la unidad se estabiliza al volver la válvula piloto a su patrón normal. [MPT22]
- En MetroPT-3 no hay ningún caso con el componente identificado. [DSAA21] [UCI-DD]

## Consecuencias documentadas

- En el caso de 2022, el tren siguió en servicio. [MPT22]
- La unidad de producción de aire no tiene redundancia: su avería supone la retirada inmediata del tren para repararlo. [MPT22]
- En una instalación industrial, una fuga obliga al compresor a funcionar más tiempo y acorta la vida de casi todo el equipo, incluido el propio compresor. [DOE-SB]

## Gravedad

- PENDIENTE: el único caso documentado siguió en servicio, pero la misma fuente afirma que la avería de la unidad obliga a retirar el tren. Tiene que decidirlo el autor al validar la ficha.

## Qué comprobar

- {tecnico} Borrador desde una fuente industrial, no ferroviaria: las purgas de condensado y las válvulas de corte abiertas están entre las zonas de fuga más comunes. [DOE-SB] [DOE-T3]
- PENDIENTE: {puesto_mando} qué hacer al recibir la alarma.
- PENDIENTE: {maquinista} qué hacer al recibir la alarma.

## Nivel de evidencia

- Avería documentada en otra unidad del mismo tipo (2022). Su correspondencia con la firma A de MetroPT-3 es una hipótesis física. [MPT22] [NB03]
