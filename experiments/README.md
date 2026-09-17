# Experimentos

Pruebas independientes del pipeline principal. Cada script se ejecuta solo,
imprime sus resultados y guarda su figura en `artifacts/figures/`. No
modifican `src/`: sirven para decidir si una idea merece incorporarse.

```bash
.venv/Scripts/python.exe experiments/01_variables_ciclo.py
.venv/Scripts/python.exe experiments/02_desviacion_bidireccional.py
```

| Script | Pregunta | Veredicto |
|---|---|---|
| `01_variables_ciclo.py` | ¿Aporta la duración del último ciclo *cerrado* sobre la racha en curso? | **No.** El fallo consiste en que el ciclo no se cierra, así que la variable queda sin definir justo cuando importa. Se conserva `racha_carga`. |
| `02_desviacion_bidireccional.py` | ¿Aporta mirar la desviación en ambos sentidos y no solo hacia arriba? | **Sí.** Adelanta la detección de la incidencia #1 en 15 horas, a costa de subir las falsas alarmas de 5,0 a 5,9 al mes. |
