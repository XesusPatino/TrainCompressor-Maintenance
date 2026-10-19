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


/* ---------------------------------------------------------------------------
   Telemetría con la variable objetivo ya resuelta.

   Es la vista que consume el entrenamiento, y su valor está en el filtro:
   solo cuenta como fallo lo que procede de una incidencia CONFIRMADA. Los
   episodios sospechosos detectados en el EDA quedan fuera de la etiqueta a
   propósito — no están verificados, y entrenar con ellos sería dar por
   cierto lo que solo es un indicio.

   Expone dos etiquetas, en columnas separadas:
     failure          partes de mantenimiento de UCI y confirmaciones del
                      operario. Es la etiqueta por defecto del proyecto.
     failure_expert   las 21 ventanas del informe del experto (DSAA 2021).
                      Más completa, pero sin tipo de fallo desglosado.
   El modelo elige con cuál entrenar; la vista no decide por él.

   Se resuelve con OUTER APPLY / EXISTS y no con LEFT JOIN a propósito: las
   ventanas del experto se solapan con los partes de UCI, y un LEFT JOIN
   devolvería la misma fila de telemetría dos veces. Duplicar muestras de
   fallo inflaría la clase positiva sin que nada avisara del error.
   --------------------------------------------------------------------------- */
CREATE VIEW dbo.vw_TelemetriaEtiquetada
AS
SELECT
    t.equipo_id,
    t.fecha_hora,
    t.TP2, t.TP3, t.H1, t.DV_pressure, t.Reservoirs,
    t.Motor_current, t.Oil_temperature,
    t.COMP, t.DV_eletric, t.Towers, t.MPG,
    t.LPS, t.Pressure_switch, t.Oil_level, t.Caudal_impulses,
    CAST(CASE WHEN doc.tipo_fallo IS NULL THEN 0 ELSE 1 END AS BIT) AS failure,
    ISNULL(doc.tipo_fallo, N'normal') AS failure_type,
    CAST(CASE WHEN EXISTS (
             SELECT 1
             FROM dbo.Historico_Incidencias AS x
             WHERE x.equipo_id  = t.equipo_id
               AND x.origen     = N'informe_experto'
               AND x.confirmada = 1
               AND t.fecha_hora BETWEEN x.fecha_inicio AND x.fecha_fin
         ) THEN 1 ELSE 0 END AS BIT) AS failure_expert
FROM dbo.Telemetria_MES AS t
OUTER APPLY (
    SELECT TOP (1) i.tipo_fallo
    FROM dbo.Historico_Incidencias AS i
    WHERE i.equipo_id  = t.equipo_id
      AND i.confirmada = 1
      AND i.origen    <> N'informe_experto'
      AND t.fecha_hora BETWEEN i.fecha_inicio AND i.fecha_fin
    ORDER BY i.incidencia_id
) AS doc;
GO


/* ---------------------------------------------------------------------------
   Última predicción de cada modelo activo, por equipo.

   El dashboard necesita responder "¿cómo está ahora el compresor?" sin
   recorrer un histórico de millones de filas. ROW_NUMBER sobre el índice
   (equipo_id, timestamp_dato DESC) resuelve la consulta con una sola
   búsqueda por equipo y modelo.
   --------------------------------------------------------------------------- */
CREATE VIEW dbo.vw_UltimasPredicciones
AS
SELECT
    ultima.equipo_id,
    ultima.codigo_equipo,
    ultima.modelo,
    ultima.version,
    ultima.tipo_modelo,
    ultima.timestamp_dato,
    ultima.timestamp_prediccion,
    ultima.clase_predicha,
    ultima.probabilidad,
    ultima.puntuacion_anomalia
FROM (
    SELECT
        p.equipo_id,
        e.codigo            AS codigo_equipo,
        m.nombre            AS modelo,
        m.version,
        m.tipo_modelo,
        p.timestamp_dato,
        p.timestamp_prediccion,
        p.clase_predicha,
        p.probabilidad,
        p.puntuacion_anomalia,
        ROW_NUMBER() OVER (PARTITION BY p.equipo_id, p.modelo_id
                           ORDER BY p.timestamp_dato DESC) AS rn
    FROM dbo.Predicciones_ML AS p
    INNER JOIN dbo.Equipos AS e ON e.equipo_id = p.equipo_id
    INNER JOIN dbo.Modelos AS m ON m.modelo_id = p.modelo_id
    WHERE m.activo = 1
) AS ultima
WHERE ultima.rn = 1;
GO


