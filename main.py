import ast
import os
import unicodedata
from pathlib import Path

import pandas as pd
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, RedirectResponse


BASE_DIR = Path(__file__).resolve().parent
FINAL_DATA_DIR = BASE_DIR / "final_data"
MOVIES_PATH = FINAL_DATA_DIR / "optimized_movies.csv"
CREDITS_PATH = FINAL_DATA_DIR / "optimized_credits.csv"
RECOMMENDATIONS_PATH = FINAL_DATA_DIR / "recommendations.csv"

DEFAULT_PORT = 10000
MIN_VOTES = 2000
GA_MEASUREMENT_ID = os.getenv("GA_MEASUREMENT_ID", "")

MONTHS = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}

WEEKDAYS = {
    "lunes": 0,
    "martes": 1,
    "miercoles": 2,
    "jueves": 3,
    "viernes": 4,
    "sabado": 5,
    "domingo": 6,
}


def normalize_text(value: str) -> str:
    normalized_value = unicodedata.normalize("NFKD", value.strip().lower())
    return "".join(char for char in normalized_value if not unicodedata.combining(char))


def parse_literal_list(value):
    if not isinstance(value, str) or not value:
        return []

    try:
        parsed_value = ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return []

    return parsed_value if isinstance(parsed_value, list) else []


def contains_name(names, target_name: str) -> bool:
    return isinstance(names, list) and any(
        isinstance(name, str) and normalize_text(name) == target_name for name in names
    )


def has_role(jobs, target_role: str) -> bool:
    return isinstance(jobs, list) and target_role in jobs


def load_movies_df() -> pd.DataFrame:
    movies = pd.read_csv(MOVIES_PATH, low_memory=False)
    movies["release_date"] = pd.to_datetime(movies["release_date"], errors="coerce")
    movies["id"] = movies["id"].astype(str)
    movies["title_normalized"] = movies["title"].fillna("").astype(str).str.strip().str.lower()

    for column in ("return", "budget", "revenue"):
        movies[column] = pd.to_numeric(movies[column], errors="coerce").fillna(0)

    return movies


def load_credits_df() -> pd.DataFrame:
    credits = pd.read_csv(CREDITS_PATH)
    credits["id"] = credits["id"].astype(str)

    for column in ("crew_names", "crew_jobs", "cast_names"):
        credits[column] = credits[column].apply(parse_literal_list)

    return credits


def load_recommendations_df() -> pd.DataFrame:
    try:
        recommendations = pd.read_csv(RECOMMENDATIONS_PATH, encoding="utf-8")
    except Exception as exc:
        raise RuntimeError(f"Error al cargar recommendations.csv: {exc}") from exc

    recommendations["title_normalized"] = (
        recommendations["title"].fillna("").astype(str).str.strip().str.lower()
    )
    return recommendations


def find_movie_by_title(title: str) -> pd.DataFrame:
    normalized_title = normalize_text(title)
    return movies_df[movies_df["title_normalized"] == normalized_title]


def find_recommendation_row(title: str) -> pd.DataFrame:
    normalized_title = normalize_text(title)
    return recommendations_df[recommendations_df["title_normalized"] == normalized_title]


def serialize_date(value) -> str | None:
    if pd.isna(value):
        return None
    return pd.Timestamp(value).strftime("%Y-%m-%d")


def build_gtag_snippet() -> str:
    if not GA_MEASUREMENT_ID:
        return ""

    return f"""
    <script async src="https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"></script>
    <script>
      window.dataLayer = window.dataLayer || [];
      function gtag(){{dataLayer.push(arguments);}}
      gtag('js', new Date());
      gtag('config', '{GA_MEASUREMENT_ID}');
    </script>
    """


movies_df = load_movies_df()
credits_df = load_credits_df()
recommendations_df = load_recommendations_df()
recommendation_columns = [
    column
    for column in recommendations_df.columns
    if column not in {"title", "title_normalized"}
]

app = FastAPI(title="API de Peliculas")


@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    html = get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title="Documentacion API",
    ).body.decode()

    gtag_snippet = build_gtag_snippet()
    if gtag_snippet:
        html = html.replace("</head>", gtag_snippet + "</head>")

    return HTMLResponse(html)


@app.get("/cantidad_filmaciones_mes/{mes}")
def cantidad_filmaciones_mes(mes: str):
    normalized_month = normalize_text(mes)
    month_number = MONTHS.get(normalized_month)

    if month_number is None:
        return {"error": "Mes no valido. Asegurate de ingresar el mes en espanol."}

    cantidad = movies_df[movies_df["release_date"].dt.month == month_number].shape[0]
    return {"mensaje": f"{cantidad} peliculas fueron estrenadas en el mes de {mes.capitalize()}"}


