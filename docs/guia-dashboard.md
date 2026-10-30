# Guía del dashboard

*Explica qué es cada parte, cómo se usa, de dónde sale cada dato y qué hacer si algo falla.*

![Vista general del dashboard, con cada zona numerada](img/dashboard/00_vista_general.png)

*Vista general en la avería del 15 de julio a las 17:21. Cada zona lleva el número de su sección en esta guía.*

## Índice

1. [Qué es y para qué sirve](#1-qué-es-y-para-qué-sirve)
2. [Cómo arrancarlo y cómo pararlo](#2-cómo-arrancarlo-y-cómo-pararlo)
3. [Cómo está organizada la pantalla](#3-cómo-está-organizada-la-pantalla)
4. [Cabecera: título, estado y leyenda](#4-cabecera-título-estado-y-leyenda)
5. [Tabla de alarmas](#5-tabla-de-alarmas)
6. [Barra de reproducción: el reloj simulado](#6-barra-de-reproducción-el-reloj-simulado)
7. [Esquema del equipo](#7-esquema-del-equipo)
8. [Probabilidad de avería frente al umbral](#8-probabilidad-de-avería-frente-al-umbral)
9. [Telemetría del minuto y sus gráficas](#9-telemetría-del-minuto-y-sus-gráficas)
10. [Qué hacer](#10-qué-hacer)
11. [Por qué ha saltado](#11-por-qué-ha-saltado)
12. [Pregunta al asistente](#12-pregunta-al-asistente)
13. [La decisión del operario: qué se guarda y cómo deshacerla](#13-la-decisión-del-operario-qué-se-guarda-y-cómo-deshacerla)
14. [Un recorrido de diez minutos, para la defensa](#14-un-recorrido-de-diez-minutos-para-la-defensa)
15. [Cómo funciona por dentro](#15-cómo-funciona-por-dentro)
16. [Limitaciones que conviene conocer](#16-limitaciones-que-conviene-conocer)
17. [Problemas frecuentes](#17-problemas-frecuentes)
18. [Glosario](#18-glosario)

---

## 1. Qué es y para qué sirve

Pantalla que vería el operario de mantenimiento. Junta en un solo sitio las tres preguntas del TFM:
- **Hay avería?** La probabilidad del XGBoost y la alarma.
- **Por qué?** Los motivos del modelo, con SHAP.
- **Qué hago?** La respuesta del asistente, con sus fichas y sus fuentes.

Deja que el operario **confirme o descarte cada alarma**, y esa decisión se guarda en la base de datos.

El dashboard reproduce junio y julio de 2020 con un **reloj simulado**:
- se elige un minuto, o se deja avanzar el reloj;
- en cada minuto, todo lo que se ve es **lo que sabía el sistema en ese instante**, sin mirar nunca lo que pasó después.

**El dashboard no calcula ni interpreta nada: todo se lo pide a la API**, que es la parte que habla con la base de datos.

---

## 2. Cómo arrancarlo y cómo pararlo

### Prerrequisitos:

1. **SQL Server encendido**, con la base `TFM_MetroPT` montada:

   ```bash
   .venv/Scripts/python -m src.data.ingest_sql
   ```

   ```bash
   .venv/Scripts/python -m src.rag.to_sql
   ```

2. **La reproducción de junio-julio preparada**. Es la que guarda las predicciones y sus motivos en la base:

   ```bash
   .venv/Scripts/python -m src.models.replay
   ```

### Cada vez que se quiera usar:

Abre **dos ventanas de PowerShell** en la raíz del proyecto (`TFM_IA`). 

1. **En la primera ventana, la API.** Carga el modelo, la tabla de variables de junio-julio, las predicciones y las fichas. Está lista cuando escribe: `Application startup complete`.

   ```bash
   .venv/Scripts/python -m uvicorn api.main:app
   ```

2. **En la segunda ventana, el dashboard.** Escribe la dirección y ya se puede abrir.

   ```bash
   .venv/Scripts/python -m streamlit run dashboard/app.py
   ```

3. **Abrir http://localhost:8501 en el navegador.** Se abre en el 5 de junio a las 09:45, diez minutos antes de que empiece la alarma de firma A.

### Abrir directamente en un minuto concreto:

Añade `?momento=` a la dirección, con el formato `AAAA-MM-DDTHH:MM`. Por ejemplo:
- http://localhost:8501/?momento=2020-07-15T17:21, la firma B del 15 de julio;
- http://localhost:8501/?momento=2020-06-05T10:12, la firma A del 5 de junio.

Se puede tener cada momento en una pestaña distinta.

### Para pararlo:

**Pulsa `Ctrl + C` en cada ventana de PowerShell.** Cerrar el navegador no para nada.

---

## 3. Cómo está organizada la pantalla

De arriba abajo (en la vista general, cada zona lleva el número de su sección):

```
┌───────────────────────────────┬──────────────────────────────────────────────────┐
│ Cabecera: título, estado,     │ Tabla de alarmas hasta este momento              │
│    leyenda de colores         │                                                  │
├───────────────────────────────┴──────────────────────────────────────────────────┤
│   Barra de reproducción: ▶, velocidad, día, hora, ±, gráficas, reloj, momentos  │
├─────────────────────────────────────────────────┬────────────────────────────────┤
│   Esquema del equipo (APU)                      │   Telemetría del minuto        │
│                                                 │    tarjetas                    │
├─────────────────────────────────────────────────┤    presiones                   │
│    Probabilidad de avería frente al umbral      │    válvula en carga y LPS      │
├────────────────────────┬────────────────────────┼────────────────────────────────┤
│   Qué hacer            │   Por qué ha saltado   │   Pregunta al asistente        │
│   (con los botones)    │   (barras SHAP)        │   (chat)                       │
└────────────────────────┴────────────────────────┴────────────────────────────────┘
  Pie: datos, modelo, asistente y dirección de la API
```

**Todo lo de la pantalla va con el mismo reloj.** 

El registro de 2020 tiene huecos, porque el tren estaba parado o fallaba la adquisición. En esos minutos se enseña el último minuto con datos, y aparece un aviso azul debajo del esquema.

---

## 4. Cabecera: título, estado y leyenda

![Cabecera con una alarma activa](img/dashboard/panel_cabecera.png)

- **Título y subtítulo.** La unidad que se vigila, el dataset y el minuto del reloj.
- **La franja de estado** es lo primero que hay que mirar. Tiene cuatro colores:

![Franja sin alarma, el 10 de junio a las 12:00](img/dashboard/cabecera_sin_alarma.png)

![Franja en aviso, el 5 de junio a las 10:05](img/dashboard/cabecera_aviso.png)

![Franja de datos no fiables, el 23 de junio a las 12:00](img/dashboard/cabecera_congelado.png)

**En gris, "DATOS NO FIABLES":** el registro está congelado y repite la misma lectura, que no dice nada del compresor (ficha F6). No sale si hay una alarma activa, porque nunca se tapa una avería.

**En rojo, la franja dice tres cosas:**
- **El patrón** que ve el asistente.
- **Desde cuándo** hay alarma.
- **Cuánto lleva.**

---

## 5. Tabla de alarmas

![Tabla de alarmas](img/dashboard/panel_alarmas.png)

Todas las alarmas del XGBoost **desde el 1 de junio hasta el minuto del reloj**. No enseña las que todavía no han pasado: al principio de junio está vacía, y a final de julio tiene las 9 de la reproducción. 

| Columna | Qué dice |
|---|---|
| **#** | Número de la alarma en orden de aparición. |
| **Inicio** | Día y hora de su primer minuto sobre el umbral. |
| **Duración** | Del primer al último minuto sobre el umbral. |
| **Patrón** | Lo que ve el asistente en las señales de esa alarma: firma A, firma B, carga sin firma, arranque, motor sin carga o ninguno. |
| **Compatible con** | La ficha principal que corresponde a ese patrón, con su título. |
| **Gravedad** | La gravedad que dice esa ficha: "Alta" (rojo), "Baja" o "Sin determinar" (naranja). |
| **P. máx.** | La probabilidad más alta que dio el modelo durante la alarma. |
| **Operario** | Tu decisión: "pendiente", "avería confirmada" o "falsa alarma". |

**El patrón de una alarma en curso puede cambiar** a medida que pasan los minutos, porque se calcula con lo que se ha visto hasta ese momento. Ej: La alarma del 15 de julio:
- sale como "carga sin firma" al confirmarse, a las 14:55;
- pasa a "firma B" a las 17:20, a los 160 minutos, cuando se activa el presostato de baja.

### Qué es una alarma:

Es la misma regla que se usó para evaluar el modelo en el notebook del modelo supervisado, aplicada en directo:
1. **Minuto sobre el umbral:** el XGBoost da una probabilidad de 0,25 o más.
2. **Se juntan los minutos sobre el umbral** que están a menos de 60 minutos unos de otros: forman un mismo episodio.
3. **El episodio es una alarma cuando dura al menos 15 minutos**, del primero al último minuto sobre el umbral. 
4. **Sigue activa** mientras no pase una hora sin ningún minuto sobre el umbral.

---

## 6. Barra de reproducción: el reloj simulado

![Barra de reproducción](img/dashboard/panel_controles.png)

| Control | Para qué sirve |
|---|---|
| **▶ Reproducir / ❚❚ Pausa** | Pone en marcha el reloj: cada segundo avanza lo que diga "Velocidad". |
| **Velocidad** | Cuánto avanza el reloj por cada segundo real: **1 min/s**, **5 min/s**, **15 min/s** o **1 h/s**. |
| **Día** | Salta a un día, del 1 de junio al 31 de julio de 2020. |
| **Hora** | Salta a una hora de ese día, minuto a minuto. |
| **−1 h, −10', +10', +1 h** | Mueven el reloj hacia atrás o hacia delante. |
| **Gráficas: 2 h, 6 h, 24 h** | Cuántas horas hacia atrás enseñan las gráficas, desde el minuto del reloj. Por defecto, 6 h. |
| **Reloj grande** | El minuto de 2020 que se está viendo. |
| **Momentos clave** | Ocho botones que llevan a situaciones interesantes, con una explicación debajo. |

**Los ocho momentos:**

| Momento | Minuto | Qué se ve |
|---|---|---|
| **10 jun · normal** | 10/06 12:00 | Operación normal: el compresor alterna carga y vacío, y en ese minuto el motor está parado (gris). |
| **5 jun · firma A** | 05/06 10:12 | La avería UCI #3, recién confirmada. `DV_pressure` alta en carga: torres en rojo, ficha F1. |
| **8 jun · sin reparar** | 08/06 12:20 | La única "falsa alarma" del modelo, que en realidad es la avería del 5 de junio sin reparar. |
| **23 jun · registro congelado** | 23/06 12:00 | El registro repite la misma lectura desde el 22 de junio a las 15:06: no son datos del compresor. Franja gris, "DATOS NO FIABLES", y aviso bajo el esquema (ficha F6). |
| **8 jul · firma B** | 08/07 18:55 | Una alarma de firma B, confirmada a los 44 minutos. Compatible con una pérdida aguas abajo: ficha F2. |
| **15 jul · sin firma** | 15/07 14:55 | La avería UCI #4 al confirmarse. Todavía no se ve la firma: solo el compresor, en naranja (F7). |
| **15 jul · firma B** | 15/07 17:21 | La misma avería con el presostato de baja ya activo. Firma B: tubería en rojo y torres en naranja. |
| **17 jul · arranque averiado** | 17/07 05:19 | El tren arranca ya averiado tras tres horas parado. El modelo lo detecta (0,88 a las 05:20) aunque `DV_pressure` resta: firma B. |

Para ver cómo cambia una alarma, salta al momento, retrocede con "−1 h" y pulsa "Reproducir".

---

## 7. Esquema del equipo

![Esquema del equipo en la firma B](img/dashboard/panel_esquema.png)

### Qué representa:

Es la **unidad de producción de aire** (APU) del tren, dibujada en el orden en que circula el aire, de izquierda a derecha. El título del panel dice de qué minuto son los valores.

| Pieza | Qué es | Qué valor enseña | Otras lecturas |
|---|---|---|---|
| **Motor** | El motor eléctrico que mueve el compresor. | `Motor_current`, la corriente en amperios. | "parado" (menos de 1,9 A), "vacío" (1,9 a 4,7 A) o "carga" (4,7 A o más). |
| **Compresor** | El compresor, con su aceite. | **% del tiempo en carga en la última hora** (`pct_carga_60min`). | La temperatura del aceite (`Oil_temperature`), en el cárter. |
| **Separador ciclónico** | Filtro que quita al aire comprimido las gotas y partículas y las purga. | `H1`, en bar. | Con el compresor en carga está cerca de 0, y en vacío, cerca de la presión de la unidad. |
| **Torres secadoras** | Dos torres de desecante. Debajo, sus purgas. | `DV_pressure`, en bar. | "normal", "alta en carga", "compresor en vacío" o "compresor parado". En carga normal está cerca de 0. |
| **Panel neumático** | El panel de control del aire, con su manómetro y la luz del presostato de baja. | `TP3`, en bar. | "normal" o "baja" (menos de 7 bar), y "LPS activo" o "LPS inactivo". |
| **Depósitos** | Los depósitos de aire del tren, ya fuera de la unidad. | `Reservoirs`, en bar. | "normal" o "baja" (menos de 7 bar). Sigue casi exactamente a `TP3` (correlación 1,00). |
| **Tubería de consumidores** | La tubería que lleva el aire de los depósitos a frenos, suspensión y puertas. | **No tiene sensor**. | Solo cambia de color cuando una alarma apunta a ella (ficha F2). |


**Detalles del dibujo:**
- **El aire se mueve** por las tuberías cuando el motor está en carga. Con el compresor en vacío o parado, las tuberías quedan quietas.
- **El manómetro del panel** marca `TP3` en una escala de 0 a 11 bar.
- **La luz de `LPS`** se enciende en rojo cuando el presostato de baja está activo, con menos de 7 bar en el panel.
- **Una pieza en alarma brilla y parpadea.**
- **Debajo de cada pieza:** su valor en grande y su lectura en pequeño.

### Qué significa cada color

1. **Verde (normal).** 
2. **Gris (parado).**
3. **Naranja (aviso).** 
4. **Rojo (alarma).** 

### Los patrones y sus fichas

El asistente clasifica cada alarma con un **patrón de señales**. Cada patrón apunta a unas fichas, y cada ficha, a una pieza:

| Patrón | Cuándo | Fichas | Pieza | Gravedad | Color |
|---|---|---|---|---|---|
| **firma A** | `DV_pressure` alta con el compresor en carga (mediana > 0,5 bar). | F1 · Fuga de aire por las purgas del secador. | Torres secadoras | Alta | **Rojo** |
| **motor sin carga** | La válvula dice "en carga", pero el motor está parado o en vacío. | F5 · "En carga" con el motor parado. | Motor | Baja | Naranja |
| **firma B** | `TP3` baja de 7 bar o `LPS` se activa | F2 · Fuga en la tubería de los consumidores; F1. | Tubería (F2); torres (F1). | Alta | **Rojo** |
| **arranque** | La alarma empieza en la primera hora tras una parada. | F4 · Arranque tras una parada. | Compresor | Baja | Naranja |
| **carga sin firma** | El compresor casi no para, sin ninguna de las firmas.| F7 · Carga casi permanente sin firma. | Compresor | Sin determinar | Naranja |
| **ninguno** | Nada de lo anterior | — | — | — | "no lo sé" |

### El esquema en sus estados típicos

**Normal, con el compresor en carga** (10 de junio, 10:00). Todo en verde y el aire moviéndose:

![Normal en carga](img/dashboard/esquema_1_normal_en_carga.png)

**Motor parado** (10 de junio, 12:00). El motor en gris y el aire quieto:

![Motor parado](img/dashboard/esquema_2_motor_parado.png)

**Firma A** (5 de junio, 10:12). Las torres en rojo con 2,14 bar de `DV_pressure` en carga, y la ficha F1:

![Firma A](img/dashboard/esquema_3_firma_a.png)

**Alarma todavía sin firma** (15 de julio, 14:55). Solo el compresor, en naranja: F7, gravedad sin determinar.

![Sin firma](img/dashboard/esquema_4_sin_firma.png)

**Firma B** (15 de julio, 17:21):
- La tubería de consumidores en rojo (F2).
- Las torres en naranja ("F1 · también compatible").
- El compresor en naranja, porque casi no para.
- El panel en naranja, con la luz de `LPS` encendida.

![Firma B](img/dashboard/esquema_5_firma_b.png)

**Avisos sin alarma** (17 de julio, 05:05). El arranque averiado, dos minutos antes de que se confirme la alarma:
- El compresor está en naranja: 100 % en carga.
- El panel y los depósitos también: `TP3` y `Reservoirs` a 5,5 bar, y `LPS` activo.
- La probabilidad (0,71) ya supera el umbral, pero todavía no hay alarma: salta a las 05:07.

![Avisos sin alarma](img/dashboard/esquema_6_aviso_sin_alarma.png)

---

## 8. Probabilidad de avería frente al umbral

![Probabilidad frente al umbral](img/dashboard/panel_probabilidad.png)

- **La línea morada** es la probabilidad de avería que da el XGBoost.
- **La línea roja discontinua** es el umbral, 0,25.
- **Las zonas sombreadas en rojo** son las alarmas.
- **Al pasar el ratón** se ven los valores de cada minuto.
- **Donde no hay datos, la línea se corta.**

---

## 9. Telemetría del minuto y sus gráficas

![Telemetría del minuto](img/dashboard/panel_telemetria.png)

### Las tarjetas:

| Tarjeta | Qué enseña | Cómo leerla |
|---|---|---|
| **Probabilidad** | La probabilidad del modelo en ese minuto. | Marca blanca en el umbral. Blanco normal, supera umbral naranja y rojo alarma. |
| **En carga (1h)** | % del tiempo en carga en la última hora. | La marca está en el 50 %. Normal, en torno al 13 %; en avería, del 62 al 100 %. |
| **Corriente** | Corriente del motor, en amperios. | La barra va de 0 a 7 A, con marcas en 1,9 y 4,7 A. |
| **Aceite** | Temperatura del aceite del compresor. | Sin umbral: sube en las averías, pero también con el calor del verano. |
| **LPS** | Presostato de baja. | Se enciende en rojo, "ACTIVO", cuando la presión del panel baja de 7 bar. |

### Presiones:

- **`TP3`** (verde azulado): la presión del panel.
  - **Normal:** dientes de sierra entre unos 8 y 10 bar, porque el compresor arranca y para.
  - **En la firma B:** la sierra se aplana y la presión cae.
  - **La línea punteada de 7 bar** es donde salta el LPS.
- **`DV_pressure`** (amarillo): la caída de presión al descargar las torres.
  - **Normal:** cerca de 0, con algún pico suelto en los cambios de ciclo.
  - **En la firma A:** se queda entre 1,4 y 2,4 bar con el compresor en carga.
  - **La línea punteada de 0,5 bar** es la referencia de la firma A.

### Válvula en carga y presostato de baja:

- **Verde, "válvula en carga"** (`DV_eletric`):
  - **Normal:** subidas y bajadas, porque carga, para, carga, para.
  - **Avería:** un bloque verde continuo, porque el compresor no para.
- **Rojo, "LPS activo":** el presostato de baja. 

---

## 10. Qué hacer

![Qué hacer](img/dashboard/panel_que_hacer.png)

**Solo tiene contenido cuando hay una alarma activa.** Es la respuesta del asistente con su **plantilla fija**:
- No hay ningún modelo generativo.
- Cada frase es una frase de una ficha, con su fuente.

**Se actualiza con los minutos que lleva la alarma**, porque la firma B tarda en verse.

1. **Qué se ve**. Frases fijas que resumen las señales de la alarma hasta ese minuto: carga, corriente, `DV_pressure`, `TP3` y `LPS`.
2. **Compatible con.** El patrón y sus fichas, cada una con su gravedad en color.
3. **Qué comprobar.** Las comprobaciones de las fichas compatibles. Cada una lleva sus fuentes, con estos códigos:

   | Código | Fuente |
   |---|---|
   | `MPT22` | Veloso et al., *The MetroPT dataset for predictive maintenance*, Scientific Data 9:764 (2022) |
   | `DOE-SB` | U.S. DOE y Compressed Air Challenge, *Improving Compressed Air System Performance: A Sourcebook for Industry*, 3.ª ed. |
   | `DOE-T3` | U.S. DOE, *Minimize Compressed Air Leaks* (Tip Sheet #3) |
   | `CAC-F5` | *Maintenance of Compressed Air Systems for Peak Performance* (Fact Sheet #5) |
   | `CAC-DRY` | R. Marshall, *Desiccant Air Dryer Control* (2015) |
   | `UCI-DD` | La ficha oficial del dataset (`docs/Data Description_Metro.pdf`) |
   | `DSAA21` | Las 21 ventanas de fallo del experto de la operadora (Davari et al., DSAA 2021; `docs/papers/davari2021_dsaa.md`) |
   | `NB01`, `NB03`, `NB04`, `NB05` | Los notebooks del proyecto que lo demuestran: el análisis exploratorio, el modelo supervisado, el Isolation Forest y SHAP |

   Son las 11 fuentes que citan hoy las fichas. El catálogo completo, con sus licencias, está en `docs/rag/fuentes.md`.

4. **Tu decisión.** "pendiente", "avería confirmada" o "falsa alarma", con dos botones:
   - **Confirmar avería**: el operario confirma que es una avería.
   - **Falsa alarma**: el operario la descarta.

---

## 11. Por qué ha saltado

![Por qué ha saltado](img/dashboard/panel_por_que.png)

**Son los motivos del modelo, calculados con SHAP.** Solo hay algo que explicar si hay una alarma o si el minuto supera el umbral.

- **Motivos de la alarma.** La media de SHAP en los **15 primeros minutos** de la alarma. Quedan fijos una vez confirmada, y son los mismos que usa el asistente.
- **Motivos de este minuto.** Los del último minuto con datos, leídos de la base, donde los dejó la reproducción. Solo existen si ese minuto supera el umbral; si no, lo dice.

**Cómo leer las barras:**
- **Cada barra es una parte física de la máquina:** ciclo de trabajo, corriente del motor, `DV_pressure`, `TP2`, temperatura del aceite, `H1`, `TP3`/`Reservoirs`, `LPS` y otras digitales. Debajo de cada nombre va la variable concreta que más pesa y su valor, por ejemplo `pct_carga_15min = 100,00`.
- **El número** ("71 %") es la parte de todo lo que empuja hacia la alarma que aporta esa señal física. No es una probabilidad: SHAP explica la salida interna del modelo (el logit), que no se entiende bien, y por eso se enseña cómo se reparte el empuje.
- **Solo salen las partes que empujan hacia la alarma,** como mucho tres, y cada una con al menos el 10 % del empuje. Las que frenan no salen.

**Qué se ve según la firma:**
- **Firma A:** ciclo de trabajo + `DV_pressure` (+ aceite o `TP3`).
- **Firma B:** ciclo de trabajo + corriente (+ aceite o `TP3`). `DV_pressure` no sale porque **resta**: el modelo aprendió averías de firma A. La firma B la detecta sin entenderla, y es el hallazgo principal de SHAP (notebook 05).

---

## 12. Pregunta al asistente

![Pregunta al asistente](img/dashboard/panel_preguntar.png)

**Un chat para preguntas escritas del operario.** Escribe la pregunta y pulsa Enter o la flecha.

**Cómo responde** (desde el 29/10/2026):
- busca en las **98 frases de las 8 fichas** con **TF-IDF**, una técnica del temario de PLN;
- enseña siempre **las tres fichas más parecidas**, de la más a la menos parecida, cada una con su similitud (de 0 a 1), su frase más parecida a la pregunta y sus fuentes;
- **si la más parecida llega a 0,44 de similitud**, las presenta como "Fichas compatibles, de más a menos parecida";
- **si no llega**, sale antes un aviso: "No encuentro una ficha que encaje claramente con la pregunta (similitud…, por debajo de 0,44). Lo más parecido es esto; compruébalo antes de usarlo";
- **solo responde "No lo sé"** si ninguna ficha comparte ninguna palabra con la pregunta.

Hasta el 29/10 respondía "No lo sé" a todo lo que no llegaba al umbral, y se callaba en muchas preguntas que sí tenían su ficha entre las tres primeras.

**No es un chatbot:** no redacta nada, solo elige frases de las fichas. Responde lo mismo a la misma pregunta. **Se ven las tres últimas preguntas**, y el historial se borra al recargar la página.

**Consejos para preguntar:**
- **Funcionan mejor las preguntas con palabras de las fichas:** fuga, purgas, secador, torres, tubería, presión, `LPS`, `TP3`, arranque, aceite, corriente, carga…
- **Ejemplos** (comprobados el 29/10/2026):
  - "Al arrancar, cuánto tiempo es normal que esté cargando el compresor sin parar?" → F4 primera, sin aviso (0,45);
  - "¿Por qué el compresor no para de cargar?" → F1 y F7 empatadas, sin aviso (0,51);
  - "La válvula dice que está cargando pero el motor no chupa corriente, qué miro?" → F5 primera, que es la correcta, pero con aviso (0,42);
  - "¿Qué hago si el aceite está muy caliente?" → F3 primera, con aviso (0,26).
- **Límites conocidos** (notebooks 06 y 07, con 58 preguntas de operario):
  - **el aviso sale a menudo:** en 14 de las 20 preguntas de prueba con respuesta, aunque las 20 tienen una ficha correcta entre las tres primeras;
  - sin aviso, en las preguntas con respuesta siempre hay una ficha correcta entre las tres, pero también pasan el umbral 2 de las 13 preguntas sin respuesta (la correa del compresor y el magnetotérmico);
  - de cada ficha se enseña la frase más parecida a la pregunta, que no siempre es la más útil;
  - si la pregunta dice lo mismo con otras palabras que la ficha, no la encuentra: por ejemplo, "todas las señales se pusieron a 0" no da F6, la del registro congelado.

*En la captura, una pregunta con confianza alta (la del arranque) y otra con confianza baja (la de la válvula).*

---

## 13. La decisión del operario: qué se guarda y cómo deshacerla

**Cuándo se puede decidir.** Los botones solo aparecen con una **alarma activa**, y la decisión es sobre esa alarma. Hay **una decisión por alarma**: si pulsas el otro botón, se cambia la misma, no se añade otra.

**Qué se guarda.** Una fila en la tabla `Historico_Incidencias` de SQL Server, con `origen = 'confirmacion_operario'` y `confirmada_por = 'operario (dashboard)'`:

| Campo | Avería confirmada | Falsa alarma |
|---|---|---|
| `fecha_inicio`, `fecha_fin` | Primer y último minuto de la alarma sobre el umbral | Igual |
| `confirmada` | 1 | 0 |
| `tipo_fallo` | El patrón ("firma A", "firma B"…) | `falsa_alarma` |
| `severidad` | La gravedad de la ficha principal: alta o baja. Si es "sin determinar", media, porque la tabla solo admite baja, media o alta | baja |
| `descripcion` | "Avería confirmada por el operario desde el dashboard…", con el patrón y las fichas | "Falsa alarma, según el operario…" |
| `prediccion_id` | La predicción del primer minuto de la alarma | Igual |
| `fecha_registro` | Cuándo pulsaste el botón. Es **hora real, no la del reloj simulado, y en UTC**: dos horas menos que en España en verano | Igual |

**Para qué sirve.** **Una avería confirmada entra en la etiqueta de avería** (`failure`) de la vista `vw_TelemetriaEtiquetada`, junto a los partes de UCI. Es el **bucle de retroalimentación** de la arquitectura. Ojo: XGBoost se entrenó con la etiqueta del experto (`failure_expert`) y leyendo el CSV, así que un reentrenamiento tendría que juntar las dos etiquetas. Hoy no se reentrena nada. Una falsa alarma queda registrada, pero no entra en ninguna etiqueta.

**Tres cosas a tener en cuenta:**
- **Las decisiones son reales, no simuladas.** Se ven en la tabla de alarmas sea cual sea el minuto del reloj, siempre que esa alarma ya haya pasado.
- **Sobreviven a repetir la reproducción** (`src.models.replay`), que vuelve a enganchar cada decisión con su predicción.
- **Se pierden si se reconstruye la base** con `src.data.ingest_sql`: son el único dato de la base que no se regenera.

**Para verlas en SSMS:**

```sql
SELECT incidencia_id, fecha_inicio, fecha_fin, tipo_fallo, severidad, confirmada,
       descripcion, fecha_registro
FROM dbo.Historico_Incidencias
WHERE origen = N'confirmacion_operario'
ORDER BY fecha_inicio;
```

**Para borrarlas todas**, por ejemplo después de hacer pruebas:

```sql
DELETE FROM dbo.Historico_Incidencias
WHERE origen = N'confirmacion_operario';
```

No se puede deshacer. Después, vacía la caché del dashboard (menú ⋮ → *Clear cache*) o recarga la página para que deje de enseñarlas.

---

## 14. Un recorrido de diez minutos, para la defensa

1. **Presentar la pantalla** (1 min). Abre http://localhost:8501, que empieza el 5 de junio a las 09:45. Recorre las zonas: estado, alarmas, reloj, esquema, gráficas y asistente.
2. **Ver saltar una alarma** (2 min). Pulsa **Reproducir** a 1 min/s:
   - **09:54:** las torres se ponen en naranja (`DV_pressure` a 2,3 bar);
   - **09:55:** la probabilidad pasa el umbral (0,31) y la franja pasa a "AVISO";
   - **10:10:** "ALARMA · firma A", las torres en rojo y la alarma en la tabla.

   Pulsa **Pausa**.
3. **Qué hacer y por qué** (2 min).
   - **Qué hacer:** compatible con F1 (purgas del secador) y qué comprobar, con sus fuentes.
   - **Por qué:** ciclo de trabajo + `DV_pressure`.
   - Explica que el asistente **no inventa nada**: cada frase es de una ficha, con su fuente.
4. **La "falsa" alarma** (1 min). Momento **8 jun · sin reparar**: el mismo perfil de firma A, porque la avería seguía sin reparar.
5. **La firma B** (2 min).
   - Momento **15 jul · sin firma**: al confirmarse, solo el compresor en naranja.
   - Momento **15 jul · firma B**: tubería en rojo, luz de `LPS` encendida y `TP3` cayendo en la gráfica.
   - En "Por qué", `DV_pressure` ya no aparece: el modelo aprendió la firma A.
6. **La firma B, detectada sin entenderla** (1 min). Momento **17 jul · arranque averiado**: el modelo lo detecta (0,88 a las 05:20), pero en "Por qué" no sale `DV_pressure`, que resta, sino el ciclo de trabajo, `TP3` y la corriente. Es el argumento para reentrenar con la firma B.
7. **Cerrar el bucle** (1 min). En una alarma activa, pulsa **Confirmar avería**: aparece en la tabla y queda en la base.
8. **Una pregunta escrita.** Por ejemplo, "¿Por qué el compresor no para de cargar?", y otra fuera de alcance, como "Qué hago si no cierran las puertas del tren?", para enseñar el aviso de confianza baja.

**Consejo:** abre antes cada momento en una pestaña con `?momento=` ([sección 2](#abrir-directamente-en-un-minuto-concreto)). Y si pruebas los botones antes de la defensa, borra las decisiones de prueba ([sección 13](#13-la-decisión-del-operario-qué-se-guarda-y-cómo-deshacerla)).

---

## 15. Cómo funciona por dentro

```
Navegador ──► Dashboard (Streamlit)      ──HTTP──► API (FastAPI)             ──► SQL Server
             dashboard/app.py                      api/main.py                    TFM_MetroPT
             dashboard/esquema.py                  src/sistema.py
             localhost:8501                        127.0.0.1:8000
```

**Qué pide cada zona a la API:**

| Zona | Petición | Qué devuelve |
|---|---|---|
| Pie de página y referencias de las gráficas | `GET /` | Modelo activo, periodo, política de alarma, fichas y umbrales físicos (1,9 y 4,7 A, 7 bar, 0,5 bar y 50 %) |
| Cabecera, esquema y tarjetas | `GET /predict?momento=` | Probabilidad del último minuto con datos, alarma activa con su patrón, fichas y decisión, el estado de cada pieza y el aviso de registro congelado |
| Tabla de alarmas y zonas sombreadas | `GET /alarmas?momento=` | Las alarmas hasta ese minuto, con su duración, probabilidad máxima, diagnóstico y decisión |
| Gráficas | `GET /serie?desde=&hasta=` | Las 15 señales, `pct_carga_60min` y la probabilidad, minuto a minuto (como mucho 7 días) |
| Qué hacer | `GET /prescribe?momento=` | La respuesta del asistente a la alarma activa |
| Por qué ha saltado | `GET /explain?momento=` | Motivos SHAP de la alarma y del minuto |
| Pregunta al asistente | `POST /prescribe` | La respuesta a la pregunta escrita |
| Botones de decisión | `POST /confirmar` | Guarda la decisión y la devuelve |

La API tiene su propia documentación, donde se puede probar cada petición: http://localhost:8000/docs.

**Detalles técnicos:**
- **Reloj simulado.** Todas las peticiones llevan el minuto de 2020. La API usa solo los datos hasta ese minuto.
- **Reproducción.** La parte que depende del reloj es un fragmento de Streamlit que se redibuja solo, una vez por segundo. Reproducir o pausar redibuja la página entera, porque ese intervalo se fija al crear el fragmento.
- **Caché.** El dashboard guarda las respuestas de la API durante una hora (hasta 5.000): volver a un minuto ya visto es inmediato. Se vacía sola al guardar una decisión.
- **La API carga al arrancar** el modelo, la tabla de variables, las predicciones y las fichas: por eso tarda unos 25 segundos. **Si se repite la reproducción, hay que reiniciar la API.**
- **La lógica de los colores** está en la API (`src/sistema.py`: `equipo()`, `FICHA_EN_PIEZA`, `gravedad()`), no en el dashboard.
- **El esquema** se dibuja en SVG (`dashboard/esquema.py`, sin Streamlit) y se inserta como imagen, porque `st.html` filtra el SVG por seguridad.
- **Configuración:**
  - `.streamlit/config.toml`: tema oscuro, sin estadísticas de uso, solo en el portátil y sin abrir el navegador al arrancar;
  - `src/config.py`: la dirección de la API, `API_URL`, que se puede cambiar con la variable de entorno `TFM_API_URL`;
  - `src/viz.py`: los colores de las señales, los mismos que en las figuras de la memoria.

---

## 16. Limitaciones que conviene conocer

- **No es tiempo real:** son datos de 2020 reproducidos. En un sistema real, el mismo código correría cada minuto sobre la lectura nueva.
- **Solo se ven las alarmas del XGBoost,** el detector del sistema. Las de la regla simple y las del Isolation Forest están en los notebooks, no aquí.
- **El modelo no usa `LPS`, y `TP3` la usa como en la firma A**, porque en abril-mayo no hubo ninguna avería de firma B. Detecta las tres de julio por la carga y la corriente, sin entenderlas. El esquema sí enseña sus señales.
- **La firma B tarda en verse:** el diagnóstico de una alarma puede cambiar mientras dura.
- **El color de un minuto describe, no diagnostica:** el diagnóstico es el del asistente.
- **Las recomendaciones de los manuales** (DOE, CAC) son de instalaciones industriales, no de trenes. También se avisa.
- **Las preguntas escritas** se responden con TF-IDF, que depende de las palabras: una pregunta con palabras distintas de las de las fichas puede salir con confianza baja, o sin la ficha que toca entre las tres primeras.
- **La reproducción va a saltos**, un paso por segundo, como corresponde a Streamlit. Una animación fluida exigiría programar un componente propio.
- **No hay mapa del recorrido,** porque MetroPT-3 no tiene GPS. Queda como extra opcional, con el GPS del dataset MetroPT de 2022 y la posición marcada como ilustrativa.
- **Sin usuarios ni contraseñas:** cualquiera que use el portátil puede confirmar alarmas.

---

## 17. Problemas frecuentes

| Qué pasa | Por qué | Qué hacer |
|---|---|---|
| "No hay conexión con la API en http://127.0.0.1:8000" | La API no está arrancada, o todavía está arrancando | Arráncala (sección 2), espera a `Application startup complete` y recarga la página |
| La página se queda en negro con "Stop" arriba | Se está calculando: la primera carga tarda unos segundos | Espera. Si pasa de un minuto, mira los errores en la ventana del dashboard |
| La reproducción va muy lenta | La API está ocupada con otra cosa, o se ha cambiado `TFM_API_URL` a `localhost` (en Windows, `localhost` tarda 2 s por conexión) | Deja `TFM_API_URL` sin definir, o pon `http://127.0.0.1:8000` |
| Después de repetir la reproducción se ven los datos de antes | La API carga las predicciones al arrancar, y el dashboard tiene caché | Reinicia la API y vacía la caché del dashboard (menú ⋮ → *Clear cache*), o reinícialo |
| Una decisión borrada en SSMS sigue saliendo | Caché del dashboard | Menú ⋮ → *Clear cache*, o recarga |
| No salen los botones de decisión | No hay ninguna alarma activa en ese minuto | Ve a un minuto con alarma (franja roja) |
| Un error al abrir con `?momento=` | Minuto fuera del periodo o mal escrito | Usa `AAAA-MM-DDTHH:MM`, entre el 1 de junio y el 31 de julio de 2020 |
| Aviso azul "Sin datos desde las…" | Hueco en el registro de 2020 | Normal: se enseña el último minuto con datos |
| Franja gris "DATOS NO FIABLES" | El registro está congelado: repite la misma lectura | Normal: no son datos del compresor, y se enseña el último minuto con datos reales (ficha F6) |
| Streamlit dice que el puerto 8501 está ocupado | Ya hay otro dashboard abierto | Ciérralo con `Ctrl + C`, o usa `--server.port 8502` |
| La API no conecta con SQL Server | El servicio de SQL Server está parado, o se lanza desde la consola Bash de Claude Code | Arranca el servicio `SQL Server (SQLEXPRESS)` y lanza la API desde PowerShell |

---

## 18. Glosario

- **APU:** unidad de producción de aire del tren: motor, compresor, separador, torres de secado y panel. Llena los depósitos, de donde toman el aire los frenos, la suspensión y las puertas.
- **Carga / vacío:** el compresor está "en carga" cuando comprime aire (válvula `DV_eletric` activa) y "en vacío" o parado cuando no.
  - **Normal:** pasa en torno al 13 % del tiempo en carga.
  - **En una avería:** casi no para, del 62 al 100 % en carga.
- **Firma A:** avería con `DV_pressure` alta en carga, compatible con aire escapando por la descarga de las torres secadoras: ficha F1, la fuga por las purgas del secador.
- **Firma B:** avería con `DV_pressure` normal, `TP3` bajando y `LPS` activo, compatible con una pérdida aguas abajo: ficha F2, la fuga en la tubería de los consumidores.
- **Ficha:** página de la base de conocimiento del asistente (`docs/rag/fichas/`). Cada una tiene qué es, cómo se ve, qué comprobar y gravedad, con una fuente en cada frase. F1-F3 son averías; F4-F6, situaciones que no son avería; F7, la carga sin firma, y F8, el glosario de señales.
- **Gravedad:** lo que dice cada ficha de sí misma: "Alta" (F1, F2 y F3), "Baja" (F4, F5 y F6) o "Sin determinar" (F7).
- **Patrón:** la clasificación de una alarma por sus señales (firma A, firma B, carga sin firma…). Elige las fichas.
- **Alarma:** al menos 15 minutos sobre el umbral, juntando los minutos que están a menos de una hora entre sí.
- **Aviso:** una señal fuera de lo normal, o la probabilidad sobre el umbral antes de que se confirme la alarma.
- **Umbral:** 0,25. La probabilidad a partir de la cual un minuto cuenta para una alarma. Lo eligió la validación cruzada del notebook 03.
- **XGBoost:** el modelo del sistema. En junio-julio detecta las 6 averías, también las 3 de firma B, con una sola "falsa alarma", que en realidad es una avería sin reparar.
- **SHAP:** el método que reparte la predicción del modelo entre sus variables, agrupadas por parte física de la máquina. El dashboard lo enseña como "% del empuje hacia la alarma".
- **TF-IDF:** la técnica de PLN que compara la pregunta con las frases de las fichas por las palabras que comparten.
- **Reloj simulado:** el minuto de 2020 que se está viendo. El sistema solo usa datos hasta ese minuto.
- **Registro congelado:** tramo en el que el sistema de adquisición repite la misma lectura durante horas, como del 22 al 25 de junio. No son datos del compresor (ficha F6).
- **UCI #3, UCI #4:** las averías de junio y julio documentadas en los partes de mantenimiento que publica UCI.
- **Señales:**
  - `Motor_current`: corriente del motor;
  - `TP2`: presión en el compresor;
  - `H1`: separador ciclónico;
  - `DV_pressure`: caída de presión en las torres;
  - `Reservoirs`: presión de los depósitos;
  - `TP3`: presión del panel;
  - `Oil_temperature`: temperatura del aceite;
  - `DV_eletric`: válvula de salida del compresor, activa en carga;
  - `LPS`: presostato de baja, activo por debajo de 7 bar.

  El significado oficial de las 15 señales está en `docs/Data Description_Metro.pdf` y en `src/config.py`.

---

*Más detalle técnico, con las cifras y las decisiones:*
- *`CLAUDE.md`, "Hechos verificados sobre la API" y "Hechos verificados sobre el dashboard";*
- *la hoja de ruta, `docs/hoja-ruta-tfm.pdf`, fases 9 y 10.*
