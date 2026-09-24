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
   docs/Data Description_Metro.pdf, que las atribuye a los partes de la
   empresa operadora ("failure reports provided by the company"), no al
   fabricante del compresor. Todas son fuga de aire con severidad alta, lo
   que convierte el problema en binario.
   --------------------------------------------------------------------------- */
/* Solo se reemplazan las incidencias que carga este script. Las
   confirmaciones que haya introducido el operario desde el dashboard
   (origen = 'confirmacion_operario') se conservan. */
DELETE FROM dbo.Historico_Incidencias
WHERE equipo_id = @equipo_id
  AND origen IN (N'parte_mantenimiento', N'informe_experto', N'analisis_eda');

/* Fechas de intervención tomadas de Davari et al. (SAC '24), Tabla 1. Ojo:
   el PDF de UCI las transcribe con una errata — dice "30 Apr" donde debe
   decir 30 de mayo. Se corrige aquí.

   La severidad de la incidencia #4 difiere entre fuentes: UCI la marca como
   alta, y tanto SAC '24 como DSAA 2021 como media. Aquí se conserva la de
   UCI porque esta fila ES el registro de UCI; la severidad media queda en su
   fila del informe del experto (#20), más abajo. */
INSERT INTO dbo.Historico_Incidencias
    (equipo_id, fecha_inicio, fecha_fin, fecha_mantenimiento, tipo_fallo,
     severidad, descripcion, origen, confirmada, confirmada_por)
VALUES
    (@equipo_id, '2020-04-18 00:00:00', '2020-04-18 23:59:00', '2020-04-19 01:00:00',
     N'fuga_aire', N'alta',
     N'Fuga de aire de alto estrés. Parte de mantenimiento de la operadora (Metro do Porto), publicado por UCI.',
     N'parte_mantenimiento', 1, N'INESC TEC'),

    (@equipo_id, '2020-05-29 23:30:00', '2020-05-30 06:00:00', '2020-05-30 12:00:00',
     N'fuga_aire', N'alta',
     N'Fuga de aire de alto estrés. SAC ''24 sitúa el fin en 29/05 23:59, pero DSAA 2021 parte la avería en dos ventanas (hasta 23:59 y hasta 06:00): se confirma el 30/05 06:00 de UCI.',
     N'parte_mantenimiento', 1, N'INESC TEC'),

    (@equipo_id, '2020-06-05 10:00:00', '2020-06-07 14:30:00', '2020-06-08 16:00:00',
     N'fuga_aire', N'alta',
     N'Fuga de aire de alto estrés. La telemetría se corta a las 14:19 del 7 de junio, once minutos antes del fin de la ventana.',
     N'parte_mantenimiento', 1, N'INESC TEC'),

    (@equipo_id, '2020-07-15 14:30:00', '2020-07-15 19:00:00', '2020-07-16 00:00:00',
     N'fuga_aire', N'alta',
     N'Fuga de aire. Única incidencia con degradación progresiva previa. SAC ''24 y DSAA 2021 la clasifican como severidad media.',
     N'parte_mantenimiento', 1, N'INESC TEC');
GO

/* ---------------------------------------------------------------------------
   Fallos de la APU reportados por el experto de la operadora

   Davari et al., DSAA 2021, Tabla II: 21 ventanas entre abril y julio de
   2020. Resumen en docs/papers/davari2021_dsaa.md; en Python, la misma
   lista está en src/config.py como EXPERT_FAILURE_WINDOWS.

   Van con origen propio ('informe_experto') y no como parte de
   mantenimiento, por tres motivos:
     - El tipo de fallo no viene desglosado: no todas son fugas de aire.
     - Varias ventanas son la misma avería partida a medianoche. Juntas
       forman 16 episodios, no 21.
     - Solo cubren abril-julio.

   Se marcan como confirmadas (las reportó el experto de la operadora), pero
   vw_TelemetriaEtiquetada las expone en una columna aparte
   (`failure_expert`), sin mezclarlas con la etiqueta de UCI (`failure`).
   Con qué etiqueta se entrena se decide en el módulo de modelado.

   Cuatro de ellas se solapan con los partes de UCI de arriba. Es esperado:
   son la misma avería vista por dos fuentes.
   --------------------------------------------------------------------------- */
DECLARE @eq INT = (SELECT equipo_id FROM dbo.Equipos WHERE codigo = N'APU-METRO-01');
DECLARE @fuente NVARCHAR(100) = N'Experto de Metro do Porto (Davari et al., DSAA 2021)';

INSERT INTO dbo.Historico_Incidencias
    (equipo_id, fecha_inicio, fecha_fin, tipo_fallo, severidad, descripcion,
     origen, confirmada, confirmada_por)
