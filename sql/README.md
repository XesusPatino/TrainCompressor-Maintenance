# Módulo 1 — Base de datos (SQL Server)

Modelo de datos del sistema. Persiste la telemetría del compresor, los partes de mantenimiento, las predicciones de los modelos con su explicación SHAP, y la base de conocimiento del asistente prescriptivo.

## Scripts

| Fichero | Contenido |
|---|---|
| `01_schema.sql` | Tablas, claves, índices y restricciones |
| `02_datos_maestros.sql` | Equipo monitorizado, los 4 partes de UCI, las 21 ventanas del informe del experto y los 5 días sospechosos del EDA (sin confirmar) |
| `03_vistas.sql` | Vistas de consumo para modelado, dashboard y análisis |

Motor: **SQL Server**, gratis y en local. En el portátil personal, SQL Server 2025 Express (`localhost\SQLEXPRESS`); en el de trabajo, LocalDB (`(localdb)\MSSQLLocalDB`). Es el mismo motor y el mismo T-SQL.

## Montar la base

Desde la raíz del proyecto, en PowerShell o en un terminal normal:

```bash
.venv/Scripts/python -m src.data.ingest_sql
```

```bash
.venv/Scripts/python -m src.rag.to_sql
```

- **El primero** crea la base `TFM_MetroPT` si no existe y ejecuta los tres scripts (01 → 02 → 03). Después carga las 1,5 millones de lecturas del CSV en `Telemetria_MES` y da de alta los modelos de `artifacts/models/`. Tarda un minuto.
- **El segundo** carga las fichas del asistente.
- **Los dos se pueden repetir:** `01_schema.sql` borra y recrea las tablas.

Después, para llenar `Predicciones_ML` y `Explicaciones_SHAP` con la reproducción de junio-julio de 2020 (un minuto; también se puede repetir):

```bash
.venv/Scripts/python -m src.models.replay
```

El servidor y el driver ODBC se leen de `src/config.py`. En el portátil de trabajo se cambian con las variables de entorno `TFM_DB_SERVER` y `TFM_DB_DRIVER`.

**Para mirar la base:** SSMS o DBeaver. Servidor `localhost\SQLEXPRESS`, autenticación de Windows, y marcar «Confiar en el certificado del servidor».

**Fechas en las consultas:** escribirlas como `'20200605'` o `'2020-06-05T09:57:00'`. Con SQL Server en español, `'2020-06-05'` se lee como año-día-mes en las columnas y expresiones `datetime`, como `hora` de `vw_CicloTrabajoHorario`, y da un error o una fecha equivocada. Las columnas `DATETIME2` de las tablas no tienen el problema.

## Modelo de datos

```mermaid
erDiagram
    Equipos ||--o{ Telemetria_MES : "registra"
    Equipos ||--o{ Historico_Incidencias : "sufre"
    Equipos ||--o{ Predicciones_ML : "es evaluado en"
    Modelos ||--o{ Predicciones_ML : "emite"
    Predicciones_ML ||--o{ Explicaciones_SHAP : "se explica con"
    Predicciones_ML |o--o{ Historico_Incidencias : "confirmada como"
    Base_Conocimiento_RAG ||--o{ Fragmentos_RAG : "se divide en"

    Equipos {
        int equipo_id PK
        nvarchar codigo UK
        nvarchar tipo_equipo
    }
    Telemetria_MES {
        int equipo_id PK_FK
        datetime2 fecha_hora PK
        decimal TP2_TP3_H1_etc
        bit COMP_DV_eletric_etc
    }
    Historico_Incidencias {
        int incidencia_id PK
        datetime2 fecha_inicio
        datetime2 fecha_fin
        nvarchar tipo_fallo
        nvarchar origen
        bit confirmada
        bigint prediccion_id FK
    }
    Modelos {
        int modelo_id PK
        nvarchar nombre_version UK
        nvarchar tipo_modelo
        nvarchar split_tipo
        nvarchar metricas
    }
    Predicciones_ML {
        bigint prediccion_id PK
        datetime2 timestamp_dato
        datetime2 timestamp_prediccion
        bit clase_predicha
        decimal probabilidad
    }
    Explicaciones_SHAP {
        bigint explicacion_id PK
        nvarchar grupo
        nvarchar senal
        decimal valor_shap
        decimal peso
        tinyint orden
    }
    Base_Conocimiento_RAG {
        int documento_id PK
        nvarchar codigo UK
        nvarchar titulo
        nvarchar tipo
        bit revisada
    }
    Fragmentos_RAG {
        int fragmento_id PK
        nvarchar seccion
        nvarchar texto
        nvarchar fuentes
    }
```

