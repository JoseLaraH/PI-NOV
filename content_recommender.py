import ast
import unicodedata
from typing import Iterable

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel


def normalize_text(value: str) -> str:
    normalized_value = unicodedata.normalize("NFKD", value.strip().lower())
    return "".join(char for char in normalized_value if not unicodedata.combining(char))


def parse_literal_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if item is not None]

    if not isinstance(value, str) or not value:
        return []

    try:
        parsed_value = ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return []

    if isinstance(parsed_value, list):
        return [str(item) for item in parsed_value if item is not None]

    return []


def normalize_token_list(values: Iterable[str]) -> str:
    tokens = []
    for value in values:
        normalized_value = normalize_text(str(value))
        if normalized_value:
            tokens.append(normalized_value)
    return " ".join(tokens)


class ContentRecommender:
    def __init__(self, movies_frame: pd.DataFrame, tfidf_matrix, title_to_index: dict[str, int]):
        self.movies_frame = movies_frame.reset_index(drop=True)
        self.tfidf_matrix = tfidf_matrix
        self.title_to_index = title_to_index

    @classmethod
    def from_frames(cls, movies_df: pd.DataFrame, credits_df: pd.DataFrame) -> "ContentRecommender":
        credits_subset = credits_df[["id", "cast_names", "crew_names"]].copy()
        merged_df = movies_df.merge(credits_subset, on="id", how="left")

        merged_df["genres_text"] = merged_df["genres_names"].apply(parse_literal_list).apply(
            normalize_token_list
        )
        merged_df["cast_text"] = merged_df["cast_names"].apply(parse_literal_list).apply(
            normalize_token_list
        )
        merged_df["crew_text"] = merged_df["crew_names"].apply(parse_literal_list).apply(
            normalize_token_list
        )
        merged_df["overview_text"] = merged_df["overview"].fillna("").astype(str)
        merged_df["title_text"] = merged_df["title"].fillna("").astype(str)
        merged_df["title_normalized"] = merged_df["title_text"].apply(normalize_text)
        merged_df["content"] = (
            merged_df["title_text"].astype(str)
            + " "
            + merged_df["genres_text"]
            + " "
            + merged_df["overview_text"]
            + " "
            + merged_df["cast_text"]
            + " "
            + merged_df["crew_text"]
        ).str.replace(r"\s+", " ", regex=True).str.strip().str.lower()

        tfidf_matrix = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            max_features=20000,
        ).fit_transform(merged_df["content"].fillna(""))

        title_to_index: dict[str, int] = {}
        for idx, title in enumerate(merged_df["title_normalized"].tolist()):
            if title and title not in title_to_index:
                title_to_index[title] = idx

        return cls(
            movies_frame=merged_df[["id", "title", "title_normalized"]].copy(),
            tfidf_matrix=tfidf_matrix,
            title_to_index=title_to_index,
        )

    def recommend(self, title: str, limit: int = 5) -> list[str]:
        normalized_title = normalize_text(title)
        if normalized_title not in self.title_to_index:
            raise KeyError(title)

        movie_index = self.title_to_index[normalized_title]
        cosine_scores = linear_kernel(self.tfidf_matrix[movie_index], self.tfidf_matrix).flatten()
        similar_indices = cosine_scores.argsort()[::-1]
        similar_indices = [idx for idx in similar_indices if idx != movie_index][:limit]

        return self.movies_frame.iloc[similar_indices]["title"].tolist()
