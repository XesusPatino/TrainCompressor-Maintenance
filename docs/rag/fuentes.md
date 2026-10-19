# Catálogo de fuentes del asistente RAG

Registro de cada documento de la base de conocimiento: de dónde sale, con qué licencia y para qué se usa. Los ficheros están en `docs/rag/fuentes/`, **fuera de git** (ver `.gitignore`). Este catálogo sí se versiona y basta para volver a descargarlos en otro equipo.

**Identificadores.** Las fichas (`docs/rag/fichas/`) citan cada fuente por su identificador entre corchetes, p. ej. `[MPT22]`. Un identificador que no esté en este catálogo es un error.

**Fecha de consulta y descarga de todo lo marcado como descargado:** 24/09/2026.

---

## Fuentes externas descargadas

| ID | Documento | Origen | Tamaño | Licencia (comprobada en el propio documento) | Texto | Uso |
|---|---|---|---|---|---|---|
| `MPT22` | Veloso, Ribeiro, Gama y Pereira, *The MetroPT dataset for predictive maintenance*, **Scientific Data 9:764** (2022). `s41597-022-01877-3.pdf` | [nature.com](https://www.nature.com/articles/s41597-022-01877-3) · [PMC9747912](https://pmc.ncbi.nlm.nih.gov/articles/PMC9747912/) | 1,7 MB | **CC BY 4.0**: se puede usar y citar | Sí (8 págs.) | Averías por componente, consecuencias, requisito de 2 h, descripción de señales. **Otro dataset (2022)**: ver las notas. |
| `DOE-SB` | U.S. DOE y Compressed Air Challenge, *Improving Compressed Air System Performance: A Sourcebook for Industry*, 3.ª ed. `Improving_Compressed_Air-Sourcebook.pdf` | [compressedairchallenge.org](https://www.compressedairchallenge.org/data/sites/1/media/library/sourcebook/Improving_Compressed_Air-Sourcebook.pdf) | 2,4 MB | Publicación del DOE hecha con el CAC. **No se ha encontrado aviso de derechos**: uso interno, no redistribuir | Sí (114 págs.) | Fugas (149 líneas las mencionan), secadores (122), purgas de condensado, mantenimiento |
| `DOE-T3` | U.S. DOE, *Minimize Compressed Air Leaks*, Compressed Air Tip Sheet #3 (agosto de 2004). `compressed_air3.pdf` | [energy.gov](https://www.energy.gov/sites/prod/files/2014/05/f16/compressed_air3.pdf) | 0,27 MB | Publicación del gobierno de EE. UU.; **incluye un elemento de terceros** «used with permission». Uso interno | Sí (2 págs.) | Detección y efectos de las fugas |
| `CAC-F3` | *Compressed Air System Audits*, Fact Sheet #3 del Sourcebook (abril de 1998) `factsheet03.pdf` | [compressedairchallenge.org](https://www.compressedairchallenge.org/data/sites/1/media/library/factsheets/factsheet03.pdf) | 0,19 MB | Sin aviso localizado. Uso interno | Sí (3 págs.) | Auditoría de sistemas: fugas, demanda |
| `CAC-F5` | *Maintenance of Compressed Air Systems for Peak Performance*, Fact Sheet #5 del Sourcebook (abril de 1998). `factsheet05.pdf` | [compressedairchallenge.org](https://www.compressedairchallenge.org/data/sites/1/media/library/factsheets/factsheet05.pdf) | 0,19 MB | Sin aviso localizado. Uso interno | Sí (3 págs.) | Lista de mantenimiento: filtros de admisión, purgas de condensado; menciona secadores una vez |
| `CAC-DRY` | R. Marshall para el Compressed Air Challenge, *Desiccant Air Dryer Control: Seeing Isn't Always Believing* (2015). `2015-08-CABP.pdf` | [compressedairchallenge.org](https://www.compressedairchallenge.org/data/sites/1/media/library/articles/2015-08-CABP.pdf) | 0,65 MB | Artículo de revista; sin licencia abierta. Uso interno | Sí (6 págs.) | Controles de reducción del aire de purga en secadores de desecante y los problemas ocultos que causan |
| `PAT-KB1` | Merkel et al. (Knorr-Bremse), **US 10,493,970 B2** (2019): método y dispositivo de control del secador de aire de un sistema de alimentación de aire, en particular para un vehículo ferroviario. `US10493970.pdf` | [USPTO](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10493970) | 0,60 MB | Patente de EE. UU. | **No: imagen escaneada** | Secador ferroviario. Pendiente de versión de texto |
| `PAT-KB2` | Urra et al. (Knorr-Bremse), **US 9,333,459 B2** (2016): dispositivo de secado de aire para un vehículo ferroviario. `US9333459.pdf` | [USPTO](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/9333459) | 0,61 MB | Patente de EE. UU. | **No: imagen escaneada** | Secador ferroviario. Pendiente de versión de texto |
| `PAT-GE` | Pervaiz (General Electric), **US 7,509,233 B2** (2009): diagnóstico para identificar el componente averiado en un sistema de compresor de aire a bordo de una locomotora. `US7509233.pdf` | [USPTO](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/7509233) | 0,74 MB | Patente de EE. UU. | **No: imagen escaneada** | Distingue averías reparables a bordo y en taller. Pendiente de versión de texto |

Títulos y licencias comprobados sobre cada fichero descargado; en las patentes, sobre la imagen de la primera página. Que una publicación sea del gobierno de EE. UU. no se ha tratado como dominio público cuando el documento no lo dice.

## Fuentes del propio proyecto

| ID | Fuente | Qué aporta |
|---|---|---|
| `UCI-DD` | `docs/Data Description_Metro.pdf` (UCI, dataset 791) | Función de cada señal de MetroPT-3 y los 4 partes de avería |
| `DSAA21` | `docs/papers/davari2021_dsaa.md` | Las 21 ventanas del experto de la operadora |
| `NB01` | `notebooks/01_eda.ipynb` | Análisis exploratorio: tramos congelados y lecturas con las digitales a cero (secc. 2.4), firmas A y B (secc. 9), aceite frente a su mes (secc. 10.1), periodos sin etiqueta (secc. 11) |
| `NB03` | `notebooks/03_modelo_supervisado.ipynb` | Falsas alarmas de la regla con el motor parado; la alarma del 8 de junio |
| `NB04` | `notebooks/04_isolation_forest.ipynb` | Falsas alarmas de arranque del detector no supervisado |
| `NB05` | `notebooks/05_shap.ipynb` | Motivos de cada alarma por señal física; el modelo no usa `LPS` |
| `CFG` | `src/config.py` | Zonas grises (`UNLABELED_ANOMALIES`) con su motivo; parámetros del proyecto |

## Pendientes

Enlaces comprobados el 24/09/2026, solo con la cabecera HTTP, sin descargar:

| Documento | Estado | Qué hace falta |
|---|---|---|
| Purdue, *Air Compressor Systems for Passenger Rail Applications* ([enlace](https://docs.lib.purdue.edu/cgi/viewcontent.cgi?article=2917&context=icec)) | 403 a la descarga automática | Que lo descargue el autor desde el navegador |
| APTA-BTS-BC-RP-010-20, *Troubleshooting Transit Bus Air Systems* ([enlace](https://www.apta.com/wp-content/uploads/APTA-BTS-BC-RP-010-20.pdf)) | 403 | Igual |
| Guía VADEN, *Compresor de aire: fallos, sustitución y mantenimiento* ([enlace](https://vadenoriginal.com/docs/compresor-de-aire-fallos-sustitucion-mantenimiento.pdf)) | 403 | Igual; es la única fuente en español |
| Hojas de datos IFM PT5414, LEM AT-B420L y WIKA TC12-M (referencias de `MPT22`) | IFM: 404. LEM y WIKA: sin respuesta | Buscar su enlace vigente en la web del fabricante |
| Barros et al. (2020), reglas de alerta sobre la APU (Springer) | De pago; **sin leer** | No se cita en ninguna ficha hasta tenerlo |
| 49 CFR 232 ([eCFR](https://www.ecfr.gov/current/title-49/subtitle-B/chapter-II/part-232)) | Público, en HTML | Decidir si entra: es normativa de EE. UU., no de Portugal |
| Texto de las tres patentes | Los PDF de la USPTO son imágenes | Versión de texto (p. ej. Google Patents), que sería otra descarga con permiso, u OCR |

## Notas que las fichas deben respetar

- **`MPT22` describe otro dataset** (MetroPT, enero-junio de 2022). No consta que sea la misma unidad que MetroPT-3. Sus averías se citan como «casos documentados en una unidad del mismo tipo de la misma operadora», nunca como averías de MetroPT-3.
- **`MPT22` frente a arXiv 2207.05466v3.** La versión de arXiv asigna el secador y los «clients» a las ventanas contrarias. Se sigue la publicada.
- **Discrepancias entre `MPT22` y `UCI-DD` en la descripción de señales:**
  - **H1:** en `UCI-DD`, presión por la caída al descargar el separador ciclónico; en `MPT22`, válvula que se activa por encima de 10,2 bar.
  - **`Pressure_switch`:** en `UCI-DD`, descarga en las torres de secado; en `MPT22`, presión detectada en la válvula piloto.
  - **`Reservoirs`:** en `UCI-DD`, «the downstream pressure of the reservoirs», que debe ser próxima a la del panel (`TP3`); en `MPT22`, la presión dentro de los depósitos de aire. No se contradicen si se lee como la presión de los depósitos, que están aguas abajo del panel, como en la figura 4 de `DSAA21`. Hasta el 19/10/2026, `SIGNAL_INFO` (y con él el glosario F8) traducía «presión aguas abajo de los depósitos», que sugería otro punto de medida.

  El proyecto usa `UCI-DD`, que es la ficha de este dataset. Las fichas no mezclan las dos.
- Las fuentes de aire comprimido industrial (`DOE-*`, `CAC-*`) describen **instalaciones fijas, no trenes**. Pueden respaldar el mecanismo de una avería, pero no un procedimiento de Metro do Porto.
