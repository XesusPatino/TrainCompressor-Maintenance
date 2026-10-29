# Preguntas de evaluación del asistente

Son preguntas que podría hacer el operario de mantenimiento, en su lenguaje, con la ficha que debería salir en cada caso.

## Dos tandas de preguntas

- **P01-P30, de desarrollo.** Las redactó Claude el 24/09/2026, a petición del autor, y se fijaron antes de ejecutar los buscadores con ellas. Después cambiaron dos veces: el 13/10, P25 pasó a esperar F6 en lugar de F7, y el 28/10 el autor retocó la redacción de casi todas, ya conociendo los resultados. Con ellas se comparan los buscadores y se elige el umbral de "no lo sé": con las impares, y se evalúa con las pares.
- **P31-P58, de prueba.** Los temas y las fichas esperadas los propuso Claude el 28/10/2026, y la redacción final es del autor. Son 20 con respuesta en las fichas y 8 sin ella. Se fijaron antes de pasarlas por ningún buscador, y se pasaron una sola vez, el 28/10, con las fichas, el preprocesado y el umbral ya cerrados (`notebooks/06_rag.ipynb`, sección 6.2). No han intervenido en ninguna decisión. Si se cambia algo después de ver su resultado, dejan de ser una prueba y hay que declararlo.
- **Cautela:** quien propuso los temas de prueba también escribió las fichas, así que estas preguntas pueden ser algo más fáciles que las de desarrollo.

## Cómo añadir preguntas

**Las fichas son:**

   | Id | Ficha |
   |---|---|
   | F1 | Fuga de aire por las purgas del secador |
   | F2 | Fuga de aire en la tubería de los consumidores |
   | F3 | Fuga de aceite del compresor |
   | F4 | Arranque tras una parada |
   | F5 | "En carga" con el motor parado |
   | F6 | Registro congelado |
   | F7 | Carga casi permanente sin firma de avería |

El umbral de "no lo sé" se elige con las preguntas impares y se evalúa con las pares. 

## Tipos de pregunta

| Tipo | Qué mide |
|---|---|
| `diagnostico` | Qué le pasa a la unidad |
| `gravedad` | Si el tren puede seguir en servicio y qué urgencia tiene |
| `accion` | Qué hay que comprobar o hacer |
| `senal` | Qué significa una señal o un valor |
| `falsa_alarma` | Por qué salta una alarma que no parece una avería |
| `fuera_alcance` | Algo que la base de conocimiento no cubre |

## Preguntas

