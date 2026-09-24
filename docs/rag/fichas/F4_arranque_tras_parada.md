---
id: F4
titulo: Arranque tras una parada
tipo: no_averia
subsistema: Compresor
senales: DV_eletric, Motor_current, TP3, Reservoirs
categoria_sql:
estado: borrador
validado_por:
fecha_validacion:
---

## Descripción

- Al arrancar tras una parada, el compresor trabaja sin parar hasta recargar los depósitos, y durante la recarga la presión es baja. En los 158 arranques normales tras más de una hora parado, esa primera racha en carga dura 4 minutos de mediana y 10 en el percentil 90. [NB04]

## Firma observable

- Alarma en los primeros minutos de un tramo continuo de registro, con el ciclo de trabajo como motivo principal. [NB05] [NB06]
- Efecto de borde de las variables de ciclo: el primer ciclo de un tramo no cuenta como arranque, y en el minuto 14 las ventanas de una hora solo tienen 15 minutos de historia. Por eso un arranque normal puede parecer carga sostenida. [NB06]
- Lo que separa un arranque normal del arranque averiado del 17 de julio es la duración de la carga continua: 55 minutos en la primera racha, frente a 4 de mediana y 10 en el percentil 90 de los normales. [NB04]

## Casos documentados

- Detector no supervisado deslizante (Isolation Forest), junio-julio: 24 de sus 29 falsas alarmas son arranques tras una parada, y dispara en el 32 % de los arranques normales (26 de 82). En las 24, el grupo principal de la explicación es el ciclo de trabajo. [NB05] [NB06]
- El Random Forest no da ninguna falsa alarma en arranques: su probabilidad mediana en el arranque es 0,005, y la máxima, 0,67, por debajo del umbral de 0,70. [NB06]

## Consecuencias documentadas

- Las 24 alarmas de arranque del detector deslizante no coinciden con ninguna ventana de fallo del informe del experto; por eso cuentan como falsas. [NB05] [DSAA21]

## Gravedad

- PENDIENTE: que una alarma de arranque no requiera intervención es la lectura de los datos; como instrucción operativa, la tiene que validar el autor.

## Qué comprobar

- PENDIENTE: {puesto_mando,tecnico,maquinista} qué comprobar para confirmar que es un arranque y no una avería (p. ej. si la carga continua supera lo habitual). Lo tiene que validar el autor.

## Nivel de evidencia

- Verificado en MetroPT-3 con los datos del proyecto. [NB04] [NB05] [NB06]
