---
id: F6
titulo: Caída del bloque de señales digitales
tipo: no_averia
senales: COMP, DV_eletric, Towers, MPG, LPS, Pressure_switch, Oil_level, Caudal_impulses
revisada: no
---

## Qué es

- Es un fallo momentáneo de la adquisición de datos: las ocho señales digitales leen 0 a la vez, durante 40 segundos como mucho. [NB03]
- No es un estado del compresor: con todas a 0 las señales se contradicen, y en el 37 % de esos casos el motor está a corriente de carga. [NB03]

## Cómo se ve en las señales

- Las ocho señales digitales a 0 en la misma muestra, mientras las analógicas siguen dando valores. [NB03]

## Qué comprobar

- Nada en el compresor: es un problema de los datos, y el sistema ya anula estas caídas antes de calcular las variables. [NB03]
- Si se repiten a menudo, el sistema de adquisición: el 36 % de todas las caídas se concentró en el bloque del 22 al 25 de junio. [NB03]

## Gravedad

- Baja: no afecta al compresor. Sin corregirla, una avería de carga continua salía troceada en varias alarmas. [NB03]

## Casos documentados

- En MetroPT-3 hay 10.226 muestras con esta caída (el 0,67 % del registro), concentradas en junio. [NB03]
