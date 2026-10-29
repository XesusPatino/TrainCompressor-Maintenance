---
id: F5
titulo: «En carga» con el motor parado
tipo: no_averia
senales: DV_eletric, Motor_current
---

## Qué es

- `DV_eletric` es la señal de la válvula de salida del compresor: está activa en carga e inactiva con el compresor parado o en vacío. [UCI-DD]
- La corriente del motor debería estar cerca de 0 A con el compresor parado, de 4 A en vacío y de 7 A en carga. [UCI-DD]
- Si la válvula dice «en carga» y el motor está parado, las dos señales se contradicen: el compresor no está comprimiendo aire. [NB05] [UCI-DD]

## Cómo se ve en las señales

- `DV_eletric` activa con la corriente del motor entre 0,02 y 1,18 A de media, frente a los 5,86 A de una carga normal. [NB05]

## Qué comprobar

- Contrastar la señal de la válvula con la corriente del motor: si la corriente está cerca de 0 A, el compresor no está trabajando. [UCI-DD] [NB05]
- En equipos de aire comprimido se han visto sensores que fallan sin avisar; la recomendación es contrastarlos con una medida de referencia o con un equipo calibrado. [CAC-DRY]

## Gravedad

- Baja: no coincide con ninguna avería del informe del experto, y el modelo supervisado no dispara en estos casos (su probabilidad máxima está entre 0,01 y 0,14). [NB05] [DSAA21]

## Casos documentados

- Regla `pct_carga_60min >= 50`, junio-julio: en sus 3 falsas alarmas genuinas (2 de junio, 14 y 31 de julio), `DV_eletric` lee «en carga» con el motor parado o casi. [NB05]
