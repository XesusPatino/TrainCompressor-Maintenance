---
id: F4
titulo: Arranque tras una parada
tipo: no_averia
senales: DV_eletric, Motor_current, TP3, Reservoirs
revisada: no
---

## Qué es

- Al arrancar tras una parada, el compresor trabaja sin parar hasta recargar los depósitos. En los 158 arranques normales tras más de una hora parado, esa primera carga continua dura 4 minutos de mediana y 10 en el percentil 90. [NB04]
- Las alarmas de arranque no coinciden con ninguna avería del informe del experto: es el funcionamiento normal al volver a poner la unidad en marcha. [NB05] [DSAA21]

## Cómo se ve en las señales

- La alarma salta en los primeros minutos de un tramo de registro, con el ciclo de trabajo como motivo principal. [NB05] [NB06]
- Al empezar un tramo, las variables de ciclo de una hora solo tienen 15 minutos de historia y el primer ciclo no cuenta como arranque, así que un arranque normal puede parecer carga continua. [NB06]
- El arranque averiado del 17 de julio tuvo 55 minutos seguidos en carga, frente a 4 de mediana y 10 en el percentil 90 de los arranques normales. [NB04]

## Qué comprobar

- Cuánto dura la carga continua desde el arranque: en los arranques normales no pasa de unos 10 minutos (percentil 90), y una carga mucho más larga, como los 55 minutos del 17 de julio, hay que tratarla como una posible avería. [NB04]

## Gravedad

- Baja si la carga continua dura lo habitual: 24 de las 29 falsas alarmas del detector no supervisado fueron arranques normales, sin ninguna avería registrada. [NB05] [DSAA21]
- El Random Forest no dio ninguna falsa alarma en arranques: su probabilidad mediana en el arranque es 0,005. [NB06]

## Casos documentados

- Detector no supervisado deslizante, junio-julio: 24 de sus 29 falsas alarmas son arranques tras una parada, y dispara en el 32 % de los arranques normales (26 de 82). [NB05]