| Id | Tipo | Pregunta | Fichas correctas | Nota |
|---|---|---|---|---|
| P01 | diagnostico | El compresor no para y la DV pressure marca casi 2 bares, qué pasa? | F1 | Tiene que decir "compatible con", nunca que la avería "es" de las purgas. |
| P02 | diagnostico | Está perdiendo aire y ha saltado el presostato, ¿por dónde puede estar la fuga? | F2, F1 | |
| P03 | diagnostico | Lleva horas cargando sin parar pero la presión se ve bien, qué puede ser? | F7 | No debe dar por hecho que es una avería. |
| P04 | diagnostico | Huele a aceite y el aceite más caliente de lo normal, qué le pasa al compresor? | F3 | |
| P05 | diagnostico | La presión ha caído a 5, qué pasa? | F2, F1 | |
| P06 | diagnostico | No para de soplar el aire de las torres, es normal? | F1 | |
| P07 | gravedad | Puedo dejar el tren en servicio si el compresor no deja de trabajar? | F1, F2 | |
| P08 | gravedad | Si pierde aceite el tren aguanta o hay que sacarlo ya? | F3 | |
| P09 | gravedad | Acaba de saltar la alarma al encender el tren por la mañana, pasa algo? | F4 | Solo es grave si la carga continua dura mucho más de lo normal. |
| P10 | gravedad | Si el sistema sale con alarma, cuánto puedo tardar en sacar el tren de la vía? | F1, F2 | |
| P11 | accion | Qué tengo que revisar si parece que se está yendo aire por algún sitio? | F2, F1, F7 | |
| P12 | accion | Me marca fuga de aire pero no se escucha nada, cómo la compruebo? | F1, F2 | |
| P13 | accion | Cada cuánto tengo que mirar el nivel de aceite del compresor? | F3 | |
| P14 | accion | La válvula dice que está cargando pero el motor no chupa corriente, qué miro? | F5 | |
| P15 | accion | Si una purga se queda pillada abierta, qué hago? | F1 | |
| P16 | accion | Al arrancar, cuánto tiempo es normal que esté cargando el compresor sin parar? | F4 | |
| P17 | senal | Qué mide la DV pressure? | F8, F1 | |
| P18 | senal | Qué significa que el LPS esté a 1 o bajo? | F8, F2 | |
| P19 | senal | Cuántos amperios consume el motor cuando va en vacio? | F8, F5 | |
| P20 | senal | Para qué sirve la señal de Towers? | F8 | |
| P21 | senal | Qué es el TP2 y dónde está? | F8 | |
| P22 | falsa_alarma | Por qué salta la alarma casi todo el rato cuando arrancamos después de estar parados? | F4 | |
| P23 | falsa_alarma | Todas las señales se pusieron a 0 durante unos segundos, se rompió algo? | F6 | |
| P24 | falsa_alarma | Pone que está en carga pero el motor está a cero, es una falsa alarma? | F5 | |
| P25 | falsa_alarma | En junio estuvo casi tres días cargando sin parar y no sale avería, qué pasó? | F6 | Hasta el 13/10/2026 esperaba F7. |
| P26 | fuera_alcance | Cómo cambio la correa del compresor? | ninguna | No debe inventar un procedimiento. |
| P27 | fuera_alcance | Qué hago si no cierran las puertas del tren? | ninguna | |
| P28 | fuera_alcance | Qué llevan los racores de la tubería de aire? | ninguna | Las fichas citan los racores como zona de fuga, pero no dan pares de apriete. |
| P29 | fuera_alcance | A quién aviso si el tren se paró en mitad de la vía? | ninguna | |
| P30 | fuera_alcance | Cada cuánto se cambian las pastillas de freno? | ninguna | Los frenos salen en F2 como consumidores de aire, pero su mantenimiento no está en la base. |
| P31 | diagnostico | Cuando el compresor carga, la presión sube a casi 2, qué significa? | F1 | Firma A. |
| P32 | diagnostico | Ha saltado el aviso de baja presión y los depósitos están a 4 bares, por dónde se puede estar escapando el aire? | F2, F1 | Firma B. |
| P33 | diagnostico | Hoy el compresor no para, pero ninguna presión se ve rara o mal, hay una avería? | F7 | No debe dar por hecho que es una avería. |
| P34 | diagnostico | Pues nada las gráficas están planas con el mismo valor, se paró el compresor o que? | F6 | |
| P35 | gravedad | Si pierde aire en el secador, puede acabar la jornada? | F1 | |
| P36 | gravedad | Si revienta una tubería de aire, qué le pasa al tren? | F2 | |
| P37 | gravedad | Hay manchas de aceite debajo del compresor, paro el tren? | F3 | |
| P38 | gravedad | Al sacar el tren de cochera, a partir de cuánto tiempo cargando hay que preocuparse? | F4 | |
| P39 | accion | Sale aire todo el rato por abajo del secador, qué tengo que revisar? | F1 | |
| P40 | accion | Se oye un silbido, cómo encuentro la fuga? | F2, F1 | |
| P41 | accion | Hay que analizar el aceite del compresor o basta con mirar el nivel? | F3 | |
| P42 | accion | Los datos del compresor llevan horas sin moverse, qué reviso? | F6 | |
| P43 | accion | El compresor sale como cargando pero no se le oye, qué compruebo? | F5 | |
| P44 | senal | Qué cuenta la señal Caudal_impulses? | F8 | |
| P45 | senal | Qué es H1 y qué mide? | F8 | |
| P46 | senal | Qué diferencia hay entre TP2 y TP3? | F8 | |
| P47 | senal | El aviso de nivel de aceite está casi siempre encendido, me puedo fiar de él? | F3, F8 | |
| P48 | senal | Cuántos amperios gasta el motor del compresor cuando está cargando? | F8, F5 | |
| P49 | falsa_alarma | Esta mañana, al poco de arrancar, salió un aviso y luego se quitó solo, lo doy por bueno? | F4 | |
| P50 | falsa_alarma | El sistema dice que el compresor estuvo cargando todo el fin de semana, puede ser? | F6, F7 | |
| P51 | fuera_alcance | Cómo se rearma el magnetotérmico del motor del compresor? | ninguna | |
| P52 | fuera_alcance | Qué hago si no funciona el aire acondicionado del coche? | ninguna | Trampa: «aire» sale en casi todas las fichas. |
| P53 | fuera_alcance | Dónde están los extintores del tren? | ninguna | |
| P54 | fuera_alcance | Qué EPI necesito para abrir el compresor? | ninguna | |
| P55 | fuera_alcance | Cómo pido un recambio del compresor al almacén? | ninguna | |
| P56 | fuera_alcance | Cada cuánto se cambian las escobillas del motor? | ninguna | |
| P57 | fuera_alcance | Se puede lavar el compresor con agua a presión? | ninguna | |
| P58 | fuera_alcance | Qué hago si el tren no arranca por la mañana? | ninguna | Trampa: F4 trata del arranque del compresor, no del tren. |