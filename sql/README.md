# Base de datos (SQL Server)

Modelo de datos del sistema. Persiste la telemetría del compresor, los partes de mantenimiento, las predicciones de los modelos con su explicación SHAP, y la base de conocimiento del asistente prescriptivo.

## Scripts

| Fichero | Contenido |
|---|---|
| `01_schema.sql` | Tablas, claves, índices y restricciones. |
| `02_datos_maestros.sql` | Equipo monitorizado, los 4 partes de UCI, las 21 ventanas del informe del experto y los 5 días sospechosos del EDA. |
| `03_vistas.sql` | Vistas de consumo para modelado, dashboard y análisis. |

Motor: **SQL Server**, en local. 

## Montar la base

Desde la raíz del proyecto, en PowerShell o en un terminal normal:

```bash
.venv/Scripts/python -m src.data.ingest_sql
```

```bash
.venv/Scripts/python -m src.rag.to_sql
```

- **El primero** crea la base `TFM_MetroPT` si no existe y ejecuta los tres scripts. Después carga las 1,5 millones de lecturas del CSV en `Telemetria_MES` y da de alta los modelos de `artifacts/models/`. 
- **El segundo** carga las fichas del asistente.

Después, para llenar `Predicciones_ML` y `Explicaciones_SHAP` con la reproducción de junio-julio de 2020 (un minuto; también se puede repetir):

```bash
.venv/Scripts/python -m src.models.replay
```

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
    }
    Fragmentos_RAG {
        int fragmento_id PK
        nvarchar seccion
        nvarchar texto
        nvarchar fuentes
    }
```