/* ---------------------------------------------------------------------------
   Ciclo de trabajo del compresor, agregado por hora.

   Materializa en SQL el indicador que el EDA identificó como firma física de
   la fuga: el porcentaje de tiempo en carga. En operación normal ronda el
   14 %; durante las cuatro incidencias documentadas se sitúa entre el 97 % y
   el 100 %, porque el compresor no alcanza la presión de corte y deja de
   volver a vacío.

   `muestras` permite descartar las horas mal cubiertas: con muestreo cada
   10 s corresponden 360 muestras por hora, y el registro tiene 331
   interrupciones. Sin ese filtro, una hora con cuatro muestras pesaría lo
   mismo que una completa.

   Corregido el 24/09/2026: la incidencia se resolvía con un LEFT JOIN, que
   duplicaba cada muestra cubierta a la vez por un parte de UCI y por una
   ventana del experto (las cuatro averías de UCI). En esas horas `muestras`
   salía doblada y el % en carga y las medias se sesgaban hacia los minutos
   de avería. Se resuelve con OUTER APPLY / TOP (1), igual que en
   vw_TelemetriaEtiquetada: como mucho una fila por muestra.

   El % en carga se divide por las lecturas válidas de `DV_eletric`, no por
   todas las filas: si la ingesta anula las caídas del bloque digital
   (`mask_digital_dropouts()` en Python), una lectura nula no debe contar
   como «en vacío». Con los datos crudos, sin nulos, el resultado es el
   mismo.
   --------------------------------------------------------------------------- */
CREATE VIEW dbo.vw_CicloTrabajoHorario
AS
SELECT
    t.equipo_id,
    DATEADD(HOUR, DATEDIFF(HOUR, 0, t.fecha_hora), 0)   AS hora,
    COUNT(*)                                            AS muestras,
    CAST(100.0 * SUM(CAST(t.DV_eletric AS INT))
         / NULLIF(COUNT(t.DV_eletric), 0)
         AS DECIMAL(5,2))                               AS pct_en_carga,
    CAST(AVG(t.Motor_current) AS DECIMAL(8,4))          AS corriente_media,
    CAST(AVG(t.Oil_temperature) AS DECIMAL(8,4))        AS temp_aceite_media,
    CAST(MAX(ISNULL(inc.marca, 0)) AS BIT)              AS en_incidencia
FROM dbo.Telemetria_MES AS t
OUTER APPLY (
    SELECT TOP (1) 1 AS marca
    FROM dbo.Historico_Incidencias AS i
    WHERE i.equipo_id  = t.equipo_id
      AND i.confirmada = 1
      AND t.fecha_hora BETWEEN i.fecha_inicio AND i.fecha_fin
) AS inc
GROUP BY t.equipo_id, DATEADD(HOUR, DATEDIFF(HOUR, 0, t.fecha_hora), 0);
GO


/* ---------------------------------------------------------------------------
   Agregado de atribuciones SHAP por señal física.

   Responde a "qué señales están explicando las alertas" sin abrir
   predicción por predicción. Es el respaldo de la pestaña de explicabilidad
   del dashboard y, sobre todo, la forma de detectar que el modelo se ha
   empezado a apoyar en una señal que no debería — por ejemplo la
   temperatura del aceite, cuyo AUC el EDA encontró inflado por la estación.
   Agrega por `grupo` y no por variable: las variables de una misma señal
   se reparten el mérito de forma arbitraria (notebooks/05_shap.ipynb).

   Dos medidas de cuánto pesa cada señal:
     impacto_medio  la contribución SHAP media, en la escala del modelo (en
                    XGBoost, el logit): sirve para comparar señales de un
                    mismo modelo, no entre modelos.
     peso_medio     la parte media del empuje hacia la alarma (0-1), la que ve
                    el operario. No depende de la escala (añadida el 19/10/2026).
   --------------------------------------------------------------------------- */
CREATE VIEW dbo.vw_ImportanciaSenales
AS
SELECT
    p.equipo_id,
    m.nombre                            AS modelo,
    m.version,
    s.grupo,
    COUNT(*)                            AS n_apariciones,
    SUM(CASE WHEN s.orden = 1 THEN 1 ELSE 0 END) AS n_veces_principal,
    CAST(AVG(ABS(s.valor_shap)) AS DECIMAL(12,8)) AS impacto_medio,
    CAST(AVG(s.peso) AS DECIMAL(5,4))   AS peso_medio
FROM dbo.Explicaciones_SHAP AS s
INNER JOIN dbo.Predicciones_ML AS p ON p.prediccion_id = s.prediccion_id
INNER JOIN dbo.Modelos AS m         ON m.modelo_id     = p.modelo_id
WHERE p.clase_predicha = 1
GROUP BY p.equipo_id, m.nombre, m.version, s.grupo;
GO

PRINT 'Vistas creadas correctamente.';
GO
