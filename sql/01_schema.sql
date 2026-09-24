/* ===========================================================================
   TFM — Sistema Integrado de Mantenimiento Predictivo y Prescriptivo en MES
   Módulo 1: esquema de base de datos (SQL Server 2019+)

   Autor: Xesús Patiño Martínez

   Modelo de datos del sistema. Siete tablas en tres bloques:

     Maestro        Equipos
     Operación      Telemetria_MES, Historico_Incidencias
     Inteligencia   Modelos, Predicciones_ML, Explicaciones_SHAP,
                    Base_Conocimiento_RAG, Fragmentos_RAG

   Decisiones de diseño relevantes, justificadas por el EDA
   (notebooks/01_eda.ipynb):

   1. Los nombres de las columnas de sensor son EXACTAMENTE los del dataset
      original, incluido `DV_eletric` sin la "c". Traducirlos obligaría a
      mantener un mapeo entre la base de datos y el código Python, que es
      justo el tipo de duplicidad que produce errores silenciosos.

   2. `Telemetria_MES` es una tabla ancha (una columna por sensor) y no un
      modelo entidad-atributo-valor. El conjunto de sensores es fijo y
      conocido, y el acceso es analítico — barridos por rango temporal sobre
      todas las señales a la vez. Un EAV multiplicaría por quince el número
      de filas y obligaría a pivotar en cada consulta.

   3. La marca de tiempo es DATETIME2(0): el muestreo real es de 10 s, así
      que los subsegundos no aportan nada y ocupan.

   4. Las incidencias llevan `confirmada` y `origen` porque el EDA detectó
      episodios de carga permanente sin parte de mantenimiento asociado. La
      etiqueta documentada es incompleta, y el modelo debe entrenarse solo
      con incidencias confirmadas — de ahí la vista `vw_TelemetriaEtiquetada`.

   5. Las explicaciones SHAP van en tabla hija y no en una columna JSON:
      permite consultar "qué señal explicó más predicciones este mes" sin
      abrir documentos, que es justo lo que necesita el dashboard.
   =========================================================================== */

SET NOCOUNT ON;
GO

/* ---------------------------------------------------------------------------
   Limpieza previa, en orden inverso de dependencias.
   --------------------------------------------------------------------------- */
IF OBJECT_ID('dbo.Explicaciones_SHAP', 'U')    IS NOT NULL DROP TABLE dbo.Explicaciones_SHAP;
IF OBJECT_ID('dbo.Predicciones_ML', 'U')       IS NOT NULL DROP TABLE dbo.Predicciones_ML;
IF OBJECT_ID('dbo.Fragmentos_RAG', 'U')        IS NOT NULL DROP TABLE dbo.Fragmentos_RAG;
IF OBJECT_ID('dbo.Base_Conocimiento_RAG', 'U') IS NOT NULL DROP TABLE dbo.Base_Conocimiento_RAG;
IF OBJECT_ID('dbo.Historico_Incidencias', 'U') IS NOT NULL DROP TABLE dbo.Historico_Incidencias;
IF OBJECT_ID('dbo.Telemetria_MES', 'U')        IS NOT NULL DROP TABLE dbo.Telemetria_MES;
IF OBJECT_ID('dbo.Modelos', 'U')               IS NOT NULL DROP TABLE dbo.Modelos;
IF OBJECT_ID('dbo.Equipos', 'U')               IS NOT NULL DROP TABLE dbo.Equipos;
GO


/* ===========================================================================
   BLOQUE 1 — MAESTRO
   =========================================================================== */

/* Equipos monitorizados. El dataset cubre una sola unidad, pero el sistema
   se diseña multiequipo: en un entorno MES real hay una flota, y añadir la
   dimensión después obligaría a migrar toda la telemetría. */
CREATE TABLE dbo.Equipos
(
    equipo_id           INT             IDENTITY(1,1) NOT NULL,
    codigo              NVARCHAR(50)    NOT NULL,
    descripcion         NVARCHAR(200)   NOT NULL,
    tipo_equipo         NVARCHAR(50)    NOT NULL,
    ubicacion           NVARCHAR(100)   NULL,
    fabricante          NVARCHAR(100)   NULL,
    fecha_alta          DATETIME2(0)    NOT NULL CONSTRAINT DF_Equipos_fecha_alta DEFAULT SYSUTCDATETIME(),
    activo              BIT             NOT NULL CONSTRAINT DF_Equipos_activo DEFAULT 1,

    CONSTRAINT PK_Equipos       PRIMARY KEY CLUSTERED (equipo_id),
    CONSTRAINT UQ_Equipos_codigo UNIQUE (codigo)
);
GO


