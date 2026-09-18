# Davari et al. (2021) — DSAA 2021

> Ficha de referencia del paper que contiene la lista completa de ventanas de fallo de MetroPT-3. Resumen propio: no reproduce el texto del artículo. El PDF está en esta misma carpeta, pero **no se versiona** (lo impide su licencia, ver al final).

## Referencia

Davari, N., Veloso, B., Ribeiro, R. P., Pereira, P. M. y Gama, J. (2021). Predictive maintenance based on anomaly detection using deep learning for air production unit in the railway industry. En *2021 IEEE 8th International Conference on Data Science and Advanced Analytics (DSAA)*. IEEE. https://doi.org/10.1109/DSAA53316.2021.9564181

Autores de LIAAD-INESC TEC, el mismo grupo que publica MetroPT-3. Proyecto FailStopper, financiado por la FCT portuguesa.

## Qué hace

Detección de anomalías **no supervisada** sobre la unidad de producción de aire (APU) de un tren de Metro do Porto, con un autoencoder disperso (SAE). Lo compara con un autoencoder variacional (VAE).

- **Datos:** marzo a julio de 2020, 16 señales a 1 Hz, enviadas al servidor por TCP/IP cada cinco minutos. Es la adquisición original, antes del diezmado 10:1 del CSV que publica UCI.
- **Segmentación por ciclo del compresor**, no por ventana fija. Cada ciclo se describe con:
  - *Modelo analógico* (16 variables): 7 intervalos del histograma de `TP3`, 7 de `Motor_current`, tiempo en carga (T_run) y tiempo en vacío (T_idle).
  - *Modelo digital* (9 variables): número de unos de 7 señales digitales, más T_run y T_idle.
- **Anomalía:** error cuadrático de reconstrucción por encima de Q3 + 3·IQR, calculado sobre el entrenamiento.
- **De anomalía a alarma:** filtro paso bajo recursivo sobre la salida binaria, con umbral empírico de 0,3 en el analógico y 0,5 en el digital. Solo una secuencia de ciclos anómalos genera alarma.
- **Protocolo de entrenamiento:** entrena con marzo y evalúa la primera semana de abril. Después avanza la ventana de entrenamiento una semana, excluye las anomalías ya detectadas, y así sucesivamente.
- **Requisito:** el fallo debe predecirse al menos dos horas antes de que ocurra. Es el mismo requisito que recoge el paper de datos (Veloso et al., *Scientific Data* 9:764).

## La pieza clave: Tabla II, 21 fallos reportados por el experto

Fallos de la APU reportados por un experto de la operadora entre abril y julio de 2020. La tabla original usa fechas M/D/AAAA; aquí están ya convertidas. En el código están en `src/config.py` → `EXPERT_FAILURE_WINDOWS`.

