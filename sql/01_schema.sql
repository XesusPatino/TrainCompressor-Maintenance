/* ===========================================================================
   Sistema Integrado de Mantenimiento Predictivo y Prescriptivo en Entornos MES mediante Aprendizaje Automático, XAI y RAG
   Módulo 1: esquema de base de datos
   Autor: Xesús Patiño Martínez

   Modelo de datos del sistema. Siete tablas en tres bloques:

     Maestro        Equipos
     Operación      Telemetria_MES, Historico_Incidencias
     Inteligencia   Modelos, Predicciones_ML, Explicaciones_SHAP, Base_Conocimiento_RAG, Fragmentos_RAG
   =========================================================================== */

SET NOCOUNT ON;
GO


-- Limpieza previa, en orden inverso de dependencias. 
IF OBJECT_ID('dbo.Explicaciones_SHAP', 'U')    IS NOT NULL DROP TABLE dbo.Explicaciones_SHAP;
IF OBJECT_ID('dbo.Historico_Incidencias', 'U') IS NOT NULL DROP TABLE dbo.Historico_Incidencias;
IF OBJECT_ID('dbo.Predicciones_ML', 'U')       IS NOT NULL DROP TABLE dbo.Predicciones_ML;
IF OBJECT_ID('dbo.Fragmentos_RAG', 'U')        IS NOT NULL DROP TABLE dbo.Fragmentos_RAG;
IF OBJECT_ID('dbo.Base_Conocimiento_RAG', 'U') IS NOT NULL DROP TABLE dbo.Base_Conocimiento_RAG;
IF OBJECT_ID('dbo.Telemetria_MES', 'U')        IS NOT NULL DROP TABLE dbo.Telemetria_MES;
IF OBJECT_ID('dbo.Modelos', 'U')               IS NOT NULL DROP TABLE dbo.Modelos;
IF OBJECT_ID('dbo.Equipos', 'U')               IS NOT NULL DROP TABLE dbo.Equipos;
GO

/* ===========================================================================
   BLOQUE 1 — MAESTRO
   =========================================================================== */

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

-- Telemetría cruda del compresor: 15 señales a 0,1 Hz.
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

    -- Señales digitales (0/1).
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