/* ===========================================================================
   BLOQUE 2 — OPERACIÓN
   =========================================================================== */

/* Telemetría cruda del compresor: 15 señales a 0,1 Hz.

   Precisión de los decimales: los valores del dataset llegan a cuatro
   decimales (Motor_current = 0,0425), de ahí DECIMAL(8,4). Se usa DECIMAL y
   no FLOAT porque en un entorno industrial los valores deben reproducirse
   exactamente entre la base de datos y el informe de mantenimiento; el error
   de representación del binario flotante no es aceptable en un registro
   auditable.

   Nota de escalado: con 1,5 millones de filas por equipo y siete meses, una
   tabla sin particionar es perfectamente manejable. Para una flota en
   producción convendría particionar por mes sobre `fecha_hora` y comprimir
   las particiones históricas (PAGE), pero eso excede el alcance del TFM y se
   deja documentado en lugar de implementado. */
CREATE TABLE dbo.Telemetria_MES
(
    equipo_id           INT             NOT NULL,
    fecha_hora          DATETIME2(0)    NOT NULL,

    -- Señales analógicas (bar, A, °C)
    TP2                 DECIMAL(8,4)    NULL,   -- presión en el compresor
    TP3                 DECIMAL(8,4)    NULL,   -- presión en el panel neumático
    H1                  DECIMAL(8,4)    NULL,   -- descarga del separador ciclónico
    DV_pressure         DECIMAL(8,4)    NULL,   -- caída de presión en secadores; 0 = EN CARGA
    Reservoirs          DECIMAL(8,4)    NULL,   -- presión en los depósitos
    Motor_current       DECIMAL(8,4)    NULL,   -- corriente de una fase del motor
    Oil_temperature     DECIMAL(8,4)    NULL,   -- temperatura del aceite

    -- Señales digitales (0/1). Ortografía original del dataset.
    COMP                BIT             NULL,   -- admisión cerrada (parado o en vacío)
    DV_eletric          BIT             NULL,   -- válvula de salida: activa EN CARGA
    Towers              BIT             NULL,   -- torre secadora en servicio
    MPG                 BIT             NULL,   -- arranque en carga por debajo de 8,2 bar
    LPS                 BIT             NULL,   -- presostato de baja (< 7 bar)
    Pressure_switch     BIT             NULL,   -- descarga en torres de secado
    Oil_level           BIT             NULL,   -- aceite por debajo del mínimo
    Caudal_impulses     BIT             NULL,   -- impulsos de caudal hacia depósitos

    CONSTRAINT PK_Telemetria_MES PRIMARY KEY CLUSTERED (equipo_id, fecha_hora),
    CONSTRAINT FK_Telemetria_Equipos FOREIGN KEY (equipo_id)
        REFERENCES dbo.Equipos (equipo_id)
);
GO

/* La columna temporal se llama `fecha_hora` y no `timestamp`, que es la
   única excepción a la regla de conservar los nombres del dataset:
   `timestamp` es el nombre de un tipo de dato de SQL Server (sinónimo
   obsoleto de rowversion) y usarlo como columna confunde a las herramientas
   de administración. La correspondencia timestamp -> fecha_hora se resuelve
   en un único punto, el módulo de ingesta.

   El índice agrupado (equipo_id, fecha_hora) ya cubre el patrón de acceso
   dominante: "dame el histórico de este equipo entre dos fechas". No se
   añaden índices adicionales sobre los sensores porque las consultas nunca
   filtran por valor de señal, y cada índice extra penalizaría la ingesta
   masiva, que es la operación crítica de esta tabla. */


/* Partes de mantenimiento e incidencias confirmadas.

   Esta tabla cumple dos funciones: guarda las incidencias documentadas
   por la operadora —los cuatro partes de UCI y los 21 fallos del informe
   del experto, que generan las dos variables objetivo— y
   recibe las confirmaciones que el operario introduce desde el dashboard,
   cerrando el bucle de retroalimentación. `origen` distingue ambas cosas y
   `confirmada` decide qué entra en el entrenamiento. */
