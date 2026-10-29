# Guía del dashboard

*Versión 2 del dashboard (30/09/2026). Explica qué es cada parte, cómo se usa, de dónde sale cada dato y qué hacer si algo falla. Las capturas son de esa versión.*

![Vista general del dashboard, con cada zona numerada](img/dashboard/00_vista_general.png)

*Vista general en la avería del 15 de julio a las 17:21. Los números corresponden a las secciones de esta guía.*

## Índice

1. [Qué es y para qué sirve](#1-qué-es-y-para-qué-sirve)
2. [Cómo arrancarlo y cómo pararlo](#2-cómo-arrancarlo-y-cómo-pararlo)
3. [Cómo está organizada la pantalla](#3-cómo-está-organizada-la-pantalla)
4. [① Cabecera: título, estado y leyenda](#4--cabecera-título-estado-y-leyenda)
5. [② Tabla de alarmas](#5--tabla-de-alarmas)
6. [③ Barra de reproducción: el reloj simulado](#6--barra-de-reproducción-el-reloj-simulado)
7. [④ Esquema del equipo](#7--esquema-del-equipo)
8. [⑤ Probabilidad de avería frente al umbral](#8--probabilidad-de-avería-frente-al-umbral)
9. [⑥ Telemetría del minuto y sus gráficas](#9--telemetría-del-minuto-y-sus-gráficas)
10. [⑦ Qué hacer](#10--qué-hacer)
11. [⑧ Por qué ha saltado](#11--por-qué-ha-saltado)
12. [⑨ Pregunta al asistente](#12--pregunta-al-asistente)
13. [La decisión del operario: qué se guarda y cómo deshacerla](#13-la-decisión-del-operario-qué-se-guarda-y-cómo-deshacerla)
14. [Un recorrido de diez minutos, para la defensa](#14-un-recorrido-de-diez-minutos-para-la-defensa)
15. [Cómo funciona por dentro](#15-cómo-funciona-por-dentro)
16. [Limitaciones que conviene conocer](#16-limitaciones-que-conviene-conocer)
17. [Problemas frecuentes](#17-problemas-frecuentes)
18. [Glosario](#18-glosario)

---

## 1. Qué es y para qué sirve

Es la pantalla que vería el operario de mantenimiento. Junta en un solo sitio las tres preguntas del TFM:
- **¿Hay avería?** La probabilidad del Random Forest y la alarma.
- **¿Por qué?** Los motivos del modelo, con SHAP.
- **¿Qué hago?** La respuesta del asistente, con sus fichas y sus fuentes.

Además, deja que el operario **confirme o descarte cada alarma**, y esa decisión se guarda en la base de datos.

**Los datos son de 2020**, así que no hay nada «en directo». El dashboard reproduce junio y julio de 2020 con un **reloj simulado**, como la repetición de una carrera:
- se elige un minuto, o se deja avanzar el reloj;
- en cada minuto, todo lo que se ve es **lo que sabía el sistema en ese instante**, sin mirar nunca lo que pasó después.

**El diseño se inspira en un panel de telemetría de F1:**

| En el de F1 | En este dashboard |
|---|---|
| El circuito | El esquema de la unidad de producción de aire (APU) |
| La clasificación | La tabla de alarmas |
| Los indicadores del piloto | Las tarjetas de telemetría |
| Velocidad, acelerador y freno | Presiones, válvula en carga y presostato de baja |
| La gráfica de diferencias | La probabilidad frente al umbral |
| Los controles de reproducción | La barra del reloj simulado |

**El dashboard no calcula ni interpreta nada: todo se lo pide a la API**, que es la única pieza que habla con la base de datos. Ver la [sección 15](#15-cómo-funciona-por-dentro).

---

## 2. Cómo arrancarlo y cómo pararlo

### Lo que tiene que estar hecho antes (una sola vez)

1. **SQL Server encendido**, con la base `TFM_MetroPT` montada:

   ```bash
   .venv/Scripts/python -m src.data.ingest_sql
   ```

   ```bash
   .venv/Scripts/python -m src.rag.to_sql
   ```

2. **La reproducción de junio-julio hecha**. Es la que guarda las predicciones y sus motivos en la base:

   ```bash
   .venv/Scripts/python -m src.models.replay
   ```

Las tres órdenes tardan unos dos minutos en total. Solo hay que repetirlas si se reconstruye la base o cambia el modelo.

### Cada vez que se quiera usar

Abre **dos ventanas de PowerShell** en la raíz del proyecto (`TFM_IA`). No sirve la consola Bash de Claude Code, que no llega a SQL Server.

1. **En la primera ventana, la API.** Tarda unos 25 segundos en arrancar: carga el modelo, la tabla de variables de junio-julio, las predicciones y las fichas. Está lista cuando escribe `Application startup complete`.

   ```bash
   .venv/Scripts/python -m uvicorn api.main:app
   ```

2. **En la segunda ventana, el dashboard.** Escribe la dirección y ya se puede abrir.

   ```bash
   .venv/Scripts/python -m streamlit run dashboard/app.py
   ```

3. **Abre http://localhost:8501 en el navegador.** Se abre en el 5 de junio a las 09:45, doce minutos antes de que empiece la avería de firma A. Así, al pulsar «Reproducir», se ve cómo salta.

### Abrir directamente en un minuto concreto

Añade `?momento=` a la dirección, con el formato `AAAA-MM-DDTHH:MM`. Por ejemplo:
- http://localhost:8501/?momento=2020-07-15T17:21, la firma B del 15 de julio;
- http://localhost:8501/?momento=2020-06-05T10:12, la firma A del 5 de junio.

Viene bien para la defensa: se puede tener cada momento en una pestaña distinta.

### Para pararlo

**Pulsa `Ctrl + C` en cada ventana de PowerShell.** Cerrar el navegador no para nada.

### Lo que no hay que tocar

Arriba a la derecha, Streamlit pone su propia barra:
- **«Deploy»**: publicaría la aplicación en la nube de Streamlit (Community Cloud). **No hay que usarlo:** el dashboard depende de la API y de la base, que solo existen en el portátil.
- **El menú ⋮**: sirve para volver a ejecutar la página (*Rerun*, tecla R) o para vaciar su caché (*Clear cache*, tecla C).
- **«Stop»**: aparece mientras la página se está calculando, y desaparece cuando termina.

**Ninguno de los dos servidores escucha fuera del portátil**, ni la API ni el dashboard. Tampoco hay usuarios ni contraseñas: es una prueba de concepto local.

---

## 3. Cómo está organizada la pantalla

De arriba abajo, con los números de la vista general:

```
┌───────────────────────────────┬──────────────────────────────────────────────────┐
│ ① Cabecera: título, estado,   │ ② Tabla de alarmas hasta este momento            │
│    leyenda de colores         │                                                  │
├───────────────────────────────┴──────────────────────────────────────────────────┤
│ ③ Barra de reproducción: ▶, velocidad, día, hora, ±, gráficas, reloj, momentos   │
├─────────────────────────────────────────────────┬────────────────────────────────┤
│ ④ Esquema del equipo (APU)                      │ ⑥ Telemetría del minuto        │
│                                                 │    tarjetas                    │
├─────────────────────────────────────────────────┤    presiones                   │
│ ⑤ Probabilidad de avería frente al umbral      │    válvula en carga y LPS      │
├────────────────────────┬────────────────────────┼────────────────────────────────┤
│ ⑦ Qué hacer            │ ⑧ Por qué ha saltado   │ ⑨ Pregunta al asistente        │
│   (con los botones)    │   (barras SHAP)        │   (chat)                       │
└────────────────────────┴────────────────────────┴────────────────────────────────┘
  Pie: datos, modelo, asistente y dirección de la API
```

**Todo lo de la pantalla va con el mismo reloj.** Cuando cambia el minuto, cambian a la vez el estado, el esquema, las tarjetas, las gráficas y el asistente.

**Qué se enseña si no hay datos en ese minuto.** El registro de 2020 tiene huecos, porque el tren estaba parado o fallaba la adquisición. En esos minutos se enseña el último minuto con datos, y aparece un aviso azul debajo del esquema: «Sin datos desde las…».

---

## 4. ① Cabecera: título, estado y leyenda

![Cabecera con una alarma activa](img/dashboard/panel_cabecera.png)

- **Título y subtítulo.** La unidad que se vigila (la APU de un tren de Metro do Porto), el dataset (MetroPT-3) y el minuto del reloj.
- **La franja de estado** es lo primero que hay que mirar. Tiene tres colores:

| Franja | Cuándo sale | Ejemplo |
|---|---|---|
| **Verde, «SIN ALARMA»** | La probabilidad del último minuto no llega al umbral y no hay ninguna alarma activa | «SIN ALARMA · probabilidad 0,00 (umbral 0,70)» |
| **Naranja, «AVISO»** | La probabilidad supera el umbral, pero todavía no lo ha hecho durante 15 minutos | «AVISO · la probabilidad (0,99) supera el umbral (0,70): si sigue así 15 minutos, salta la alarma» |
| **Roja, «ALARMA»** | Hay una alarma confirmada y activa | «ALARMA · firma B · desde el 15/07 a las 14:37 · 2 h 45 min» |

![Franja sin alarma, el 10 de junio a las 12:00](img/dashboard/cabecera_sin_alarma.png)

![Franja en aviso, el 5 de junio a las 10:05](img/dashboard/cabecera_aviso.png)

**En rojo, la franja dice tres cosas:**
- **el patrón** que ve el asistente (firma A, firma B, carga sin firma…);
- **desde cuándo** hay alarma;
- **cuánto lleva.**

**Una alarma puede seguir en rojo aunque la probabilidad haya bajado.** Se cierra cuando pasa una hora entera sin superar el umbral. Ver [qué es una alarma](#qué-es-exactamente-una-alarma).

- **La leyenda:**
  - **verde:** normal;
  - **naranja:** aviso;
  - **rojo:** alarma;
  - **gris:** motor parado.

  Son los colores de las piezas del esquema.

---

## 5. ② Tabla de alarmas

![Tabla de alarmas](img/dashboard/panel_alarmas.png)

**Qué es.** Todas las alarmas del Random Forest **desde el 1 de junio hasta el minuto del reloj**. No enseña las que todavía no han pasado: al principio de junio está vacía, y a final de julio tiene las 8 de la reproducción. **La más reciente va arriba**, y la que está en curso, con el fondo rojo.

| Columna | Qué dice |
|---|---|
| **#** | Número de la alarma en orden de aparición: la 1 es la primera de junio |
| **Inicio** | Día y hora de su primer minuto sobre el umbral |
| **Duración** | Del primer al último minuto sobre el umbral. Si sigue activa, pone «en curso» |
| **Patrón** | Lo que ve el asistente en las señales de esa alarma: firma A, firma B, carga sin firma, arranque, motor sin carga o ninguno. Ver [los patrones](#los-patrones-y-sus-fichas) |
| **Compatible con** | La ficha principal que corresponde a ese patrón, con su título |
| **Gravedad** | La gravedad que dice esa ficha: «Alta» (rojo), «Baja» o «Sin determinar» (naranja) |
| **P. máx.** | La probabilidad más alta que dio el modelo durante la alarma |
| **Operario** | Tu decisión: «pendiente», «avería confirmada» o «falsa alarma». Ver la [sección 13](#13-la-decisión-del-operario-qué-se-guarda-y-cómo-deshacerla) |

**El patrón de una alarma en curso puede cambiar** a medida que pasan los minutos, porque se calcula con lo que se ha visto hasta ese momento. La alarma del 15 de julio es el ejemplo:
- sale como «carga sin firma» al confirmarse, a las 14:52;
- pasa a «firma B» a los 164 minutos, cuando se activa el presostato de baja.

En una alarma ya cerrada, el patrón es el de la alarma entera.

**En la captura, ninguna alarma tiene todavía decisión del operario** («pendiente»), y la 8 está en curso.

### Qué es exactamente una alarma

Es la misma regla que se usó para evaluar el modelo en el notebook 03, aplicada en directo:
1. **Minuto sobre el umbral:** el Random Forest da una probabilidad de 0,70 o más.
2. **Se juntan los minutos sobre el umbral** que están a menos de 60 minutos unos de otros: forman un mismo episodio.
3. **El episodio es una alarma cuando dura al menos 15 minutos**, del primero al último minuto sobre el umbral. Por eso la alarma del 5 de junio empieza a las 09:57 y no se confirma hasta las 10:12.
4. **Sigue activa** mientras no pase una hora sin ningún minuto sobre el umbral.

La alarma del 8 de julio tardó **33 minutos** en confirmarse, porque su minuto 15 no pasaba el umbral.

---

## 6. ③ Barra de reproducción: el reloj simulado

![Barra de reproducción](img/dashboard/panel_controles.png)

| Control | Para qué sirve |
|---|---|
| **▶ Reproducir / ❚❚ Pausa** | Pone en marcha el reloj: cada segundo avanza lo que diga «Velocidad». Se para solo al llegar al 31 de julio a las 23:59. Mientras se reproduce, solo se redibuja la parte del reloj, no la página entera |
| **Velocidad** | Cuánto avanza el reloj por cada segundo real: **1 min/s** (tiempo real ×60), **5 min/s**, **15 min/s** o **1 h/s** (los dos meses, en unos 24 minutos) |
| **Día** | Salta a un día, del 1 de junio al 31 de julio de 2020 |
| **Hora** | Salta a una hora de ese día, minuto a minuto |
| **−1 h, −10', +10', +1 h** | Mueven el reloj hacia atrás o hacia delante |
| **Gráficas: 2 h, 6 h, 24 h** | Cuántas horas hacia atrás enseñan las gráficas, desde el minuto del reloj. Por defecto, 6 h |
| **Reloj grande** | El minuto de 2020 que se está viendo |
| **Momentos con historia** | Ocho botones que llevan a situaciones interesantes, con una explicación debajo |

**Los ocho momentos:**

| Momento | Minuto | Qué se ve |
|---|---|---|
| **10 jun · normal** | 10/06 12:00 | Operación normal: el compresor alterna carga y vacío, y en ese minuto el motor está parado (gris) |
| **5 jun · firma A** | 05/06 10:12 | La avería UCI #3, recién confirmada. `DV_pressure` alta en carga, compatible con aire escapando por las purgas de las torres: torres en rojo, ficha F1 |
| **8 jun · sin reparar** | 08/06 12:20 | La única «falsa alarma» del modelo, que en realidad es la avería del 5 de junio sin reparar: el parte la da por cerrada el 7, y la reparación fue el 8 a las 16:00 |
| **23 jun · zona gris** | 23/06 12:00 | Carga casi continua sin etiqueta ni explicación (22-25 de junio). El modelo se queda en 0,55, por debajo del umbral: compresor en naranja y sin alarma |
| **8 jul · firma B** | 08/07 18:50 | Una alarma de firma B, confirmada a los 33 minutos. Compatible con una pérdida aguas abajo: tubería de consumidores en rojo, ficha F2 |
| **15 jul · sin firma** | 15/07 14:52 | La avería UCI #4 al confirmarse. Todavía no se ve la firma: solo el compresor, en naranja (F7, gravedad sin determinar) |
| **15 jul · firma B** | 15/07 17:21 | La misma avería con el presostato de baja ya activo. Firma B: tubería en rojo y torres en naranja, «también compatible» |
| **17 jul · no la ve** | 17/07 05:19 | El arranque averiado que el modelo no detecta: su probabilidad se queda en 0,55. El esquema sí lo enseña, con el compresor, el panel y los depósitos en naranja |

**Consejo:** para ver cómo cambia una alarma, salta al momento, retrocede con «−1 h» y pulsa «Reproducir».

---

## 7. ④ Esquema del equipo

![Esquema del equipo en la firma B](img/dashboard/panel_esquema.png)

### Qué representa

Es la **unidad de producción de aire** (APU) del tren, dibujada en el orden en que circula el aire, de izquierda a derecha. El título del panel dice de qué minuto son los valores.

| Pieza | Qué es | Qué valor enseña | Otras lecturas |
|---|---|---|---|
| **Motor** | El motor eléctrico que mueve el compresor | `Motor_current`, la corriente de una fase, en amperios | «parado» (menos de 1,9 A), «vacío» (1,9 a 4,7 A) o «carga» (4,7 A o más) |
| **Compresor** | El compresor, con su cárter de aceite debajo | **% del tiempo en carga en la última hora** (`pct_carga_60min`) | La temperatura del aceite (`Oil_temperature`), en el cárter. «Alterna carga y vacío» o «casi no para» |
| **Separador ciclónico** | Filtro que quita al aire comprimido las gotas y partículas antes del secado, y las purga | `H1`, en bar | Según la ficha del dataset, la presión al descargar el separador. Con el compresor en carga está cerca de 0, y en vacío, cerca de la presión de la unidad |
| **Torres secadoras** | Dos torres de desecante que secan el aire por turnos. Debajo, sus purgas | `DV_pressure`, en bar | «normal», «alta en carga», «compresor en vacío» o «compresor parado». En carga normal está cerca de 0 |
| **Panel neumático** | El panel de control del aire, con su manómetro y la luz del presostato de baja | `TP3`, en bar | «normal» o «baja» (menos de 7 bar), y «LPS activo» o «LPS inactivo» |
| **Depósitos** | Los depósitos de aire del tren, ya fuera de la unidad | `Reservoirs`, en bar | «normal» o «baja» (menos de 7 bar). Sigue casi exactamente a `TP3` (correlación 1,00) |
| **Tubería de consumidores** | La tubería que lleva el aire de los depósitos a frenos, suspensión y puertas | **No tiene sensor** | Solo cambia de color cuando una alarma apunta a ella (ficha F2) |

**De dónde sale el dibujo.** Las piezas, su orden y el sitio de cada sensor siguen el esquema de la unidad que publicaron Davari et al. (DSAA 2021, figura 4), al que remite la ficha del dataset. Los consumidores salen de dos fuentes: Veloso et al. (*Scientific Data*, 2022), para los frenos y la suspensión, y el mismo paper de DSAA, para las puertas. **Las formas son de elaboración propia:** símbolos sencillos, no la forma real de las piezas. El compresor se dibuja con dos rotores, como uno de tornillo, pero ninguna fuente dice de qué tipo es. El pie del esquema lo recuerda.

- **Simplificaciones respecto a la figura 4:** allí el motor va dentro del bloque del compresor, y el separador, dentro del panel. Aquí no se dibujan la unidad de control electrónica ni las válvulas de presión.
- **Hasta el 01/10/2026 los depósitos iban antes del panel.** Se corrigió al compararlo con la figura 4: el aire seco va de las torres al panel, y del panel a los depósitos (`Caudal_impulses` cuenta el aire que va «de la unidad a los depósitos»).

**Detalles del dibujo:**
- **El aire se mueve** por las tuberías (un trazo azul discontinuo animado) cuando el motor está en carga. Con el compresor en vacío o parado, las tuberías quedan quietas.
- **El manómetro del panel** marca `TP3` en una escala de 0 a 11 bar.
- **La luz de `LPS`** se enciende en rojo cuando el presostato de baja está activo, es decir, con menos de 7 bar en el panel.
- **Una pieza en alarma brilla y parpadea.**
- **Debajo de cada pieza:** su valor en grande y su lectura en pequeño. Si una alarma la señala, aparece también el rótulo de su ficha:
  - «F2 · gravedad alta», si es la ficha principal;
  - «F1 · también compatible», si es otra ficha compatible con la misma alarma.

### Qué significa cada color

La regla está en la API (`src/sistema.py`, función `equipo()`). El dashboard solo pinta lo que le llega.

1. **Verde (normal):** la señal de esa pieza está dentro de lo normal en ese minuto.
2. **Gris (parado):** el motor no tiene corriente. No es un fallo: entre ciclos, el compresor se para.
3. **Naranja (aviso)** si ocurre alguna de estas cosas:
   - **lo que se ve en el minuto puede delatar una avería:**
     - el compresor lleva el 50 % o más de la última hora en carga;
     - `DV_pressure` pasa de 0,5 bar con el compresor en carga;
     - `TP3` baja de 7 bar o `LPS` está activo (el panel);
     - `Reservoirs` baja de 7 bar (los depósitos). Como sigue a `TP3`, el panel y los depósitos se ponen en naranja a la vez, salvo cuando solo `LPS` sigue activo;
   - **hay una alarma, y el asistente señala esa pieza con una ficha de gravedad «Baja» o «Sin determinar»;**
   - **la ficha es compatible con la alarma, pero no la principal.**
4. **Rojo (alarma):** hay una alarma confirmada, y la pieza es la de la **ficha principal** del diagnóstico, **con gravedad «Alta»** en su ficha.

**El naranja de un solo minuto describe, no diagnostica.** El 8 de junio a las 12:20, por ejemplo:
- `LPS` sigue activo mientras se recargan los depósitos (`TP3` sube de 6,1 a 7,4 bar), así que el panel está en naranja. Los depósitos, ya a 7,09 bar, están en verde;
- la avería es de firma A: la de las torres, que son las que se ponen en rojo.

**El diagnóstico (el rojo) lo da siempre el asistente, mirando todos los minutos de la alarma.**

### Los patrones y sus fichas

El asistente clasifica cada alarma con un **patrón de señales**, calculado con los minutos que se han visto de ella (`src/rag/alarm.py`). Cada patrón apunta a unas fichas, y cada ficha, a una pieza:

| Patrón | Cuándo | Fichas (la primera es la principal) | Pieza | Gravedad | Color |
|---|---|---|---|---|---|
| **firma A** | `DV_pressure` alta con el compresor en carga (mediana > 0,5 bar) | F1 · Fuga de aire por las purgas del secador | Torres secadoras | Alta | **Rojo** |
| **motor sin carga** | La válvula dice «en carga», pero el motor está parado o en vacío | F5 · «En carga» con el motor parado | Motor | Baja | Naranja |
| **firma B** | `TP3` baja de 7 bar o `LPS` se activa | F2 · Fuga en la tubería de los consumidores; F1 | Tubería (F2); torres (F1) | Alta | **Rojo** la tubería; naranja las torres |
| **arranque** | La alarma empieza en la primera hora tras una parada | F4 · Arranque tras una parada | Compresor | Baja | Naranja |
| **carga sin firma** | El compresor casi no para, sin ninguna de las firmas | F7 · Carga casi permanente sin firma | Compresor | Sin determinar | Naranja |
| **ninguno** | Nada de lo anterior | — | — | — | El asistente responde «no lo sé» |

Se comprueban en ese orden: primero la firma A, y así sucesivamente.

- **Las dos fichas que no salen en el esquema:** F3 (fuga de aceite, en el compresor) y F6 (caída del bloque digital, que es un fallo de la adquisición, no del equipo). Ningún patrón las elige.
- **En junio-julio**, las 8 alarmas del Random Forest son 6 de firma A y 2 de firma B.

### El esquema en sus estados típicos

**Normal, con el compresor en carga** (10 de junio, 10:00). Todo en verde y el aire moviéndose:

![Normal en carga](img/dashboard/esquema_1_normal_en_carga.png)

**Motor parado** (10 de junio, 12:00). El motor en gris y el aire quieto:

![Motor parado](img/dashboard/esquema_2_motor_parado.png)

**Firma A** (5 de junio, 10:12). Las torres en rojo con 2,14 bar de `DV_pressure` en carga, y la ficha F1:

![Firma A](img/dashboard/esquema_3_firma_a.png)

**Alarma todavía sin firma** (15 de julio, 14:52). Solo el compresor, en naranja: F7, gravedad sin determinar.

![Sin firma](img/dashboard/esquema_4_sin_firma.png)

**Firma B** (15 de julio, 17:21):
- la tubería de consumidores en rojo (F2);
- las torres en naranja («F1 · también compatible»);
- el compresor en naranja, porque casi no para;
- el panel en naranja, con la luz de `LPS` encendida.

![Firma B](img/dashboard/esquema_5_firma_b.png)

**Avisos sin alarma** (17 de julio, 05:19). El arranque averiado que el modelo no detecta:
- el compresor está en naranja: 100 % en carga;
- el panel y los depósitos también: `TP3` y `Reservoirs` a 5,4 bar, y `LPS` activo;
- pero la probabilidad se queda en 0,55 y no hay alarma.

![Avisos sin alarma](img/dashboard/esquema_6_aviso_sin_alarma.png)

---

## 8. ⑤ Probabilidad de avería frente al umbral

![Probabilidad frente al umbral](img/dashboard/panel_probabilidad.png)

- **La línea morada** es la probabilidad de avería que da el Random Forest en cada minuto, en las últimas 2, 6 o 24 horas (según «Gráficas»).
- **La línea roja discontinua** es el umbral, **0,70**.
- **Las zonas sombreadas en rojo** son las alarmas, rotuladas con su patrón y su ficha, por ejemplo «firma B · F2».
- **Al pasar el ratón** se ven los valores de cada minuto.
- **Donde no hay datos, la línea se corta.**

**Cómo leerla:**
- **Es la salida del modelo, no una probabilidad calibrada.** Por cómo se entrenó (pesos de clase equilibrados), el modelo parte de 0,50, y lo que importa es si pasa el umbral.
- **El umbral se eligió con los datos de abril-mayo**, por validación cruzada, buscando el mejor resultado por episodio.
- **Cruzar el umbral no basta:** la alarma exige que dure 15 minutos. Ver [qué es una alarma](#qué-es-exactamente-una-alarma).
- **En la captura se ve la rampa del 15 de julio.** La probabilidad sube a picos durante las horas previas y salta a 0,85 al empezar la avería. Es la avería UCI #4, la única con degradación progresiva.

---

## 9. ⑥ Telemetría del minuto y sus gráficas

![Telemetría del minuto](img/dashboard/panel_telemetria.png)

### Las tarjetas

Son los valores del último minuto con datos:

| Tarjeta | Qué enseña | Cómo leerla |
|---|---|---|
| **Probabilidad** | La probabilidad del modelo en ese minuto | La barra lleva una marca blanca en el umbral (0,70). El número va en blanco si todo está normal, en naranja si supera el umbral sin alarma, y en rojo si hay alarma |
| **En carga (1 h)** | % del tiempo en carga en la última hora | La marca está en el 50 %. **Es la señal común a todas las averías:** el compresor deja de parar. Normal, en torno al 14 %; en avería, del 62 al 100 % |
| **Corriente** | Corriente del motor, en amperios | La barra va de 0 a 7 A, con marcas en 1,9 y 4,7 A, las fronteras entre parado, vacío y carga. Medidas de junio-julio fuera de avería: 0,04 A parado, 3,7 A en vacío y 5,6 A en carga |
| **Aceite** | Temperatura del aceite del compresor | Sin umbral: sube en las averías (entre 6 y 17 °C por encima de lo normal de su mes), pero también con el calor del verano |
| **LPS** | Presostato de baja | Se enciende en rojo, «ACTIVO», cuando la presión del panel baja de 7 bar, como la luz de freno en el panel de F1. Es la señal de la firma B |

### Presiones

Dos líneas, en bar, con las alarmas sombreadas:
- **`TP3`** (verde azulado): la presión del panel.
  - **Normal:** dientes de sierra entre unos 8 y 10 bar, porque el compresor arranca y para.
  - **En la firma B:** la sierra se aplana y la presión cae.
  - **La línea punteada de 7 bar** («LPS < 7 bar») es donde salta el presostato de baja.
- **`DV_pressure`** (ámbar): la caída de presión al descargar las torres.
  - **Normal:** cerca de 0, con algún pico suelto en los cambios de ciclo.
  - **En la firma A:** se queda entre 1,4 y 2,4 bar con el compresor en carga.
  - **La línea punteada de 0,5 bar** es la referencia de la firma A.

### Válvula en carga y presostato de baja

Qué fracción de cada minuto estuvo activa cada señal digital:
- **Verde, «válvula en carga»** (`DV_eletric`):
  - **normal:** un peine de barras, porque carga, para, carga, para;
  - **avería:** un bloque verde continuo, porque el compresor no para.
- **Rojo, «LPS activo»:** el presostato de baja. En la firma B aparece a ratos, y después de forma continua.

---

## 10. ⑦ Qué hacer

![Qué hacer](img/dashboard/panel_que_hacer.png)

**Solo tiene contenido cuando hay una alarma activa.** Si no la hay, lo dice. Es la respuesta del asistente con su **plantilla fija**:
- no hay ningún modelo generativo;
- cada frase es una frase de una ficha, con su fuente.

**Se actualiza con los minutos que lleva la alarma**, porque la firma B tarda en verse.

1. **Qué se ve** (en N minutos de alarma). Frases fijas que resumen las señales de la alarma hasta ese minuto: carga, corriente, `DV_pressure`, `TP3` y `LPS`.
2. **Compatible con.** El patrón y sus fichas, cada una con su gravedad en color.
   - Dice «compatible con», **nunca «es»**: es una orientación, no un diagnóstico.
   - Si ningún patrón encaja, sale un aviso amarillo: «No lo sé».
3. **Qué comprobar.** Las comprobaciones de las fichas compatibles, sin repetir las que coinciden. Cada una lleva sus fuentes, con estos códigos:

   | Código | Fuente |
   |---|---|
   | `MPT22` | Veloso et al., *The MetroPT dataset for predictive maintenance*, Scientific Data 9:764 (2022) |
   | `DOE-SB` | U.S. DOE y Compressed Air Challenge, *Improving Compressed Air System Performance: A Sourcebook for Industry* |
   | `DOE-T3` | U.S. DOE, *Minimize Compressed Air Leaks* (Tip Sheet #3) |
   | `CAC-F5` | *Maintenance of Compressed Air Systems for Peak Performance* (Fact Sheet #5) |
   | `CAC-DRY` | R. Marshall, *Desiccant Air Dryer Control* (2015) |
   | `UCI-DD` | La ficha oficial del dataset (`docs/Data Description_Metro.pdf`) |
   | `DSAA21` | El informe del experto de la operadora (Davari et al., DSAA 2021) |
   | `NB01`-`NB05` | Los notebooks del proyecto que lo demuestran |
   | `CFG` | Los parámetros del proyecto (`src/config.py`) |

   El catálogo completo, con sus licencias, está en `docs/rag/fuentes.md`.
4. **Tu decisión.** «pendiente», «avería confirmada (severidad…)» o «falsa alarma», con dos botones:
   - **Confirmar avería**: el operario confirma que es una avería.
   - **Falsa alarma**: el operario la descarta.

   Ver qué se guarda en la [sección 13](#13-la-decisión-del-operario-qué-se-guarda-y-cómo-deshacerla).
5. **«Gravedad, avisos y respuesta completa»** (desplegable):
   - las frases de gravedad de las fichas;
   - los avisos, como que las recomendaciones de los manuales DOE y CAC son de instalaciones industriales y no de trenes, o que las fichas están pendientes de revisión técnica;
   - la respuesta completa en texto, con el nombre largo de cada fuente.

---

## 11. ⑧ Por qué ha saltado

![Por qué ha saltado](img/dashboard/panel_por_que.png)

**Son los motivos del modelo, calculados con SHAP.** Solo hay algo que explicar si hay una alarma o si el minuto supera el umbral.

- **Motivos de la alarma.** La media de SHAP en los **15 primeros minutos** de la alarma. Quedan fijos una vez confirmada, y son los mismos que usa el asistente.
- **Motivos de este minuto.** Los del último minuto con datos, leídos de la base, donde los dejó la reproducción. Solo existen si ese minuto supera el umbral; si no, lo dice.

**Cómo leer las barras:**
- **Cada barra es una parte física de la máquina:** ciclo de trabajo, corriente del motor, `DV_pressure`, `TP2`, temperatura del aceite, `H1`, `TP3`/`Reservoirs`, `LPS` y otras digitales. Debajo de cada nombre va la variable concreta que más pesa y su valor, por ejemplo `duracion_media_ciclo_15min = 14,80`.
- **El número** («+0,31») es cuánto suma esa parte a la probabilidad. El modelo parte de 0,50, así que para llegar al umbral de 0,70 hacen falta +0,20 entre todas.
- **Solo salen las partes que empujan hacia la alarma,** como mucho tres, y cada una con al menos el 10 % del empuje. Las que frenan no salen.

**Qué se ve según la firma:**
- **Firma A:** ciclo de trabajo + `DV_pressure` (+ corriente).
- **Firma B:** solo ciclo de trabajo + corriente. `DV_pressure` no sale porque **resta**: el modelo aprendió averías de firma A. Es el hallazgo principal de SHAP (notebook 05).

---

## 12. ⑨ Pregunta al asistente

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

**La captura de arriba es anterior a este cambio:** enseña el "No lo sé" antiguo.

---

## 13. La decisión del operario: qué se guarda y cómo deshacerla

**Cuándo se puede decidir.** Los botones solo aparecen con una **alarma activa**, y la decisión es sobre esa alarma. Hay **una decisión por alarma**: si pulsas el otro botón, se cambia la misma, no se añade otra.

**Qué se guarda.** Una fila en la tabla `Historico_Incidencias` de SQL Server, con `origen = 'confirmacion_operario'` y `confirmada_por = 'operario (dashboard)'`:

| Campo | Avería confirmada | Falsa alarma |
|---|---|---|
| `fecha_inicio`, `fecha_fin` | Primer y último minuto de la alarma sobre el umbral | Igual |
| `confirmada` | 1 | 0 |
| `tipo_fallo` | El patrón («firma A», «firma B»…) | `falsa_alarma` |
| `severidad` | La gravedad de la ficha principal: alta o baja. Si es «sin determinar», media, porque la tabla solo admite baja, media o alta | baja |
| `descripcion` | «Avería confirmada por el operario desde el dashboard…», con el patrón y las fichas | «Falsa alarma, según el operario…» |
| `prediccion_id` | La predicción del primer minuto de la alarma | Igual |
| `fecha_registro` | Cuándo pulsaste el botón. Es **hora real, no la del reloj simulado, y en UTC**: dos horas menos que en España en verano | Igual |

**Para qué sirve.** **Una avería confirmada entra en la etiqueta de avería** de la vista `vw_TelemetriaEtiquetada`, junto a los partes de UCI. Es el **bucle de retroalimentación** de la arquitectura: un reentrenamiento del modelo vería esa avería. Una falsa alarma queda registrada, pero no entra en ninguna etiqueta.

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
   - **09:54:** las torres se ponen en naranja (`DV_pressure` a 2,3 bar) y la probabilidad sube;
   - **10:05:** la franja pasa a «AVISO»;
   - **10:12:** «ALARMA · firma A», las torres en rojo y la alarma en la tabla.

   Pulsa **Pausa**.
3. **Qué hacer y por qué** (2 min).
   - **Qué hacer:** compatible con F1 (purgas del secador) y qué comprobar, con sus fuentes.
   - **Por qué:** ciclo de trabajo + `DV_pressure`.
   - Explica que el asistente **no inventa nada**: cada frase es de una ficha, con su fuente.
4. **La «falsa» alarma** (1 min). Momento **8 jun · sin reparar**: el mismo perfil de firma A, porque la avería seguía sin reparar.
5. **La firma B** (2 min).
   - Momento **15 jul · sin firma**: al confirmarse, solo el compresor en naranja.
   - Momento **15 jul · firma B**: tubería en rojo, luz de `LPS` encendida y `TP3` cayendo en la gráfica.
   - En «Por qué», `DV_pressure` ya no aparece: el modelo aprendió la firma A.
6. **El límite del modelo** (1 min). Momento **17 jul · no la ve**: el modelo se queda en 0,55, pero el esquema enseña la carga continua y el `LPS`. Es el argumento para reentrenar con la firma B.
7. **Cerrar el bucle** (1 min). En una alarma activa, pulsa **Confirmar avería**: aparece en la tabla y queda en la base.
8. **Una pregunta escrita.** Por ejemplo, «¿Por qué el compresor no para de cargar?», y otra fuera de alcance, para enseñar el «No lo sé».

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
| Cabecera, esquema y tarjetas | `GET /predict?momento=` | Probabilidad del último minuto con datos, alarma activa con su patrón, fichas y decisión, y el estado de cada pieza |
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
- **Solo se ven las alarmas del Random Forest,** el detector del sistema. Las de la regla simple y las del Isolation Forest están en los notebooks, no aquí.
- **El modelo no usa `LPS`**, porque en abril-mayo no hubo ninguna avería de firma B. La firma B la detecta por la carga y la corriente, y el arranque averiado del 17 de julio se le escapa. El esquema sí enseña esas señales.
- **La firma B tarda en verse:** el diagnóstico de una alarma puede cambiar mientras dura.
- **El color de un minuto describe, no diagnostica:** el diagnóstico es el del asistente.
- **Las fichas están pendientes de revisión técnica** por el autor. El asistente lo avisa en cada respuesta.
- **Las recomendaciones de los manuales** (DOE, CAC) son de instalaciones industriales, no de trenes. También se avisa.
- **Las preguntas escritas** se responden con TF-IDF, que depende de las palabras: una pregunta con palabras distintas de las de las fichas puede quedarse en «No lo sé».
- **La reproducción va a saltos**, un paso por segundo, como corresponde a Streamlit. Una animación fluida exigiría programar un componente propio.
- **No hay mapa del recorrido,** porque MetroPT-3 no tiene GPS. Queda como extra opcional, con el GPS del dataset MetroPT de 2022 y la posición marcada como ilustrativa.
- **Sin usuarios ni contraseñas:** cualquiera que use el portátil puede confirmar alarmas.

---

## 17. Problemas frecuentes

| Qué pasa | Por qué | Qué hacer |
|---|---|---|
| «No hay conexión con la API en http://127.0.0.1:8000» | La API no está arrancada, o todavía está arrancando | Arráncala (sección 2), espera a `Application startup complete` y recarga la página |
| La página se queda en negro con «Stop» arriba | Se está calculando: la primera carga tarda unos segundos | Espera. Si pasa de un minuto, mira los errores en la ventana del dashboard |
| La reproducción va muy lenta | La API está ocupada con otra cosa, o se ha cambiado `TFM_API_URL` a `localhost` (en Windows, `localhost` tarda 2 s por conexión) | Deja `TFM_API_URL` sin definir, o pon `http://127.0.0.1:8000` |
| Después de repetir la reproducción se ven los datos de antes | La API carga las predicciones al arrancar, y el dashboard tiene caché | Reinicia la API y vacía la caché del dashboard (menú ⋮ → *Clear cache*), o reinícialo |
| Una decisión borrada en SSMS sigue saliendo | Caché del dashboard | Menú ⋮ → *Clear cache*, o recarga |
| No salen los botones de decisión | No hay ninguna alarma activa en ese minuto | Ve a un minuto con alarma (franja roja) |
| Un error al abrir con `?momento=` | Minuto fuera del periodo o mal escrito | Usa `AAAA-MM-DDTHH:MM`, entre el 1 de junio y el 31 de julio de 2020 |
| Aviso azul «Sin datos desde las…» | Hueco en el registro de 2020 | Normal: se enseña el último minuto con datos |
| Streamlit dice que el puerto 8501 está ocupado | Ya hay otro dashboard abierto | Ciérralo con `Ctrl + C`, o usa `--server.port 8502` |
| La API no conecta con SQL Server | El servicio de SQL Server está parado, o se lanza desde la consola Bash de Claude Code | Arranca el servicio `SQL Server (SQLEXPRESS)` y lanza la API desde PowerShell |

---

## 18. Glosario

- **APU:** unidad de producción de aire del tren: motor, compresor, separador, torres de secado y panel. Llena los depósitos, de donde toman el aire los frenos, la suspensión y las puertas.
- **Carga / vacío:** el compresor está «en carga» cuando comprime aire (válvula `DV_eletric` activa) y «en vacío» o parado cuando no.
  - **Normal:** pasa en torno al 14 % del tiempo en carga.
  - **En una avería:** casi no para, del 62 al 100 % en carga.
- **Firma A:** avería con `DV_pressure` alta en carga. El aire escapa por la descarga de las torres secadoras. Es compatible con la ficha F1, la fuga por las purgas del secador.
- **Firma B:** avería con `DV_pressure` normal, `TP3` bajando y `LPS` activo. La pérdida está aguas abajo. Es compatible con la ficha F2, la fuga en la tubería de los consumidores.
- **Ficha:** página de la base de conocimiento del asistente (`docs/rag/fichas/`). Cada una tiene qué es, cómo se ve, qué comprobar y gravedad, con una fuente en cada frase. F1-F7 son modos de fallo y F8, el glosario de señales.
- **Gravedad:** lo que dice cada ficha de sí misma: «Alta» (F1, F2 y F3), «Baja» (F4, F5 y F6) o «Sin determinar» (F7).
- **Patrón:** la clasificación de una alarma por sus señales (firma A, firma B, carga sin firma…). Elige las fichas.
- **Alarma:** al menos 15 minutos sobre el umbral, juntando los minutos que están a menos de una hora entre sí.
- **Aviso:** una señal fuera de lo normal, o la probabilidad sobre el umbral antes de que se confirme la alarma.
- **Umbral:** 0,70. La probabilidad a partir de la cual un minuto cuenta para una alarma.
- **Random Forest:** el modelo del sistema. En junio-julio detecta 5 de las 6 averías, con una sola «falsa alarma», que en realidad es una avería sin reparar.
- **SHAP:** el método que reparte la probabilidad del modelo entre sus variables, agrupadas por parte física de la máquina.
- **TF-IDF:** la técnica de PLN que compara la pregunta con las frases de las fichas por las palabras que comparten.
- **Reloj simulado:** el minuto de 2020 que se está viendo. El sistema solo usa datos hasta ese minuto.
- **Zona gris:** periodo de carga casi continua sin etiqueta ni explicación, del 22 al 25 de junio.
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
- *`CLAUDE.md`, «Hechos verificados sobre la API» y «Hechos verificados sobre el dashboard»;*
- *la hoja de ruta, `docs/hoja-ruta-tfm.pdf`, fases 9 y 10.*