## Decisiones de diseño

**Los nombres de las columnas de sensor son los del dataset original**, `DV_eletric` incluido, sin la "c". Traducirlos obligaría a mantener un mapeo entre la base de datos y el código Python — exactamente el tipo de duplicidad que produce errores silenciosos. La única excepción es la marca temporal, que pasa de `timestamp` a `fecha_hora`: `timestamp` es el nombre de un tipo de dato de SQL Server y confunde a las herramientas de administración.

**`Telemetria_MES` es una tabla ancha, no un modelo entidad-atributo-valor.** El conjunto de sensores es fijo y conocido, y el acceso es analítico: barridos por rango temporal sobre todas las señales a la vez. Un EAV multiplicaría por quince el número de filas y obligaría a pivotar en cada consulta.

**`DECIMAL` y no `FLOAT`.** En un registro auditable los valores deben reproducirse exactamente entre la base de datos y el informe de mantenimiento; el error de representación del binario flotante no es aceptable ahí. Los datos llegan a cuatro decimales (`Motor_current = 0,0425`), de ahí `DECIMAL(8,4)`.

**`DATETIME2(0)`**, sin subsegundos: el muestreo real es de 10 s.

**Las incidencias llevan `origen` y `confirmada`.** El EDA detectó episodios de carga casi permanente sin parte de mantenimiento asociado, así que la etiqueta documentada es incompleta. Esos episodios se registran con `confirmada = 0` para dejar constancia, pero quedan fuera del entrenamiento: `vw_TelemetriaEtiquetada` filtra por `confirmada = 1`. Su utilidad llega en el análisis de errores, donde permiten distinguir un falso positivo genuino de una avería que nadie documentó.

**Dos etiquetas, en dos columnas.** Además de los cuatro partes de UCI, la tabla carga los 21 fallos que reportó el experto de la operadora (Davari et al., DSAA 2021; ver `docs/papers/davari2021_dsaa.md`), con `origen = 'informe_experto'`. No se mezclan: `vw_TelemetriaEtiquetada` expone `failure` (partes de UCI y confirmaciones del operario) y `failure_expert` (informe del experto) por separado, y el modelo elige con cuál entrenar. La vista usa `OUTER APPLY` / `EXISTS` en lugar de `LEFT JOIN` porque ambas fuentes se solapan en cuatro averías, y un `LEFT JOIN` duplicaría esas filas de telemetría sin avisar. `vw_CicloTrabajoHorario` tenía ese mismo `LEFT JOIN` y lo tuvo hasta el 24/09/2026: doblaba `muestras` y sesgaba el % en carga en las horas de esas cuatro averías. Corregido de la misma forma.

**Las explicaciones SHAP van en tabla hija, no en una columna JSON.** El dashboard necesita agregar por señal — «qué sensor explica más alertas este mes» — y con JSON habría que abrir documento por documento.

**Cada explicación se guarda por señal física (`grupo`), no por variable.** Añadido en la fase 5 (`notebooks/05_shap.ipynb`): variables de la misma señal, como `DV_pressure` y `DV_pressure_vs_base`, se reparten el mérito de forma arbitraria, y por variables una alarma se explicaría con dos puestos que dicen lo mismo. Cada fila guarda el grupo, su variable principal (`senal`) con su valor, la contribución del grupo entero (`valor_shap`, en la escala del modelo: en XGBoost, el logit) y su parte del empuje hacia la alarma (`peso`, de 0 a 1), que es lo que ve el operario. `peso` se añadió el 13/10/2026, al pasar a XGBoost. `vw_ImportanciaSenales` agrega por `grupo`, con las dos medidas.

