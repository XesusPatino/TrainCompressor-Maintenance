---
id: F6
titulo: Registro congelado
tipo: no_averia
senales: TP2, TP3, H1, DV_pressure, Reservoirs, Motor_current, Oil_temperature, COMP, DV_eletric, Towers, MPG, LPS, Pressure_switch, Oil_level, Caudal_impulses
revisada: no
---

## Qué es

- Es un fallo del registro de datos, no del compresor: durante horas, el registro repite la misma lectura una y otra vez. [NB01]
- En MetroPT-3 pasa en nueve tramos, unas 170 horas en total; el más largo dura 62 horas seguidas. [NB01]

## Cómo se ve en las señales

- Las siete señales analógicas (presiones, corriente del motor y temperatura del aceite) repiten exactamente el mismo valor en 30 lecturas seguidas o más. Con datos reales, nunca se repite más de una lectura seguida. [NB01]
- Las lecturas llegan cada 12 segundos en lugar de cada 10, las torres del secador no se turnan, y una de cada cinco lecturas sale con las ocho señales digitales a cero a la vez. [NB01]
- La lectura repetida puede ser cualquiera: el compresor parado, en vacío, en carga o incluso una imposible, con la válvula de salida en carga y el compresor sin admisión. [NB01]

## Qué comprobar

- Nada en el compresor: hay que revisar el sistema que registra los datos. [NB01]
- Mientras dure, las señales no dicen nada del estado real del compresor: hay que esperar a que vuelvan a llegar lecturas reales antes de sacar conclusiones. [NB01]

## Gravedad

- Baja para el compresor, que no se ve afectado. Pero mientras dura, una avería real pasaría desapercibida, porque no hay datos. [NB01]

## Casos documentados

- Los dos periodos de carga «sin explicación» de MetroPT-3, del 20 al 21 de abril y del 22 al 25 de junio, son tramos congelados: el registro repite una lectura en carga o una contradictoria. [NB01]
- Las 10.226 lecturas con las ocho digitales a cero a la vez (el 0,67 % del registro), que se tenían por caídas sueltas del bloque digital, están todas dentro de estos tramos. [NB01]