VALUES
    (@eq, '2020-04-12 11:50:00', '2020-04-12 23:30:00', N'fallo_apu', N'alta', N'Informe del experto #1. Coincide con un día sospechoso del EDA.',          N'informe_experto', 1, @fuente),
    (@eq, '2020-04-18 00:00:00', '2020-04-18 23:59:00', N'fallo_apu', N'alta', N'Informe del experto #2. Misma avería que el parte UCI #1.',              N'informe_experto', 1, @fuente),
    (@eq, '2020-04-19 00:00:00', '2020-04-19 01:30:00', N'fallo_apu', N'alta', N'Informe del experto #3. Continuación de la #2 tras la medianoche.',     N'informe_experto', 1, @fuente),
    (@eq, '2020-04-29 03:20:00', '2020-04-29 04:00:00', N'fallo_apu', N'alta', N'Informe del experto #4.',                                               N'informe_experto', 1, @fuente),
    (@eq, '2020-04-29 22:00:00', '2020-04-29 22:20:00', N'fallo_apu', N'alta', N'Informe del experto #5.',                                               N'informe_experto', 1, @fuente),
    (@eq, '2020-05-13 14:00:00', '2020-05-13 23:59:00', N'fallo_apu', N'alta', N'Informe del experto #6. Coincide con un día sospechoso del EDA.',       N'informe_experto', 1, @fuente),
    (@eq, '2020-05-18 05:00:00', '2020-05-18 05:30:00', N'fallo_apu', N'alta', N'Informe del experto #7.',                                               N'informe_experto', 1, @fuente),
    (@eq, '2020-05-19 10:10:00', '2020-05-19 11:00:00', N'fallo_apu', N'alta', N'Informe del experto #8.',                                               N'informe_experto', 1, @fuente),
    (@eq, '2020-05-19 22:10:00', '2020-05-19 23:59:00', N'fallo_apu', N'alta', N'Informe del experto #9.',                                               N'informe_experto', 1, @fuente),
    (@eq, '2020-05-20 00:00:00', '2020-05-20 20:00:00', N'fallo_apu', N'alta', N'Informe del experto #10. Continuación de la #9; día sospechoso del EDA.', N'informe_experto', 1, @fuente),
    (@eq, '2020-05-23 09:50:00', '2020-05-23 10:10:00', N'fallo_apu', N'alta', N'Informe del experto #11.',                                              N'informe_experto', 1, @fuente),
    (@eq, '2020-05-29 23:30:00', '2020-05-29 23:59:00', N'fallo_apu', N'alta', N'Informe del experto #12. Misma avería que el parte UCI #2.',            N'informe_experto', 1, @fuente),
    (@eq, '2020-05-30 00:00:00', '2020-05-30 06:00:00', N'fallo_apu', N'alta', N'Informe del experto #13. Continuación de la #12.',                     N'informe_experto', 1, @fuente),
    (@eq, '2020-06-01 15:00:00', '2020-06-01 15:40:00', N'fallo_apu', N'alta', N'Informe del experto #14.',                                              N'informe_experto', 1, @fuente),
    (@eq, '2020-06-03 10:00:00', '2020-06-03 11:00:00', N'fallo_apu', N'alta', N'Informe del experto #15.',                                              N'informe_experto', 1, @fuente),
    (@eq, '2020-06-05 10:00:00', '2020-06-05 23:59:00', N'fallo_apu', N'alta', N'Informe del experto #16. Misma avería que el parte UCI #3.',            N'informe_experto', 1, @fuente),
    (@eq, '2020-06-06 00:00:00', '2020-06-06 23:59:00', N'fallo_apu', N'alta', N'Informe del experto #17. Continuación de la #16.',                     N'informe_experto', 1, @fuente),
    (@eq, '2020-06-07 00:00:00', '2020-06-07 14:30:00', N'fallo_apu', N'alta', N'Informe del experto #18. Continuación de la #17.',                     N'informe_experto', 1, @fuente),
    (@eq, '2020-07-08 17:30:00', '2020-07-08 19:00:00', N'fallo_apu', N'alta', N'Informe del experto #19.',                                              N'informe_experto', 1, @fuente),
    (@eq, '2020-07-15 14:30:00', '2020-07-15 19:00:00', N'fallo_apu', N'media', N'Informe del experto #20. Misma avería que el parte UCI #4.',           N'informe_experto', 1, @fuente),
    (@eq, '2020-07-17 04:30:00', '2020-07-17 05:30:00', N'fallo_apu', N'alta', N'Informe del experto #21.',                                              N'informe_experto', 1, @fuente);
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

   Actualización (DSAA 2021): tres de los cinco días —12 abr, 13 may y
   20 may— aparecen en el informe del experto. Los otros dos, de marzo,
   caen fuera del periodo que cubre ese informe (abril-julio).
   --------------------------------------------------------------------------- */
DECLARE @equipo INT = (SELECT equipo_id FROM dbo.Equipos WHERE codigo = N'APU-METRO-01');

INSERT INTO dbo.Historico_Incidencias
    (equipo_id, fecha_inicio, fecha_fin, tipo_fallo, severidad, descripcion,
     origen, confirmada, confirmada_por)
VALUES
    (@equipo, '2020-03-12 00:00:00', '2020-03-12 23:59:00',
     N'sospecha_fuga', N'media',
     N'11 h con más del 80 % de tiempo en carga. Sin parte de mantenimiento asociado; fuera del periodo que cubre el informe del experto (abril-julio).',
     N'analisis_eda', 0, NULL),

    (@equipo, '2020-03-29 00:00:00', '2020-03-29 23:59:00',
     N'sospecha_fuga', N'media',
     N'19 h con más del 80 % de tiempo en carga. Sin parte de mantenimiento asociado; fuera del periodo que cubre el informe del experto (abril-julio).',
     N'analisis_eda', 0, NULL),

    (@equipo, '2020-04-12 00:00:00', '2020-04-12 23:59:00',
     N'sospecha_fuga', N'media',
     N'11 h con más del 80 % de tiempo en carga. Sin parte de UCI, pero corroborado por el informe del experto (#1, DSAA 2021).',
     N'analisis_eda', 0, NULL),

    (@equipo, '2020-05-13 00:00:00', '2020-05-13 23:59:00',
     N'sospecha_fuga', N'media',
     N'10 h con más del 80 % de tiempo en carga. Sin parte de UCI, pero corroborado por el informe del experto (#6, DSAA 2021).',
     N'analisis_eda', 0, NULL),

    (@equipo, '2020-05-20 00:00:00', '2020-05-20 23:59:00',
     N'sospecha_fuga', N'media',
     N'19 h con más del 80 % de tiempo en carga. Sin parte de UCI, pero corroborado por el informe del experto (#9-#10, DSAA 2021).',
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
