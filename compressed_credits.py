from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "DATA"
INPUT_PATH = DATA_DIR / "credits.csv"
OUTPUT_PATH = DATA_DIR / "credits_small.csv"
SAMPLE_FRACTION = 0.25
RANDOM_STATE = 42


def build_sample(
    input_path: Path = INPUT_PATH,
    output_path: Path = OUTPUT_PATH,
    sample_fraction: float = SAMPLE_FRACTION,
    random_state: int = RANDOM_STATE,
) -> None:
    credits_df = pd.read_csv(input_path)
    sampled_df = credits_df.sample(frac=sample_fraction, random_state=random_state)
    sampled_df.to_csv(output_path, index=False)


if __name__ == "__main__":
    build_sample()