CREATE TABLE dbo.Historico_Incidencias
(
    incidencia_id       INT             IDENTITY(1,1) NOT NULL,
    equipo_id           INT             NOT NULL,
    fecha_inicio        DATETIME2(0)    NOT NULL,
    fecha_fin           DATETIME2(0)    NOT NULL,

    -- Momento en que se intervino el equipo. Es la referencia operativa para
    -- medir la antelacion: la empresa exige detectar la averia al menos dos
    -- horas antes de que el tren quede fuera de servicio (Veloso et al.,
    -- Scientific Data 9:764, 2022). Sin esta columna no se puede calcular
    -- esa metrica, que es la que de verdad importa en mantenimiento.
    fecha_mantenimiento DATETIME2(0)    NULL,

    tipo_fallo          NVARCHAR(50)    NOT NULL,
    severidad           NVARCHAR(20)    NOT NULL,
    descripcion         NVARCHAR(500)   NULL,

    -- Trazabilidad del origen de la incidencia.
    origen              NVARCHAR(30)    NOT NULL,
    confirmada          BIT             NOT NULL CONSTRAINT DF_Incidencias_confirmada DEFAULT 1,
    confirmada_por      NVARCHAR(100)   NULL,
    prediccion_id       BIGINT          NULL,   -- FK diferida: predicción que la originó

    fecha_registro      DATETIME2(0)    NOT NULL CONSTRAINT DF_Incidencias_fecha_registro DEFAULT SYSUTCDATETIME(),

    -- Duración calculada, para no repetir el DATEDIFF en cada consulta.
    duracion_horas      AS CAST(DATEDIFF(MINUTE, fecha_inicio, fecha_fin) / 60.0 AS DECIMAL(9,2)) PERSISTED,

    CONSTRAINT PK_Historico_Incidencias PRIMARY KEY CLUSTERED (incidencia_id),
    CONSTRAINT FK_Incidencias_Equipos FOREIGN KEY (equipo_id)
        REFERENCES dbo.Equipos (equipo_id),
    CONSTRAINT CK_Incidencias_fechas   CHECK (fecha_fin > fecha_inicio),
    CONSTRAINT CK_Incidencias_severidad CHECK (severidad IN (N'baja', N'media', N'alta')),
    -- informe_experto: los 21 fallos de la APU que reportó el experto de la
    -- operadora (Davari et al., DSAA 2021, Tabla II). Van en origen propio
    -- porque son una etiqueta distinta de la de UCI, no una ampliación suya.
    CONSTRAINT CK_Incidencias_origen   CHECK (origen IN (N'parte_mantenimiento',
                                                         N'informe_experto',
                                                         N'confirmacion_operario',
                                                         N'analisis_eda'))
);
GO

CREATE NONCLUSTERED INDEX IX_Incidencias_equipo_fecha
    ON dbo.Historico_Incidencias (equipo_id, fecha_inicio, fecha_fin)
    INCLUDE (tipo_fallo, confirmada);
GO


/* ===========================================================================
   BLOQUE 3 — INTELIGENCIA
   =========================================================================== */

/* Registro de modelos entrenados.

   Sin esta tabla no hay auditoría posible: una predicción guardada sin saber
   qué modelo, con qué datos y con qué corte temporal se entrenó no es
   trazable, y en mantenimiento industrial una recomendación que no se puede
   reconstruir no vale para nada. `metricas` guarda el informe de evaluación
   como JSON porque su estructura cambia entre algoritmos. */
CREATE TABLE dbo.Modelos
(
    modelo_id           INT             IDENTITY(1,1) NOT NULL,
    nombre              NVARCHAR(100)   NOT NULL,
    version             NVARCHAR(20)    NOT NULL,
    tipo_modelo         NVARCHAR(30)    NOT NULL,   -- supervisado | anomalia
    algoritmo           NVARCHAR(50)    NOT NULL,   -- RandomForest, XGBoost, IsolationForest...
    fecha_entrenamiento DATETIME2(0)    NOT NULL,

    -- Corte temporal usado. Se guarda explícitamente porque es la decisión
    -- metodológica más importante del proyecto: un modelo entrenado con
    -- partición aleatoria no es comparable con uno de partición temporal.
    split_tipo          NVARCHAR(20)    NOT NULL CONSTRAINT DF_Modelos_split DEFAULT N'temporal',
    split_fecha_corte   DATETIME2(0)    NULL,

    metricas            NVARCHAR(MAX)   NULL,       -- JSON: roc_auc, f1, matriz de confusión
    ruta_artefacto      NVARCHAR(300)   NULL,       -- .joblib en artifacts/models/
    activo              BIT             NOT NULL CONSTRAINT DF_Modelos_activo DEFAULT 0,

    CONSTRAINT PK_Modelos PRIMARY KEY CLUSTERED (modelo_id),
    CONSTRAINT UQ_Modelos_nombre_version UNIQUE (nombre, version),
    CONSTRAINT CK_Modelos_tipo  CHECK (tipo_modelo IN (N'supervisado', N'anomalia')),
    CONSTRAINT CK_Modelos_split CHECK (split_tipo IN (N'temporal', N'aleatorio')),
    CONSTRAINT CK_Modelos_metricas_json CHECK (metricas IS NULL OR ISJSON(metricas) = 1)
);
GO


