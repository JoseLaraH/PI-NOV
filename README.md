# API de peliculas y recomendacion

Este proyecto expone una API en FastAPI para consultar informacion de peliculas y devolver recomendaciones generadas por un modelo de contenido. La app carga los CSV optimizados desde `final_data/` al iniciar, y el motor de recomendacion se construye con `TF-IDF` sobre metadatos de peliculas y creditos.

## Stack

- Python 3.10
- FastAPI
- Uvicorn
- pandas
- numpy
- scikit-learn

## Archivos principales

- `main.py`: entrypoint de la API y definicion de endpoints.
- `compressed_credits.py`: script auxiliar para generar una muestra reducida de `DATA/credits.csv`.
- `Transformaciones.ipynb`: limpieza y preparacion de datos.
- `EDA.ipynb`: analisis exploratorio.
- `ML.ipynb`: notebook del sistema de recomendacion.

## Endpoints disponibles

- `GET /cantidad_filmaciones_mes/{mes}`
- `GET /cantidad_filmaciones_dia/{dia}`
- `GET /score_titulo/{titulo}`
- `GET /votos_titulo/{titulo}`
- `GET /get_actor/{nombre_actor}`
- `GET /get_director/{nombre_director}`
- `GET /recomendacion/{titulo}`
- `GET /docs`

La ruta raiz `GET /` redirige a `GET /docs`.

## Como correr la API localmente

```powershell
python -m venv .venv
& ".venv\Scripts\python.exe" -m pip install -r requirements.txt
& ".venv\Scripts\python.exe" -m uvicorn main:app --reload
```

Luego abre `http://127.0.0.1:8000/docs`.

## Configuracion

Puedes definir `GA_MEASUREMENT_ID` como variable de entorno para inyectar Google Analytics en la documentacion Swagger. Si no se define, `/docs` funciona normal pero sin el script de analytics.

## Notas

- `main.py` usa `final_data/optimized_movies.csv` y `final_data/optimized_credits.csv`.
- El sistema de recomendacion ya no depende de un CSV fijo; se arma al iniciar la API con contenido de pelicula y creditos.
- Los endpoints se mantuvieron con los mismos nombres para no romper consumo existente.
