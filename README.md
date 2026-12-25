# Pobreza e Indicadores Socioeconómicos del Perú (ENAHO 2025)

Tablero interactivo hecho en Python (Dash y Plotly) con datos de la Encuesta Nacional de Hogares 2025 del INEI.

## Cómo ejecutarlo

Requiere Python 3.10 o superior.

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python app.py
```

Luego abre http://127.0.0.1:8050. Los datos ya limpios están en `datos/`, así que no hace falta nada más.
El fondo satelital del mapa necesita internet.

## Archivos

| Archivo | Contenido |
|---|---|
| `app.py` | Página, filtros y gráficos |
| `medidas.py` | Relaciones entre tablas e indicadores |
| `limpieza.py` | Limpieza de los CSV originales (solo si quieres regenerar `datos/`; ajusta las rutas del inicio) |
| `datos/` | Tablas limpias en formato Parquet |
| `mapas/` | Límites de departamentos y provincias |
| `assets/` | Estilos y animaciones |

## Notas sobre los indicadores

- La ENAHO está diseñada para dar resultados por departamento; las cifras por provincia son solo referenciales.
- La población total suma todos los registros, también los de personas que no son miembros del hogar.
- Sin filtros, la cobertura de agua incluye en el total viviendas que no fueron encuestadas.
- La tasa de analfabetismo se calcula sobre la población de 3 años a más.

## Fuentes

- Microdatos: INEI, ENAHO 2025.
- Límites geográficos: [juaneladio/peru-geojson](https://github.com/juaneladio/peru-geojson), con la provincia de Putumayo añadida.
- Imágenes satelitales: Esri World Imagery.