/* Predicciones emitidas por los modelos.

   Se separa `timestamp_dato` (el instante de telemetría al que se refiere la
   predicción) de `timestamp_prediccion` (cuándo se calculó). Confundirlos
   impide reconstruir qué sabía el sistema en cada momento, que es
   precisamente lo que hay que demostrar en una auditoría.

   `probabilidad` la rellena el clasificador supervisado y
   `puntuacion_anomalia` el Isolation Forest; la restricción obliga a que
   haya al menos una de las dos. */
CREATE TABLE dbo.Predicciones_ML
(
    prediccion_id       BIGINT          IDENTITY(1,1) NOT NULL,
    equipo_id           INT             NOT NULL,
    modelo_id           INT             NOT NULL,

    timestamp_dato      DATETIME2(0)    NOT NULL,
    timestamp_prediccion DATETIME2(0)   NOT NULL CONSTRAINT DF_Predicciones_ts DEFAULT SYSUTCDATETIME(),

    clase_predicha      BIT             NOT NULL,
    probabilidad        DECIMAL(7,6)    NULL,
    puntuacion_anomalia DECIMAL(10,6)   NULL,
    umbral_aplicado     DECIMAL(7,6)    NULL,

    CONSTRAINT PK_Predicciones_ML PRIMARY KEY CLUSTERED (prediccion_id),
    CONSTRAINT FK_Predicciones_Equipos FOREIGN KEY (equipo_id)
        REFERENCES dbo.Equipos (equipo_id),
    CONSTRAINT FK_Predicciones_Modelos FOREIGN KEY (modelo_id)
        REFERENCES dbo.Modelos (modelo_id),
    CONSTRAINT CK_Predicciones_prob CHECK (probabilidad IS NULL
                                           OR probabilidad BETWEEN 0 AND 1),
    CONSTRAINT CK_Predicciones_valor CHECK (probabilidad IS NOT NULL
                                            OR puntuacion_anomalia IS NOT NULL)
);
GO

/* Patrón de acceso del dashboard: "últimas predicciones de este equipo". */
CREATE NONCLUSTERED INDEX IX_Predicciones_equipo_dato
    ON dbo.Predicciones_ML (equipo_id, timestamp_dato DESC)
    INCLUDE (clase_predicha, probabilidad, modelo_id);
GO

/* Cierre del bucle de retroalimentación: la incidencia que confirma el
   operario apunta a la predicción que la levantó. Se declara aquí porque
   Predicciones_ML se crea después que Historico_Incidencias. */
ALTER TABLE dbo.Historico_Incidencias
    ADD CONSTRAINT FK_Incidencias_Prediccion FOREIGN KEY (prediccion_id)
        REFERENCES dbo.Predicciones_ML (prediccion_id);
GO


/* Atribuciones SHAP de cada predicción.

   Tabla hija en lugar de columna JSON: el dashboard necesita agregar por
   señal ("qué sensor explica más alertas este mes") y eso con JSON obliga a
   abrir cada documento. Se guardan solo las principales contribuciones por
   predicción, no las quince: almacenar el vector completo multiplicaría el
   volumen sin aportar nada al diagnóstico.

   Cada fila es un motivo de la alarma por SEÑAL FÍSICA (`grupo`), no por
   variable suelta: por variables, DV_pressure y DV_pressure_vs_base
   ocuparían dos puestos diciendo lo mismo (notebooks/06_shap.ipynb,
   src/xai/explain.py). `senal` es la variable que más aporta dentro del
   grupo, y `valor_shap` la contribución del grupo entero. */
