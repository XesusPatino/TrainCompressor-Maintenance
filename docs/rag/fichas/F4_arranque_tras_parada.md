---
id: F4
titulo: Arranque tras una parada
tipo: no_averia
senales: DV_eletric, Motor_current, TP3, Reservoirs
revisada: no
---

## Qué es

- Al arrancar tras una parada, el compresor trabaja sin parar hasta recargar los depósitos. En los arranques normales tras más de una hora parado, esa primera carga continua dura 4 minutos de mediana y 10 en el percentil 90. [NB03]
- Un arranque normal no es una avería, pero una avería puede empezar en un arranque: el 17 de julio el tren volvió a funcionar ya averiado, y ese arranque es un episodio del informe del experto. [NB03] [DSAA21]

## Cómo se ve en las señales

- La alarma salta en los primeros minutos de un tramo de registro, con el ciclo de trabajo como motivo principal. [NB04] [NB05]
- Al empezar un tramo, las variables de ciclo de una hora solo tienen 15 minutos de historia y el primer ciclo no cuenta como arranque, así que un arranque normal puede parecer carga continua. [NB05]
- El arranque averiado del 17 de julio tuvo 55 minutos seguidos en carga, frente a 4 de mediana y 10 en el percentil 90 de los arranques normales. [NB03]

## Qué comprobar

- Cuánto dura la carga continua desde el arranque: en los arranques normales no pasa de unos 10 minutos (percentil 90), y una carga mucho más larga, como los 55 minutos del 17 de julio, hay que tratarla como una posible avería. [NB03]

## Gravedad

- Baja si la carga continua dura lo habitual: 27 de las 31 falsas alarmas del detector no supervisado fueron arranques normales, sin ninguna avería registrada. [NB04] [DSAA21]
- El modelo supervisado no dio ninguna falsa alarma en arranques: en los arranques normales, su probabilidad tiene mediana 0 y no pasa de 0,16. [NB05]

## Casos documentados

- Detector no supervisado deslizante, junio-julio: 27 de sus 31 falsas alarmas son arranques tras una parada, y dispara en el 35 % de los arranques normales (29 de 83). [NB04]
