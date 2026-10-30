/* ===========================================================================
   TFM — Vistas de consumo

   Tres capas de consumo, cada una con su vista:

     Modelado    vw_TelemetriaEtiquetada   telemetría + variable objetivo
     Operación   vw_UltimasPredicciones    estado actual para el dashboard
     Análisis    vw_CicloTrabajoHorario    indicador físico de fuga por hora
                 vw_ImportanciaSenales     agregado de atribuciones SHAP

   Ejecutar después de 01_schema.sql.
   =========================================================================== */

SET NOCOUNT ON;
GO

IF OBJECT_ID('dbo.vw_TelemetriaEtiquetada', 'V') IS NOT NULL DROP VIEW dbo.vw_TelemetriaEtiquetada;
IF OBJECT_ID('dbo.vw_UltimasPredicciones', 'V')  IS NOT NULL DROP VIEW dbo.vw_UltimasPredicciones;
IF OBJECT_ID('dbo.vw_CicloTrabajoHorario', 'V')  IS NOT NULL DROP VIEW dbo.vw_CicloTrabajoHorario;
IF OBJECT_ID('dbo.vw_ImportanciaSenales', 'V')   IS NOT NULL DROP VIEW dbo.vw_ImportanciaSenales;
GO


-- Telemetría con la variable objetivo ya resuelta:
CREATE VIEW dbo.vw_TelemetriaEtiquetada
AS
SELECT t.equipo_id, t.fecha_hora, t.TP2, t.TP3, t.H1, t.DV_pressure, t.Reservoirs, t.Motor_current, t.Oil_temperature,
       t.COMP, t.DV_eletric, t.Towers, t.MPG, t.LPS, t.Pressure_switch, t.Oil_level, t.Caudal_impulses,
       CAST(CASE WHEN doc.tipo_fallo IS NULL THEN 0 ELSE 1 END AS BIT) AS failure, ISNULL(doc.tipo_fallo, N'normal') AS failure_type,
       CAST(CASE WHEN EXISTS (SELECT 1
                              FROM dbo.Historico_Incidencias AS x
                              WHERE x.equipo_id  = t.equipo_id
                                AND x.origen     = N'informe_experto'
                                AND x.confirmada = 1
                                AND t.fecha_hora BETWEEN x.fecha_inicio AND x.fecha_fin) THEN 1 ELSE 0 END AS BIT) AS failure_expert
FROM dbo.Telemetria_MES AS t OUTER APPLY (SELECT TOP (1) i.tipo_fallo
                                          FROM dbo.Historico_Incidencias AS i
                                          WHERE i.equipo_id  = t.equipo_id
                                            AND i.origen     <> N'informe_experto'
                                            AND i.confirmada = 1
                                            AND i.origen    <> N'informe_experto'
                                            AND t.fecha_hora BETWEEN i.fecha_inicio AND i.fecha_fin
                                          ORDER BY i.incidencia_id) AS doc;
GO


-- Última predicción de cada modelo activo, por equipo:
CREATE VIEW dbo.vw_UltimasPredicciones
AS
SELECT ultima.equipo_id, ultima.codigo_equipo, ultima.modelo, ultima.version, ultima.tipo_modelo,
       ultima.timestamp_dato, ultima.timestamp_prediccion, ultima.clase_predicha, ultima.probabilidad,
       ultima.puntuacion_anomalia
FROM (SELECT p.equipo_id, e.codigo AS codigo_equipo, m.nombre AS modelo, m.version, m.tipo_modelo, p.timestamp_dato,
             p.timestamp_prediccion, p.clase_predicha, p.probabilidad, p.puntuacion_anomalia, 
             ROW_NUMBER() OVER (PARTITION BY p.equipo_id, p.modelo_id ORDER BY p.timestamp_dato DESC) AS rn
      FROM dbo.Predicciones_ML AS p INNER JOIN dbo.Equipos AS e ON e.equipo_id = p.equipo_id
                                    INNER JOIN dbo.Modelos AS m ON m.modelo_id = p.modelo_id
      WHERE m.activo = 1) AS ultima
WHERE ultima.rn = 1;
GO


-- Ciclo de trabajo del compresor, agregado por hora:
CREATE VIEW dbo.vw_CicloTrabajoHorario
AS
SELECT t.equipo_id,DATEADD(HOUR, DATEDIFF(HOUR, 0, t.fecha_hora), 0)   AS hora, COUNT(*) AS muestras,
       CAST(100.0 * SUM(CAST(t.DV_eletric AS INT)) / NULLIF(COUNT(t.DV_eletric), 0) AS DECIMAL(5,2)) AS pct_en_carga,
       CAST(AVG(t.Motor_current) AS DECIMAL(8,4)) AS corriente_media, CAST(AVG(t.Oil_temperature) AS DECIMAL(8,4)) AS temp_aceite_media,
       CAST(MAX(ISNULL(inc.marca, 0)) AS BIT) AS en_incidencia
FROM dbo.Telemetria_MES AS t OUTER APPLY (SELECT TOP (1) 1 AS marca
                                          FROM dbo.Historico_Incidencias AS i
                                          WHERE i.equipo_id  = t.equipo_id
                                            AND i.origen     <> N'informe_experto'                      
                                            AND i.confirmada = 1
                                            AND t.fecha_hora BETWEEN i.fecha_inicio AND i.fecha_fin) AS inc
GROUP BY t.equipo_id, DATEADD(HOUR, DATEDIFF(HOUR, 0, t.fecha_hora), 0);
GO


-- Agregado de atribuciones SHAP por señal física:
CREATE VIEW dbo.vw_ImportanciaSenales
AS
SELECT p.equipo_id, m.nombre AS modelo, m.version, s.grupo, COUNT(*) AS n_apariciones,
       SUM(CASE WHEN s.orden = 1 THEN 1 ELSE 0 END) AS n_veces_principal,
       CAST(AVG(ABS(s.valor_shap)) AS DECIMAL(12,8)) AS impacto_medio,
       CAST(AVG(s.peso) AS DECIMAL(5,4))   AS peso_medio
FROM dbo.Explicaciones_SHAP AS s INNER JOIN dbo.Predicciones_ML AS p ON p.prediccion_id = s.prediccion_id
                                 INNER JOIN dbo.Modelos AS m  ON m.modelo_id = p.modelo_id
WHERE p.clase_predicha = 1
GROUP BY p.equipo_id, m.nombre, m.version, s.grupo;
GO

PRINT 'Vistas creadas correctamente.';
GO
