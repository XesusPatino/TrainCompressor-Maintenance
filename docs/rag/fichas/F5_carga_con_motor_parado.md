---
id: F5
titulo: «En carga» con el motor parado
tipo: no_averia
subsistema: Compresor
senales: DV_eletric, Motor_current
categoria_sql:
estado: borrador
validado_por:
fecha_validacion:
---

## Descripción

- `DV_eletric` es la señal de la válvula de salida del compresor: activa en carga, inactiva con el compresor parado o en vacío. [UCI-DD]
- `Motor_current` debería estar cerca de 0 A con el compresor parado, de 4 A en vacío y de 7 A en carga. [UCI-DD]
- Con `DV_eletric` activa y el motor a unos 0 A, las dos señales se contradicen: la válvula dice «en carga» y el motor está parado. [NB04] [UCI-DD]

## Firma observable

- `DV_eletric` activa y `Motor_current` en torno a 0,02 A, frente a los 5,70 A habituales en carga. [NB04]

## Casos documentados

- Regla `pct_carga_60min >= 50`, junio-julio: en 3 de sus 4 falsas alarmas genuinas, `DV_eletric` lee «en carga» con el motor parado. En la cuarta, el motor está a corriente de vacío. [NB04]
- El Random Forest no dispara en ninguna de las cuatro: su probabilidad máxima en ellas está entre 0,06 y 0,29. La corriente del motor es uno de los tres frenos que lo evitan. [NB06]

## Consecuencias documentadas

- No coincide con ninguna ventana de fallo del informe del experto. [NB04] [DSAA21]

## Gravedad

- PENDIENTE: la causa física de la contradicción entre las dos señales no está determinada.

## Qué comprobar

- PENDIENTE: {tecnico} qué revisar para explicar que la válvula marque carga con el motor parado. Ninguna fuente lo trata.
- PENDIENTE: {puesto_mando,maquinista} qué hacer ante esta alarma.

## Nivel de evidencia

- Verificado en MetroPT-3 con los datos del proyecto; causa sin determinar. [NB04] [NB06]
