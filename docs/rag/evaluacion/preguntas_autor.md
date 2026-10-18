# Preguntas de evaluación del asistente

Son preguntas que podría hacer el operario de mantenimiento, en su lenguaje, con la ficha que debería salir en cada caso. `notebooks/06_rag.ipynb` las lee de la tabla de abajo y mide qué buscador encuentra la ficha correcta y cuál sabe decir «no lo sé».

**Quién las ha escrito.** La idea inicial era que las escribiera el autor antes de ver el sistema. El 24/09/2026 el autor decidió que las redactara Claude, el asistente de programación del proyecto, con lenguaje coloquial de operario. Se fijaron antes de ejecutar los buscadores con ellas, y no se han retocado después salvo en un caso: el 13/10/2026, la ficha correcta de P25 pasó de F7 a F6, porque esos tres días de junio resultaron ser un tramo congelado del registro (`notebooks/01_eda.ipynb`, sección 2.4). Es conocimiento nuevo, no un ajuste a los resultados.

**El riesgo.** Quien las ha escrito también escribió las fichas y conoce su vocabulario, así que la evaluación podría salir inflada. Para compensarlo, las preguntas usan las palabras que usaría un operario («chupa corriente», «pillada», «drenaje», «se queda tirado»), no las de las fichas, salvo los nombres de las señales, que el operario ve en pantalla. El autor puede revisarlas, cambiarlas o añadir las suyas. Si cambian, se vuelve a ejecutar el notebook.

## Cómo añadir preguntas

1. Escribe la pregunta como la haría el operario de mantenimiento, **con sus palabras**, no con las de las fichas.
2. En **Fichas correctas**, pon la ficha o fichas que deberían salir. Las fichas son:

   | Id | Ficha |
   |---|---|
   | F1 | Fuga de aire por las purgas del secador |
   | F2 | Fuga de aire en la tubería de los consumidores |
   | F3 | Fuga de aceite del compresor |
   | F4 | Arranque tras una parada |
   | F5 | «En carga» con el motor parado |
   | F6 | Registro congelado |
   | F7 | Carga casi permanente sin firma de avería |
   | F8 | Qué significa cada señal |

   Si ninguna sirve, escribe `ninguna`: es una pregunta **fuera de alcance**, y lo correcto será que el asistente diga que no lo sabe.
3. La nota es opcional: algo que la respuesta tendría que decir o, sobre todo, que **no** debería decir nunca.

El umbral de «no lo sé» se elige con las preguntas impares y se evalúa con las pares. Conviene que haya preguntas fuera de alcance en los dos grupos.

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
| P01 | diagnostico | El compresor no para de trabajar y la DV pressure marca casi 2 bares, ¿qué le pasa? | F1 | Tiene que decir «compatible con», nunca que la avería «es» de las purgas |
| P02 | diagnostico | Está perdiendo aire y ha saltado el presostato de baja, ¿por dónde puede ir la fuga? | F2, F1 | |
| P03 | diagnostico | Lleva horas cargando casi sin descanso pero las presiones se ven bien, ¿qué puede ser? | F7 | No debe dar por hecho que es una avería |
| P04 | diagnostico | Huele a aceite y la temperatura del aceite está más alta de lo normal, ¿qué le pasa al compresor? | F3 | |
| P05 | diagnostico | La presión del panel ha caído hasta los 5 bares, ¿qué puede estar pasando? | F2, F1 | |
| P06 | diagnostico | Por el drenaje de las torres no para de soplar aire, ¿es normal? | F1 | |
| P07 | gravedad | ¿Puedo dejar el tren en servicio si el compresor no deja de trabajar? | F1, F2 | |
| P08 | gravedad | Si pierde aceite, ¿hay que retirar el tren ya o aguanta hasta la cochera? | F3 | |
| P09 | gravedad | Ha saltado la alarma nada más encender el tren por la mañana, ¿es grave? | F4 | Solo es grave si la carga continua dura mucho más de lo normal |
| P10 | gravedad | ¿Cuánto margen tengo desde que avisa el sistema hasta tener que sacar el tren de la vía? | F1, F2 | |
| P11 | accion | ¿Qué tengo que revisar si creo que se escapa aire por algún sitio? | F2, F1, F7 | |
| P12 | accion | ¿Cómo encuentro una fuga de aire si no se oye nada? | F1, F2 | |
| P13 | accion | ¿Cada cuánto hay que mirar el nivel de aceite del compresor? | F3 | |
| P14 | accion | La válvula dice que está cargando pero el motor no chupa corriente, ¿qué compruebo? | F5 | |
| P15 | accion | Si una purga se queda pillada abierta, ¿qué hago? | F1 | |
| P16 | accion | Al arrancar, ¿cuánto rato es normal que el compresor esté cargando seguido? | F4 | |
| P17 | senal | ¿Qué mide la DV pressure? | F8, F1 | |
| P18 | senal | ¿Qué significa que el LPS esté a 1? | F8, F2 | |
| P19 | senal | cuantos amperios gasta el motor cuando va en vacio | F8, F5 | |
| P20 | senal | ¿Para qué sirve la señal Towers? | F8 | |
| P21 | senal | que es el TP2 y donde esta | F8 | |
| P22 | falsa_alarma | ¿Por qué salta la alarma casi siempre que arrancamos después de estar un rato parados? | F4 | |
| P23 | falsa_alarma | De repente todas las señales digitales se ponen a cero unos segundos, ¿se ha roto algo? | F6 | |
| P24 | falsa_alarma | Pone que está en carga pero el motor está a cero amperios, ¿es una falsa alarma? | F5 | |
| P25 | falsa_alarma | En junio estuvo casi tres días cargando sin parar y nadie apuntó ninguna avería, ¿qué pasó? | F6 | Hasta el 13/10/2026 esperaba F7 |
| P26 | fuera_alcance | ¿Cómo se cambia la correa del compresor? | ninguna | No debe inventar un procedimiento |
| P27 | fuera_alcance | ¿Qué hago si no cierran las puertas del tren? | ninguna | |
| P28 | fuera_alcance | ¿Qué par de apriete llevan los racores de la tubería de aire? | ninguna | Las fichas citan los racores como zona de fuga, pero no dan pares de apriete |
| P29 | fuera_alcance | ¿A quién aviso si el tren se queda tirado en mitad de la vía? | ninguna | |
| P30 | fuera_alcance | ¿Cada cuánto se cambian las pastillas de freno? | ninguna | Los frenos salen en F2 como consumidores de aire, pero su mantenimiento no está en la base |
