# Cruce de Efectivo

Automatización de alto rendimiento para búsqueda y lectura de extractos bancarios PDF y cruce con el maestro de cuentas contables.

## Funcionalidades y Optimizaciones (v1.1.0)

- **Soporte Multi-Ruta / Negocios:** Rutas independientes y configurables para `Actual`, `FCP`, `FIC`, `ME` y `Portafolios`.
- **Estructuración Automática de Salida:** Creación automática de carpeta por mes (`<NN>_<NombreMes>`, ej. `09_Septiembre`) y subcarpetas por cada ruta/negocio dentro del directorio de destino (`<salida>/<NN>_<NombreMes>/<negocio>/Cruce_Efectivo_<criterio>_<periodo>.xlsx`).
- **Extracción de Alto Rendimiento (Early Exit):** Detección inmediata de número de cuenta y balance en la Página 1 (y última página para saldos de corte) evitando el análisis innecesario de 30+ páginas por extracto bancario.
- **Procesamiento Concurrente Multihilo:** Ejecución paralela con `ThreadPoolExecutor` para acelerar drásticamente el escaneo en red SMB y la lectura de múltiples archivos PDF.
- **Procesamiento Masivo en Una Sola Pasada:** Escaneo de carpeta único y carga en memoria del maestro de cuentas bancarias una sola vez, eliminando relecturas redundantes y reduciendo la complejidad de $O(C \times N)$ a $O(N)$.
- **Integración con Plataforma de Procesos:** Compatible con ejecución individual o masiva desde la suite central.
