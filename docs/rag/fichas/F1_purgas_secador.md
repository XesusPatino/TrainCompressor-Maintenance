---
id: F1
titulo: Fuga de aire por las purgas del secador
tipo: averia
senales: DV_pressure, DV_eletric, TP3, LPS, Motor_current
revisada: no
---

## Qué es

- El secador de aire tiene dos torres: mientras una seca el aire comprimido, la otra se regenera con aire ya seco, que después se expulsa por la purga. [DOE-SB]
- En un secador de doble torre sin calor, el aire de purga es del orden del 15 al 20 % de la capacidad nominal del secador: el propio secador consume aire comprimido. [CAC-DRY]
- En el caso documentado de 2022 falló la válvula piloto neumática que abre las purgas del secador, y el aire escapaba con el compresor trabajando. [MPT22]
- `DV_pressure` mide la presión que se genera cuando las torres del secador descargan el agua; con el compresor en carga debe valer cero. [UCI-DD]

## Cómo se ve en las señales

- En MetroPT-3, las averías de firma A (episodios 1 a 13 del informe del experto) tienen `DV_pressure` entre 1,4 y 2,4 bar con el compresor en carga, frente a unos 0 bar en operación normal. [NB01] [DSAA21]
- En la firma A el compresor no para de trabajar, pero el panel mantiene la presión y el presostato de baja (`LPS`) no se activa. [NB01]
- Una `DV_pressure` alta en carga es compatible con aire que escapa por la descarga de las torres, pero es una hipótesis: ninguna fuente asigna un componente a las averías de MetroPT-3. [NB01] [MPT22]
- En el caso de 2022 hubo además grandes caídas de presión y se activó `LPS`: esta avería también puede verse como una pérdida de presión. [MPT22]
- En las alarmas de firma A, los motivos del modelo son el ciclo de trabajo y `DV_pressure`, a veces con la presión del panel o la temperatura del aceite. [NB05]

## Qué comprobar

- Las purgas y trampas de condensado: una trampa atascada en abierto deja escapar aire comprimido, y atascada en cerrado arrastra el condensado aguas abajo, donde puede dañar otros componentes. [DOE-SB] [CAC-F5]
- El estado del secador: secadores, postenfriadores y separadores se limpian y mantienen según las especificaciones del fabricante. [CAC-F5]
- Las fugas se localizan con un detector acústico de ultrasonidos, que reconoce el silbido del aire, o con agua jabonosa aplicada con una brocha en las zonas sospechosas. [DOE-T3]

## Gravedad

- Alta: las tres averías de MetroPT-3 con parte de mantenimiento que tienen la firma A (UCI #1 a #3) figuran en los partes con gravedad «high stress». [UCI-DD] [NB01]
- La unidad de producción de aire no tiene redundancia, y su avería obliga a retirar el tren para repararlo. [MPT22]
- La operadora pide detectar la avería al menos 2 horas antes de que el tren deje de estar operativo, para retirarlo de la vía con seguridad. [MPT22]
- En el caso de 2022 de esta avería, el compresor compensó la pérdida de aire y el tren siguió en servicio hasta que la válvula volvió a funcionar. [MPT22]

## Casos documentados

- MetroPT (2022), en una unidad del mismo tipo de la misma operadora: el 23/03/2022, entre las 12:00 y las 14:00, grandes caídas de presión y alarma de baja presión (`LPS`); la unidad se estabilizó después de las 15:00. [MPT22]
- En MetroPT-3 ninguna avería tiene el componente identificado. [DSAA21] [UCI-DD]