| Nr. | Inicio | Fin | Dur. (min) | Severidad | Relación |
|---|---|---|---|---|---|
| 1 | 2020-04-12 11:50 | 2020-04-12 23:30 | 700 | alta | Día sospechoso del EDA |
| 2 | 2020-04-18 00:00 | 2020-04-18 23:59 | 1440* | alta | = UCI #1 |
| 3 | 2020-04-19 00:00 | 2020-04-19 01:30 | 90 | alta | = UCI #1 (continuación) |
| 4 | 2020-04-29 03:20 | 2020-04-29 04:00 | 40 | alta | |
| 5 | 2020-04-29 22:00 | 2020-04-29 22:20 | 20 | alta | |
| 6 | 2020-05-13 14:00 | 2020-05-13 23:59 | 599 | alta | Día sospechoso del EDA |
| 7 | 2020-05-18 05:00 | 2020-05-18 05:30 | 30 | alta | |
| 8 | 2020-05-19 10:10 | 2020-05-19 11:00 | 50 | alta | |
| 9 | 2020-05-19 22:10 | 2020-05-19 23:59 | 109 | alta | |
| 10 | 2020-05-20 00:00 | 2020-05-20 20:00 | 1200 | alta | Día sospechoso del EDA (continuación de #9) |
| 11 | 2020-05-23 09:50 | 2020-05-23 10:10 | 20 | alta | |
| 12 | 2020-05-29 23:30 | 2020-05-29 23:59 | 29 | alta | = UCI #2 |
| 13 | 2020-05-30 00:00 | 2020-05-30 06:00 | 360 | alta | = UCI #2 (continuación) |
| 14 | 2020-06-01 15:00 | 2020-06-01 15:40 | 40 | alta | |
| 15 | 2020-06-03 10:00 | 2020-06-03 11:00 | 60 | alta | |
| 16 | 2020-06-05 10:00 | 2020-06-05 23:59 | 839 | alta | = UCI #3 |
| 17 | 2020-06-06 00:00 | 2020-06-06 23:59 | 1439 | alta | = UCI #3 (continuación) |
| 18 | 2020-06-07 00:00 | 2020-06-07 14:30 | 870 | alta | = UCI #3 (continuación) |
| 19 | 2020-07-08 17:30 | 2020-07-08 19:00 | 90 | alta | |
| 20 | 2020-07-15 14:30 | 2020-07-15 19:00 | 270 | **media** | = UCI #4 |
| 21 | 2020-07-17 04:30 | 2020-07-17 05:30 | 60 | alta | |

\* Errata de la tabla original: 00:00 → 23:59 son 1439 minutos, como figura en la #17 para el mismo tramo horario.

**Las 21 ventanas son 16 episodios.** Cuatro averías cruzan la medianoche y la tabla las parte en varias filas: #2-#3, #9-#10, #12-#13 y #16-#18. Para evaluar por episodio hay que unirlas (`merge_contiguous_windows()` en `src/data/loader.py`); si no, una sola avería cuenta dos o tres veces.

**Ocho episodios duran una hora o menos**, y dos solo 20 minutos (#5 y #11).

## Resultados del paper (Tabla IV)

Contados sobre las **21 ventanas**, no sobre episodios:

| Métrica | SAE analógico | SAE digital | VAE analógico | VAE digital |
|---|---|---|---|---|
| TP | 7 | 10 | 6 | 9 |
| FP | 3 | 1 | 8 | 10 |
| FN | 14 | 11 | 15 | 12 |
| Recall | 33 % | 47 % | 28 % | 42 % |
| Precisión | 70 % | 90 % | 43 % | 47 % |
| F1 | 45 % | 62 % | 34 % | 44 % |

- El SAE analógico detecta las ventanas #7-#11, #20 y #21. El digital, #7-#13 y #19-#21.
- Según los autores, las fugas de aire se ven en las señales analógicas y los demás tipos de fallo en las digitales.
- Tres años después, el mismo grupo llega a 21/21 con un LSTM-AE (Davari et al., *SAC '24*: F1 97,4 %, 1 FP). Entre los dos papers queda acotado el estado del arte: **suelo 10/21, techo 21/21**.

## Qué aporta a este TFM

1. **La etiqueta pasa de 4 averías a 16 episodios.** Las cuatro de UCI son solo las que escalaron a parte de mantenimiento.
2. **Corrobora el EDA de forma independiente.** De los cinco días sospechosos que encontró `01_eda.ipynb` sin parte asociado, tres están en la tabla: 12 abr (#1), 13 may (#6) y 20 may (#9-#10). Los otros dos (12 y 29 mar) caen fuera del periodo que cubre el informe.
3. **Resuelve dos discrepancias entre fuentes:**
   - *Fin de la ventana UCI #2*: la tabla la parte en #12 (hasta 23:59) y #13 (hasta 06:00). SAC '24 recogió probablemente solo la #12. Queda confirmado el 30/05 06:00 de UCI.
   - *Severidad de UCI #4*: también media aquí (#20), igual que en SAC '24. UCI es la única fuente que la marca como alta.
4. **Da un punto de comparación publicado** con el mismo protocolo de evaluación por intervalo.
5. **Confirma que no todos los fallos son fugas de aire.** Eso matiza el planteamiento binario "fuga / normal".
6. **Ideas de diseño aprovechables:** el filtro paso bajo equivale a nuestra política de alarma (`merge_gap_minutes`, `min_duration_minutes`), y el reentrenamiento semanal deslizante es un protocolo razonable para el Isolation Forest.

## Cautelas antes de usarlo

- **El tipo de fallo no viene desglosado.** Ni siquiera se puede deducir de qué modelo detecta cada ventana: el SAE analógico, que según los autores ve las fugas, **no** detecta #12-#13, y esas ventanas son la fuga de aire UCI #2.
- **Solo cubre abril-julio.** En febrero, marzo y agosto la etiqueta sigue siendo incompleta. Por eso `EXPERT_COVERAGE` restringe la evaluación a ese periodo.
- **No hay hora de intervención** para las 17 ventanas que no están en UCI. La antelación respecto al mantenimiento, que es lo que pide la operadora, solo se puede medir en las cuatro de UCI. En las demás solo se puede medir respecto al inicio de la ventana.
- **La comparación con la Tabla IV es orientativa.** Ellos usan reentrenamiento semanal, datos a 1 Hz, otra política de alarma y un periodo que empieza en marzo.

## Resultado en este repositorio (`experiments/03_ventanas_experto.py`)

Reglas de umbral de la línea base, evaluadas contra ambas etiquetas en abril-julio:

| Regla | vs UCI (4) | vs Experto (16 episodios) | vs Experto (21 ventanas) | Falsas/mes (experto) |
|---|---|---|---|---|
| `racha_carga >= 60` | 4/4 · P 0,36 | 7/16 · P 0,64 | 11/21 | 0,98 |
| `pct_carga_60min >= 50` | 4/4 · P 0,17 | **15/16 · P 0,62** | **20/21 · P 0,69** | **2,21** |
| desviación bidireccional >= 4 | 4/4 · P 0,13 | 13/16 · P 0,43 | 18/21 | 4,18 |

- Cifras tras las dos correcciones de `src/data/features.py`: caídas del bloque digital y tope de historia de las ventanas (`MAX_MIN_PERIODS`), que recupera el episodio del 17 de julio.
- Con `pct_carga_60min >= 50`, **11 de las 20 "falsas alarmas" frente a UCI eran fallos que el experto sí registró**. La precisión pasa de 0,17 (contra UCI) a 0,62 (contra el experto).
- Sobre las 21 ventanas, esa regla simple (20/21, F1 ≈ 0,80) supera al SAE del paper (10/21, F1 0,62) y queda por debajo del LSTM-AE de SAC '24 (21/21, F1 0,97). Aplican las cautelas de comparabilidad de arriba.
- `racha_carga` no detecta **ninguno** de los 8 episodios cortos: necesita 60 minutos seguidos en carga, y la mayoría duran menos.
- El episodio 16 (17 jul, 60 min) solo lo detecta `pct_carga_60min`, y solo desde la corrección `MAX_MIN_PERIODS`: antes no llegaba a la tabla de variables.
- Las reglas detectan entre 0,2 y 1,4 h **después** del inicio de la ventana: es detección temprana, no predicción. En los episodios de 20-60 minutos eso deja poco margen para el requisito de dos horas.

## Dónde se usa

| Fichero | Uso |
|---|---|
| `src/config.py` | `EXPERT_FAILURE_WINDOWS`, `EXPERT_COVERAGE` |
| `src/data/loader.py` | `label_failures(data, EXPERT_FAILURE_WINDOWS)`, `merge_contiguous_windows()` |
| `sql/02_datos_maestros.sql` | 21 filas con `origen = 'informe_experto'` |
| `sql/03_vistas.sql` | columna `failure_expert` de `vw_TelemetriaEtiquetada` |
| `experiments/03_ventanas_experto.py` | re-evaluación de la línea base |

## Licencia del PDF

Descargado desde IEEE Xplore con la licencia de la Universidad de Vigo, para uso personal. **No se sube al repositorio**: `docs/papers/*.pdf` está en `.gitignore`. Los datos de la Tabla II son hechos y se pueden usar y citar libremente; el texto del artículo no.