-- Partes de mantenimiento e incidencias confirmadas.
CREATE TABLE dbo.Historico_Incidencias
(
    incidencia_id       INT             IDENTITY(1,1) NOT NULL,
    equipo_id           INT             NOT NULL,
    fecha_inicio        DATETIME2(0)    NOT NULL,
    fecha_fin           DATETIME2(0)    NOT NULL,
    fecha_mantenimiento DATETIME2(0)    NULL,

    tipo_fallo          NVARCHAR(50)    NOT NULL,
    severidad           NVARCHAR(20)    NOT NULL,
    descripcion         NVARCHAR(500)   NULL,

    -- Trazabilidad del origen de la incidencia.
    origen              NVARCHAR(30)    NOT NULL,
    confirmada          BIT             NOT NULL CONSTRAINT DF_Incidencias_confirmada DEFAULT 1,
    confirmada_por      NVARCHAR(100)   NULL,
    prediccion_id       BIGINT          NULL,   

    fecha_registro      DATETIME2(0)    NOT NULL CONSTRAINT DF_Incidencias_fecha_registro DEFAULT SYSUTCDATETIME(),

    -- Duración calculada, para no repetir el DATEDIFF en cada consulta.
    duracion_horas      AS CAST(DATEDIFF(MINUTE, fecha_inicio, fecha_fin) / 60.0 AS DECIMAL(9,2)) PERSISTED,

    CONSTRAINT PK_Historico_Incidencias PRIMARY KEY CLUSTERED (incidencia_id),
    CONSTRAINT FK_Incidencias_Equipos FOREIGN KEY (equipo_id)
        REFERENCES dbo.Equipos (equipo_id),
    CONSTRAINT CK_Incidencias_fechas   CHECK (fecha_fin > fecha_inicio),
    CONSTRAINT CK_Incidencias_severidad CHECK (severidad IN (N'baja', N'media', N'alta')),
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

-- Registro de modelos entrenados.
CREATE TABLE dbo.Modelos
(
    modelo_id           INT             IDENTITY(1,1) NOT NULL,
    nombre              NVARCHAR(100)   NOT NULL,
    version             NVARCHAR(20)    NOT NULL,
    tipo_modelo         NVARCHAR(30)    NOT NULL,   -- supervisado | anomalia
    algoritmo           NVARCHAR(50)    NOT NULL,   -- RandomForest, XGBoost, IsolationForest...
    fecha_entrenamiento DATETIME2(0)    NOT NULL,
    split_tipo          NVARCHAR(20)    NOT NULL CONSTRAINT DF_Modelos_split DEFAULT N'temporal',
    split_fecha_corte   DATETIME2(0)    NULL,
    etiqueta            NVARCHAR(200)   NULL,   -- UCI o experto
    periodo_inicio      DATETIME2(0)    NULL,   -- inicio del entrenamiento
    periodo_fin         DATETIME2(0)    NULL,   -- fin del entrenamiento
    umbral              DECIMAL(9,6)    NULL,
    alarma_hueco_min    INT             NULL,   -- un hueco más corto no rompe la alarma
    alarma_duracion_min INT             NULL,   -- una alarma más corta se descarta

    variables           NVARCHAR(MAX)   NULL,   -- JSON: variables de entrada, en su orden
    metricas            NVARCHAR(MAX)   NULL,   -- JSON: roc_auc, f1, matriz de confusión
    ruta_artefacto      NVARCHAR(300)   NULL,   -- .joblib en artifacts/models/
    activo              BIT             NOT NULL CONSTRAINT DF_Modelos_activo DEFAULT 0,

    CONSTRAINT PK_Modelos PRIMARY KEY CLUSTERED (modelo_id),
    CONSTRAINT UQ_Modelos_nombre_version UNIQUE (nombre, version),
    CONSTRAINT CK_Modelos_tipo  CHECK (tipo_modelo IN (N'supervisado', N'anomalia')),
    CONSTRAINT CK_Modelos_split CHECK (split_tipo IN (N'temporal', N'aleatorio')),
    CONSTRAINT CK_Modelos_metricas_json CHECK (metricas IS NULL OR ISJSON(metricas) = 1),
    CONSTRAINT CK_Modelos_variables_json CHECK (variables IS NULL OR ISJSON(variables) = 1)
);
GO


-- Predicciones emitidas por los modelos.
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

-- Patrón de acceso del dashboard: "últimas predicciones de este equipo".
CREATE NONCLUSTERED INDEX IX_Predicciones_equipo_dato
    ON dbo.Predicciones_ML (equipo_id, timestamp_dato DESC)
    INCLUDE (clase_predicha, probabilidad, modelo_id);
GO

-- Cierre del bucle de retroalimentación: la incidencia que confirma el operario. 
ALTER TABLE dbo.Historico_Incidencias
    ADD CONSTRAINT FK_Incidencias_Prediccion FOREIGN KEY (prediccion_id)
        REFERENCES dbo.Predicciones_ML (prediccion_id);
GO

--Atribuciones SHAP de cada predicción.
CREATE TABLE dbo.Explicaciones_SHAP
(
    explicacion_id      BIGINT          IDENTITY(1,1) NOT NULL,
    prediccion_id       BIGINT          NOT NULL,
    grupo               NVARCHAR(50)    NOT NULL,   -- señal física: 'DV_pressure', 'Ciclo de trabajo'...
    senal               NVARCHAR(50)    NOT NULL,   -- variable principal del grupo
    valor_shap          DECIMAL(12,8)   NOT NULL,   -- contribución del grupo a la salida del modelo (en XGBoost, el logit)
    peso                DECIMAL(5,4)    NULL,       -- parte del empuje hacia la alarma (0-1): lo que ve el operario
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


-- Base de conocimiento del asistente prescriptivo: una fila por ficha.
CREATE TABLE dbo.Base_Conocimiento_RAG
(
    documento_id        INT             IDENTITY(1,1) NOT NULL,
    codigo              NVARCHAR(10)    NOT NULL,   -- F1 ... F8
    titulo              NVARCHAR(200)   NOT NULL,
    tipo                NVARCHAR(20)    NOT NULL,
    senales_relacionadas NVARCHAR(300)  NULL,       -- lista separada por comas
    fecha_alta          DATETIME2(0)    NOT NULL CONSTRAINT DF_Conocimiento_fecha DEFAULT SYSUTCDATETIME(),
    activo              BIT             NOT NULL CONSTRAINT DF_Conocimiento_activo DEFAULT 1,

    CONSTRAINT PK_Base_Conocimiento_RAG PRIMARY KEY CLUSTERED (documento_id),
    CONSTRAINT UQ_Conocimiento_codigo UNIQUE (codigo),
    CONSTRAINT CK_Conocimiento_tipo CHECK (tipo IN (
        N'averia', N'no_averia', N'sin_explicar', N'glosario'))
);
GO



-- Fragmentos de las fichas: una fila por frase, con sus fuentes.
CREATE TABLE dbo.Fragmentos_RAG
(
    fragmento_id        INT             IDENTITY(1,1) NOT NULL,
    documento_id        INT             NOT NULL,
    orden               INT             NOT NULL,
    seccion             NVARCHAR(50)    NOT NULL,
    texto               NVARCHAR(MAX)   NOT NULL,
    fuentes             NVARCHAR(200)   NOT NULL,   -- p. ej. 'DOE-SB, CAC-F5'

    CONSTRAINT PK_Fragmentos_RAG PRIMARY KEY CLUSTERED (fragmento_id),
    CONSTRAINT FK_Fragmentos_Documento FOREIGN KEY (documento_id)
        REFERENCES dbo.Base_Conocimiento_RAG (documento_id) ON DELETE CASCADE,
    CONSTRAINT UQ_Fragmentos_documento_orden UNIQUE (documento_id, orden),
    CONSTRAINT CK_Fragmentos_seccion CHECK (seccion IN (
        N'Qué es', N'Cómo se ve en las señales', N'Qué comprobar',
        N'Gravedad', N'Casos documentados'))
);
GO

PRINT 'Esquema creado correctamente.';
GO