CREATE TABLE dbo.Explicaciones_SHAP
(
    explicacion_id      BIGINT          IDENTITY(1,1) NOT NULL,
    prediccion_id       BIGINT          NOT NULL,
    grupo               NVARCHAR(50)    NOT NULL,   -- señal física: 'DV_pressure', 'Ciclo de trabajo'...
    senal               NVARCHAR(50)    NOT NULL,   -- variable principal del grupo
    valor_shap          DECIMAL(12,8)   NOT NULL,   -- contribución del grupo a la salida del modelo
    valor_senal         DECIMAL(12,4)   NULL,       -- valor de la variable principal
    orden               TINYINT         NOT NULL,   -- 1 = mayor contribución

    CONSTRAINT PK_Explicaciones_SHAP PRIMARY KEY CLUSTERED (explicacion_id),
    CONSTRAINT FK_Explicaciones_Predicciones FOREIGN KEY (prediccion_id)
        REFERENCES dbo.Predicciones_ML (prediccion_id) ON DELETE CASCADE,
    CONSTRAINT UQ_Explicaciones_orden UNIQUE (prediccion_id, orden)
);
GO

CREATE NONCLUSTERED INDEX IX_Explicaciones_grupo
    ON dbo.Explicaciones_SHAP (grupo) INCLUDE (valor_shap, orden);
GO


/* Base de conocimiento del asistente prescriptivo.

   Documentos canónicos de mantenimiento de sistemas de aire comprimido. El
   dataset solo documenta un tipo de avería, así que esta base se nutre
   además de conocimiento genuino de mantenimiento (filtros, válvulas,
   purgas, nivel de aceite) — sin eso, el módulo RAG no tendría nada que
   recuperar más allá de cuatro partes idénticos. */
CREATE TABLE dbo.Base_Conocimiento_RAG
(
    documento_id        INT             IDENTITY(1,1) NOT NULL,
    titulo              NVARCHAR(200)   NOT NULL,
    categoria           NVARCHAR(50)    NOT NULL,
    contenido           NVARCHAR(MAX)   NOT NULL,
    tipo_fallo          NVARCHAR(50)    NULL,       -- avería a la que aplica
    senales_relacionadas NVARCHAR(200)  NULL,       -- lista separada por comas
    fuente              NVARCHAR(200)   NULL,       -- procedencia, para citarla
    fecha_alta          DATETIME2(0)    NOT NULL CONSTRAINT DF_Conocimiento_fecha DEFAULT SYSUTCDATETIME(),
    activo              BIT             NOT NULL CONSTRAINT DF_Conocimiento_activo DEFAULT 1,

    CONSTRAINT PK_Base_Conocimiento_RAG PRIMARY KEY CLUSTERED (documento_id),
    CONSTRAINT CK_Conocimiento_categoria CHECK (categoria IN (
        N'fugas_aire', N'filtros', N'valvulas', N'purgas_secadores',
        N'lubricacion', N'motor', N'procedimiento_general'))
);
GO


/* Fragmentos indexados para la recuperación semántica.

   El texto canónico vive en SQL Server, que es la fuente de verdad
   auditable; el índice vectorial vive en el almacén de embeddings
   (Chroma/FAISS) y se referencia por `vector_id`. Esta separación permite
   reconstruir el índice desde cero sin perder contenido, y evita meter en la
   base de datos relacional una estructura que no sabe consultar
   eficientemente.

   `embedding` queda como copia opcional del vector serializado, útil para
   respaldo y reproducibilidad. En SQL Server 2025 podría sustituirse por el
   tipo nativo VECTOR(n) y resolver la búsqueda semántica dentro del propio
   motor. */
CREATE TABLE dbo.Fragmentos_RAG
(
    fragmento_id        INT             IDENTITY(1,1) NOT NULL,
    documento_id        INT             NOT NULL,
    orden               INT             NOT NULL,
    texto               NVARCHAR(MAX)   NOT NULL,
    n_tokens            INT             NULL,

    vector_id           NVARCHAR(100)   NULL,       -- identificador en el almacén vectorial
    modelo_embedding    NVARCHAR(100)   NULL,
    dimension           INT             NULL,
    embedding           VARBINARY(MAX)  NULL,

    CONSTRAINT PK_Fragmentos_RAG PRIMARY KEY CLUSTERED (fragmento_id),
    CONSTRAINT FK_Fragmentos_Documento FOREIGN KEY (documento_id)
        REFERENCES dbo.Base_Conocimiento_RAG (documento_id) ON DELETE CASCADE,
    CONSTRAINT UQ_Fragmentos_documento_orden UNIQUE (documento_id, orden)
);
GO

PRINT 'Esquema creado correctamente.';
GO
