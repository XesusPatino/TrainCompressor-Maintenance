/* ===========================================================================
   TFM — Datos maestros e incidencias documentadas

   Carga el equipo monitorizado y los partes de mantenimiento. La telemetría
   (1,5 millones de filas) NO se carga desde aquí: se ingiere por lotes desde
   Python, porque un script de INSERT con ese volumen es inmanejable.

   Ejecutar después de 01_schema.sql.
   =========================================================================== */

SET NOCOUNT ON;
GO

/* ---------------------------------------------------------------------------
   Equipo monitorizado
   --------------------------------------------------------------------------- */
/* El script es reejecutable: no borra el equipo (arrastraría la telemetría
   ya ingerida por la clave ajena), solo lo crea si falta. */
IF NOT EXISTS (SELECT 1 FROM dbo.Equipos WHERE codigo = N'APU-METRO-01')
BEGIN
    INSERT INTO dbo.Equipos (codigo, descripcion, tipo_equipo, ubicacion, fabricante)
    VALUES (N'APU-METRO-01',
            N'Unidad de producción de aire (APU) del compresor de un tren de metro',
            N'Compresor de aire',
            N'Metro de Oporto, Portugal',
            N'MetroPT (INESC TEC)');
END
GO

DECLARE @equipo_id INT = (SELECT equipo_id FROM dbo.Equipos WHERE codigo = N'APU-METRO-01');

/* ---------------------------------------------------------------------------
   Incidencias documentadas en los partes de mantenimiento

   Las cuatro proceden de la tabla "Failure Information" de
   docs/Data Description_Metro.pdf. Todas son fuga de aire con severidad
   alta, lo que convierte el problema en binario.
   --------------------------------------------------------------------------- */
/* Solo se reemplazan las incidencias que carga este script. Las
   confirmaciones que haya introducido el operario desde el dashboard
   (origen = 'confirmacion_operario') se conservan. */
DELETE FROM dbo.Historico_Incidencias
WHERE equipo_id = @equipo_id
  AND origen IN (N'parte_mantenimiento', N'analisis_eda');

INSERT INTO dbo.Historico_Incidencias
    (equipo_id, fecha_inicio, fecha_fin, tipo_fallo, severidad, descripcion,
     origen, confirmada, confirmada_por)
VALUES
    (@equipo_id, '2020-04-18 00:00:00', '2020-04-18 23:59:00',
     N'fuga_aire', N'alta',
     N'Fuga de aire de alto estrés. Parte de mantenimiento del fabricante.',
     N'parte_mantenimiento', 1, N'INESC TEC'),

    (@equipo_id, '2020-05-29 23:30:00', '2020-05-30 06:00:00',
     N'fuga_aire', N'alta',
     N'Fuga de aire de alto estrés. Intervención de mantenimiento el 30 de abril a las 12:00.',
     N'parte_mantenimiento', 1, N'INESC TEC'),

    (@equipo_id, '2020-06-05 10:00:00', '2020-06-07 14:30:00',
     N'fuga_aire', N'alta',
     N'Fuga de aire de alto estrés. Intervención de mantenimiento el 8 de junio a las 16:00.',
     N'parte_mantenimiento', 1, N'INESC TEC'),

    (@equipo_id, '2020-07-15 14:30:00', '2020-07-15 19:00:00',
     N'fuga_aire', N'alta',
     N'Fuga de aire de alto estrés. Intervención de mantenimiento el 16 de julio a las 00:00.',
     N'parte_mantenimiento', 1, N'INESC TEC');
GO

/* ---------------------------------------------------------------------------
   Episodios sospechosos detectados en el análisis exploratorio

   El EDA (notebooks/01_eda.ipynb, sección 9) encontró días con el compresor
   en carga casi permanente — el mismo comportamiento que en las cuatro
   incidencias documentadas — sin ningún parte asociado.

   Se registran con `confirmada = 0` y `origen = 'analisis_eda'` por dos
   razones. La primera es de trazabilidad: dejan constancia de un hallazgo
   que de otro modo se perdería. La segunda es metodológica: NO deben entrar
   en el entrenamiento, porque no están verificados, y por eso la vista
   vw_TelemetriaEtiquetada filtra por `confirmada = 1`. Su utilidad real
   llega en el análisis de errores, donde permiten distinguir un falso
   positivo genuino de una avería que nadie documentó.
   --------------------------------------------------------------------------- */
DECLARE @equipo INT = (SELECT equipo_id FROM dbo.Equipos WHERE codigo = N'APU-METRO-01');

INSERT INTO dbo.Historico_Incidencias
    (equipo_id, fecha_inicio, fecha_fin, tipo_fallo, severidad, descripcion,
     origen, confirmada, confirmada_por)
VALUES
    (@equipo, '2020-03-12 00:00:00', '2020-03-12 23:59:00',
     N'sospecha_fuga', N'media',
     N'11 h con más del 80 % de tiempo en carga. Sin parte de mantenimiento asociado.',
     N'analisis_eda', 0, NULL),

    (@equipo, '2020-03-29 00:00:00', '2020-03-29 23:59:00',
     N'sospecha_fuga', N'media',
     N'19 h con más del 80 % de tiempo en carga. Sin parte de mantenimiento asociado.',
     N'analisis_eda', 0, NULL),

    (@equipo, '2020-04-12 00:00:00', '2020-04-12 23:59:00',
     N'sospecha_fuga', N'media',
     N'11 h con más del 80 % de tiempo en carga. Sin parte de mantenimiento asociado.',
     N'analisis_eda', 0, NULL),

    (@equipo, '2020-05-13 00:00:00', '2020-05-13 23:59:00',
     N'sospecha_fuga', N'media',
     N'10 h con más del 80 % de tiempo en carga. Sin parte de mantenimiento asociado.',
     N'analisis_eda', 0, NULL),

    (@equipo, '2020-05-20 00:00:00', '2020-05-20 23:59:00',
     N'sospecha_fuga', N'media',
     N'19 h con más del 80 % de tiempo en carga. Sin parte de mantenimiento asociado.',
     N'analisis_eda', 0, NULL);
GO

PRINT 'Datos maestros cargados.';
GO

SELECT
    e.codigo                AS equipo,
    i.origen,
    i.confirmada,
    COUNT(*)                AS n_incidencias,
    SUM(i.duracion_horas)   AS horas_totales
FROM dbo.Historico_Incidencias AS i
INNER JOIN dbo.Equipos AS e ON e.equipo_id = i.equipo_id
GROUP BY e.codigo, i.origen, i.confirmada
ORDER BY i.origen;
GO