**La tabla `Modelos` no es opcional.** Una predicción guardada sin saber qué modelo, con qué datos y con qué corte temporal se entrenó no es trazable, y una recomendación de mantenimiento que no se puede reconstruir no sirve para nada. Por eso `split_tipo` y `split_fecha_corte` son columnas propias y no un campo suelto dentro del JSON de métricas: son la decisión metodológica central del proyecto. Desde el 27/09/2026 también tienen columna propia la etiqueta con la que se entrenó (el proyecto tiene dos), el periodo de entrenamiento, el umbral, la política de alarma y las variables de entrada. Dar de alta un modelo es copiar los metadatos de su `.joblib` (`registrar_modelo()` en `src/data/ingest_sql.py`).

**El texto del asistente vive en SQL y no hay índice vectorial.** `Base_Conocimiento_RAG` guarda una fila por ficha (código F1-F8, tipo, señales y si el autor la ha revisado), y `Fragmentos_RAG` una por frase, con su sección y sus fuentes (`docs/rag/fuentes.md`). Es el texto auditable de cada respuesta. El buscador (TF-IDF) no se guarda: se reconstruye en memoria desde los fragmentos al arrancar el asistente, en menos de un segundo. *Hasta el 25/09/2026 estas tablas preveían un almacén vectorial (`vector_id`, `embedding`) que el proyecto descartó, y unas categorías que no eran las de las fichas: se corrigió antes de ejecutar el esquema.*

## Escalado

Con 1,5 millones de filas por equipo y siete meses, una tabla sin particionar es perfectamente manejable. Para una flota en producción convendría particionar `Telemetria_MES` por mes sobre `fecha_hora` y comprimir las particiones históricas con compresión de página. Queda documentado, no implementado: excede el alcance del TFM.

## Estado de validación

Los scripts están verificados sintácticamente lote a lote (28 de 29 lotes parsean limpios con `sqlglot`; el restante usa `IF ... BEGIN ... END`, que ese analizador no soporta pero es T-SQL correcto). También está verificado por script que **los 15 nombres de columna de sensor coinciden exactamente** con `src/config.py` y que la vista `vw_TelemetriaEtiquetada` expone las quince. Las 21 ventanas del experto de `02_datos_maestros.sql` coinciden fila a fila con `EXPERT_FAILURE_WINDOWS` de `src/config.py`.

**Ejecutados contra una instancia real el 27/09/2026**, en SQL Server 2025 Express: los 29 lotes, sin errores. La base se comprobó contra el código:
- 1.516.948 lecturas y la misma suma de `TP2`;
- 29.954 minutos de fuga con la etiqueta de UCI y 48.621 con la del experto, contados desde `vw_TelemetriaEtiquetada`;
- 10.226 muestras con las digitales anuladas, las caídas del bloque de adquisición.

| Equipo | Motor | Herramienta | Driver ODBC para Python |
|---|---|---|---|
| Portátil personal | SQL Server 2025 Express (`localhost\SQLEXPRESS`) | SSMS 22 | ODBC Driver 18 |
| Portátil de trabajo | LocalDB (`MSSQLLocalDB`) | — | ODBC Driver 17 |

**Reproducción de junio-julio (rehecha el 13/10/2026, con XGBoost y sin los tramos congelados):** 66.737 predicciones en `Predicciones_ML` y 9.457 motivos en `Explicaciones_SHAP`, de los 3.312 minutos que pasan el umbral. Con la telemetría leída de la base, el resultado por episodio es el del notebook 03: 6 de 6 averías y 1 falsa alarma. La primera, del 28/09/2026 con el Random Forest, guardó 72.209 predicciones y 8.891 motivos.

Los tres programas del portátil personal son gratuitos y los instaló el autor. El driver genérico `SQL Server` que trae Windows no sirve: es anterior a SQL Server 2008 y devuelve `DATETIME2` como texto.

**En Windows, importar `src` antes que pandas.** pyarrow, que carga pandas, trae una `msvcp140.dll` antigua con la que el driver ODBC 18 falla («The driver did not supply an error!»). `src/__init__.py` carga antes la del sistema.
