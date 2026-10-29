# Catálogo de fuentes del asistente RAG

Registro de cada documento de la base de conocimiento: de dónde sale, con qué licencia y para qué se usa. Los ficheros están en `docs/rag/fuentes/`.

**Identificadores.** Las fichas (`docs/rag/fichas/`) citan cada fuente por su identificador entre corchetes.

**Fecha de consulta y descarga:** 24/09/2026; `ICEC08` y `APTA-RP10`, descargadas por el autor el 28/10/2026.

---

## Fuentes descargadas

| ID | Documento | Origen | Licencia | Uso |
|---|---|---|---|---|
| `MPT22` | Veloso, Ribeiro, Gama y Pereira, *The MetroPT dataset for predictive maintenance*, **Scientific Data 9:764** (2022). `s41597-022-01877-3.pdf` | [nature.com](https://www.nature.com/articles/s41597-022-01877-3) · [PMC9747912](https://pmc.ncbi.nlm.nih.gov/articles/PMC9747912/) | **CC BY 4.0**: se puede citar | Averías por componente, consecuencias, requisito de 2 h, descripción de señales. |
| `DOE-SB` | U.S. DOE y Compressed Air Challenge, *Improving Compressed Air System Performance: A Sourcebook for Industry*, 3.ª ed. `Improving_Compressed_Air-Sourcebook.pdf` | [compressedairchallenge.org](https://www.compressedairchallenge.org/data/sites/1/media/library/sourcebook/Improving_Compressed_Air-Sourcebook.pdf) | Publicación del DOE hecha con el CAC. **No se ha encontrado aviso de derechos**: uso interno. | Fugas (149 líneas las mencionan), secadores (122), purgas de condensado, mantenimiento. |
| `DOE-T3` | U.S. DOE, *Minimize Compressed Air Leaks*, Compressed Air Tip Sheet #3 (agosto de 2004). `compressed_air3.pdf` | [energy.gov](https://www.energy.gov/sites/prod/files/2014/05/f16/compressed_air3.pdf) | Publicación del gobierno de EE. UU.; **incluye un elemento de terceros** «used with permission». Uso interno. | Detección y efectos de las fugas. |
| `CAC-F3` | *Compressed Air System Audits*, Fact Sheet #3 del Sourcebook (abril de 1998) `factsheet03.pdf` | [compressedairchallenge.org](https://www.compressedairchallenge.org/data/sites/1/media/library/factsheets/factsheet03.pdf) | Sin aviso localizado. Uso interno. | Auditoría de sistemas: fugas, demanda. |
| `CAC-F5` | *Maintenance of Compressed Air Systems for Peak Performance*, Fact Sheet #5 del Sourcebook (abril de 1998). `factsheet05.pdf` | [compressedairchallenge.org](https://www.compressedairchallenge.org/data/sites/1/media/library/factsheets/factsheet05.pdf) | Sin aviso localizado. Uso interno. | Lista de mantenimiento: filtros de admisión, purgas de condensado; menciona secadores. |
| `CAC-DRY` | R. Marshall para el Compressed Air Challenge, *Desiccant Air Dryer Control: Seeing Isn't Always Believing* (2015). `2015-08-CABP.pdf` | [compressedairchallenge.org](https://www.compressedairchallenge.org/data/sites/1/media/library/articles/2015-08-CABP.pdf) | Artículo de revista; sin licencia abierta. Uso interno. | Controles de reducción del aire de purga en secadores de desecante y los problemas ocultos que causan. |
| `PAT-KB1` | Merkel et al. (Knorr-Bremse), **US 10,493,970 B2** (2019): método y dispositivo de control del secador de aire de un sistema de alimentación de aire, en particular para un vehículo ferroviario. `US10493970.pdf` | [USPTO](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10493970) | Patente de EE. UU. | Secador ferroviario. |
| `PAT-KB2` | Urra et al. (Knorr-Bremse), **US 9,333,459 B2** (2016): dispositivo de secado de aire para un vehículo ferroviario. `US9333459.pdf` | [USPTO](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/9333459) | Patente de EE. UU. | Secador ferroviario. |
| `PAT-GE` | Pervaiz (General Electric), **US 7,509,233 B2** (2009): diagnóstico para identificar el componente averiado en un sistema de compresor de aire a bordo de una locomotora. `US7509233.pdf` | [USPTO](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/7509233) | Patente de EE. UU. | Distingue averías reparables a bordo y en taller. |
| `ICEC08` | S. P. Schumann (Wabtec Passenger Transit), *Air Compressor Systems for Passenger Rail Applications*, International Compressor Engineering Conference at Purdue, paper 1918 (2008). `Air Compressor Systems for Passenger Rail Applications.pdf` | [Purdue e-Pubs](https://docs.lib.purdue.edu/icec/1918) | Sin aviso de licencia localizado. Uso interno. | Compresores de trenes de pasajeros: el ciclo de trabajo. |
| `APTA-RP10` | APTA, *Troubleshooting Transit Bus Air Systems*, recomendación APTA BTS-BC-RP-010-20 (4 de febrero de 2020). `APTA-BTS-BC-RP-010-20.pdf` | [apta.com](https://www.apta.com/wp-content/uploads/APTA-BTS-BC-RP-010-20.pdf) | No se puede reproducir sin permiso escrito. Uso interno, se cita, no se copia. | Diagnóstico del sistema de aire: fugas, secadores y mantenimiento preventivo. |

No se ha tratado como dominio público cuando el documento no lo dice.

## Fuentes del propio proyecto

| ID | Fuente | Qué aporta |
|---|---|---|
| `UCI-DD` | `docs/Data Description_Metro.pdf` (UCI) | Función de cada señal de MetroPT-3 y los 4 partes de avería. |
| `DSAA21` | `docs/papers/davari2021_dsaa.md` | Las 21 ventanas del experto. |
| `NB01` | `notebooks/01_eda.ipynb` | Análisis exploratorio. |
| `NB03` | `notebooks/03_modelo_supervisado.ipynb` | Resultado del modelo supervisado: su única falsa alarma es la avería UCI #3 sin reparar. |
| `NB04` | `notebooks/04_isolation_forest.ipynb` | Falsas alarmas de arranque y la carga en los primeros minutos tras arrancar. |
| `NB05` | `notebooks/05_shap.ipynb` | Motivos de cada alarma por señal física, y por qué el modelo no dispara con el motor parado. |
| `CFG` | `src/config.py` | Zonas grises (`UNLABELED_ANOMALIES`) con su motivo. |

