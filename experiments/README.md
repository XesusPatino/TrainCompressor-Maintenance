# Experimentos

Pruebas independientes del pipeline principal. Cada script se ejecuta solo,
imprime sus resultados y guarda su figura en `artifacts/figures/`. No
modifican `src/`: sirven para decidir si una idea merece incorporarse.

```bash
.venv/Scripts/python.exe experiments/01_variables_ciclo.py
.venv/Scripts/python.exe experiments/02_desviacion_bidireccional.py
.venv/Scripts/python.exe experiments/03_ventanas_experto.py
```

| Script | Pregunta | Veredicto |
|---|---|---|
| `01_variables_ciclo.py` | ¿Aporta la duración del último ciclo *cerrado* sobre la racha en curso? | **No.** El fallo consiste en que el ciclo no se cierra, así que la variable queda sin definir justo cuando importa. Se conserva `racha_carga`. |
| `02_desviacion_bidireccional.py` | ¿Aporta mirar la desviación en ambos sentidos y no solo hacia arriba? | **Sí**, pero **pendiente de revisar** (12/10/2026). Adelanta 14 horas la detección de la incidencia #1, que es la única que se anuncia *hacia abajo* (el compresor deja de ciclar), a costa de subir las falsas alarmas de 5,3 a 6,3 al mes. Esas 14 horas son un tramo congelado del registro (`notebooks/01_eda.ipynb`, sección 2.4): la variabilidad «anormalmente baja» de `TP2` es la de una lectura repetida. Hay que repetirlo sin los tramos congelados antes de citarlo. |
| `03_ventanas_experto.py` | ¿Cómo quedan las reglas de la línea base frente a los 16 episodios del informe del experto (DSAA 2021), y no solo frente a las 4 averías de UCI? | **Mucho mejor de lo que parecía.** `pct_carga_60min >= 50` detecta 15 de 16 episodios con precisión 0,62 y 2,2 falsas alarmas al mes: 11 de sus 20 "falsas alarmas" frente a UCI eran fallos que el experto sí registró. `racha_carga` no detecta ninguno de los 8 episodios cortos. Cifras tras las dos correcciones de `features.py`. |
