---
id: F6
titulo: Caída del bloque de señales digitales
tipo: no_averia
subsistema: Adquisición de datos
senales: COMP, DV_eletric, Towers, MPG, LPS, Pressure_switch, Oil_level, Caudal_impulses
categoria_sql:
estado: borrador
validado_por:
fecha_validacion:
---

## Descripción

- Fallo momentáneo de la adquisición: las ocho señales digitales leen 0 a la vez, en ráfagas de una a cuatro muestras (40 segundos como mucho). [NB03]
- No es un estado físico del compresor: con todas a 0, `COMP` indicaría que admite aire y `DV_eletric` que no comprime, y en el 37 % de esos casos el motor está a corriente de carga. [NB03]

## Firma observable

- Las ocho señales digitales a 0 en la misma muestra, mientras las analógicas siguen dando valores. [NB03]

## Casos documentados

- En MetroPT-3: 10.226 muestras (0,67 % del registro), concentradas en junio; el 36 % cae en el bloque del 22 al 25 de junio. [NB03]
- Tratadas como ceros, partían las rachas de carga: `racha_carga >= 60` daba 32 alarmas en abril-julio en lugar de 13. El pipeline las anula antes de calcular las variables (`mask_digital_dropouts()`). [NB03]

## Consecuencias documentadas

- No afecta al compresor. Afecta a los datos: sin corregirla, una avería de carga continua sale troceada en varias alarmas. [NB03]

## Gravedad

- PENDIENTE: a quién se comunica un fallo de adquisición es una decisión operativa que tiene que validar el autor.

## Qué comprobar

- PENDIENTE: {tecnico} qué revisar en el sistema de adquisición. Ninguna fuente lo trata.
- PENDIENTE: {puesto_mando,maquinista} qué hacer ante esta alarma.

## Nivel de evidencia

- Verificado en MetroPT-3 con los datos del proyecto. [NB03]