@app.get("/cantidad_filmaciones_dia/{dia}")
def cantidad_filmaciones_dia(dia: str):
    normalized_day = normalize_text(dia)
    day_number = WEEKDAYS.get(normalized_day)

    if day_number is None:
        return {"error": "Dia no valido. Asegurate de ingresar el dia en espanol."}

    cantidad = movies_df[movies_df["release_date"].dt.weekday == day_number].shape[0]
    return {"mensaje": f"{cantidad} peliculas fueron estrenadas en los dias {dia.capitalize()}"}


@app.get("/score_titulo/{titulo}")
def score_titulo(titulo: str):
    pelicula = find_movie_by_title(titulo)

    if pelicula.empty:
        return {"error": "Pelicula no encontrada. Verifica el titulo ingresado."}

    movie = pelicula.iloc[0]
    return {
        "mensaje": (
            f"La pelicula '{movie['title']}' fue estrenada en el anio {movie['release_year']} "
            f"con un score/popularidad de {movie['popularity']}."
        )
    }


@app.get("/votos_titulo/{titulo}")
def votos_titulo(titulo: str):
    pelicula = find_movie_by_title(titulo)

    if pelicula.empty:
        return {"error": "Pelicula no encontrada. Verifica el titulo ingresado."}

    movie = pelicula.iloc[0]
    if movie["vote_count"] < MIN_VOTES:
        return {
            "mensaje": (
                f"La pelicula '{movie['title']}' no cumple con la condicion de "
                f"{MIN_VOTES} valoraciones."
            )
        }

    return {
        "mensaje": (
            f"La pelicula '{movie['title']}' cuenta con un total de {movie['vote_count']} "
            f"valoraciones, con un promedio de {movie['vote_average']}."
        )
    }


@app.get("/get_actor/{nombre_actor}")
def get_actor(nombre_actor: str):
    normalized_name = normalize_text(nombre_actor)

    try:
        peliculas_actor = credits_df[
            credits_df["cast_names"].apply(lambda names: contains_name(names, normalized_name))
        ]

        if peliculas_actor.empty:
            raise HTTPException(
                status_code=404,
                detail="Actor no encontrado. Verifica el nombre ingresado.",
            )

        peliculas_con_retorno = peliculas_actor.merge(
            movies_df[["id", "return"]],
            on="id",
            how="inner",
        )

        cantidad_peliculas = peliculas_con_retorno.shape[0]
        retorno_total = peliculas_con_retorno["return"].sum()
        retorno_promedio = retorno_total / cantidad_peliculas if cantidad_peliculas > 0 else 0

        return {
            "mensaje": (
                f"El actor {nombre_actor.title()} ha participado de {cantidad_peliculas} filmaciones, "
                f"con un retorno total de {retorno_total} y un promedio de {retorno_promedio} por filmacion."
            )
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error interno: {exc}") from exc


@app.get("/get_director/{nombre_director}")
def get_director(nombre_director: str):
    normalized_name = normalize_text(nombre_director)

    try:
        peliculas_director = credits_df[
            credits_df["crew_jobs"].apply(lambda jobs: has_role(jobs, "Director"))
            & credits_df["crew_names"].apply(lambda names: contains_name(names, normalized_name))
        ]

        if peliculas_director.empty:
            raise HTTPException(
                status_code=404,
                detail="Director no encontrado. Verifica el nombre ingresado.",
            )

        peliculas_con_retorno = peliculas_director.merge(
            movies_df[["id", "title", "release_date", "return", "budget", "revenue"]],
            on="id",
            how="inner",
        )

        retorno_total = peliculas_con_retorno["return"].sum()
        retorno_promedio = (
            retorno_total / peliculas_con_retorno.shape[0]
            if peliculas_con_retorno.shape[0] > 0
            else 0
        )

        detalles_peliculas = peliculas_con_retorno.apply(
            lambda row: {
                "titulo": row["title"],
                "fecha_lanzamiento": serialize_date(row["release_date"]),
                "retorno": row["return"],
                "presupuesto": row["budget"],
                "ingresos": row["revenue"],
            },
            axis=1,
        ).tolist()

        return {
            "mensaje": (
                f"El director {nombre_director.title()} ha participado en "
                f"{peliculas_con_retorno.shape[0]} filmaciones."
            ),
            "retorno_total": retorno_total,
            "retorno_promedio": retorno_promedio,
            "detalles_peliculas": detalles_peliculas,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error interno: {exc}") from exc


@app.get("/recomendacion/{titulo}")
def recomendacion(titulo: str):
    try:
        fila = find_recommendation_row(titulo)
        if fila.empty:
            raise HTTPException(
                status_code=404,
                detail="Pelicula no encontrada. Verifica el titulo ingresado.",
            )

        recomendaciones = fila.iloc[0][recommendation_columns].dropna().tolist()[:5]
        return {"recomendaciones": recomendaciones}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error interno: {exc}") from exc


@app.get("/", include_in_schema=False)
async def redirect_to_docs():
    return RedirectResponse(url="/docs")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", DEFAULT_PORT)))
