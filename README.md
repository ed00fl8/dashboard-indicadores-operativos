# Proyecto 1. Dashboard de indicadores operativos

## Objetivo

Practicar cómo descargar, organizar y revisar solicitudes de servicios públicos y mostrarlas en Power BI.

## Datos

La información viene de NYC 311, el portal público de la ciudad de Nueva York. Incluye fecha de creación, fecha de cierre, categoría, estado, distrito y agencia.

Fuente: https://data.cityofnewyork.us/311/311-Service-Requests-from-2010-to-Present/erm2-nwe9

## Ejecutar

Desde la carpeta principal del portafolio:

```bash
python 01_dashboard_operativo/src/dashboard.py --days 30
```

Para volver a procesar el último archivo descargado:

```bash
python 01_dashboard_operativo/src/dashboard.py --reprocess-latest
```

## Qué hace el programa

1. Descarga las solicitudes del periodo indicado.
2. Guarda la respuesta original en `data/raw/`.
3. Organiza fechas y columnas con Pandas.
4. Marca fechas faltantes, intervalos negativos y diferencias entre estado y fecha de cierre.
5. Crea archivos CSV para Excel y Power BI.

## Archivos principales

- `data/processed/requests_clean.csv`: solicitudes organizadas.
- `data/processed/daily_kpis.csv`: conteos por día.
- `data/processed/by_borough.csv`: solicitudes por distrito.
- `data/processed/by_complaint_type.csv`: solicitudes por categoría.
- `data/processed/anomalies.csv`: días con un volumen que se aleja del promedio reciente.

## Dashboard en Power BI

Importa `requests_clean.csv` desde **Obtener datos → Texto/CSV**. Se recomienda crear tarjetas para total de solicitudes, solicitudes con estado Closed, solicitudes con fecha de cierre y discrepancias. Añade gráficos por fecha, distrito, categoría y estado.

Las medidas DAX de ejemplo están en `powerbi/Medidas_DAX.dax`.

## Qué puedes explicar

“Descargué solicitudes públicas, las organicé con Python y Pandas y utilicé Power BI para mostrar indicadores y gráficos. También revisé algunos datos faltantes y fechas que no coincidían”.

Este proyecto usa solicitudes municipales de Nueva York; no son registros de una empresa mexicana.
