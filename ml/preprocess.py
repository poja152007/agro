from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATASET_PATH = DATA_DIR / "crop_recommendation.csv"

FEATURE_COLUMNS = [
    "N",
    "P",
    "K",
    "temperature",
    "humidity",
    "ph",
    "rainfall",
]

TARGET_COLUMN = "crop"
TEST_SIZE = 0.2
RANDOM_STATE = 42


def load_and_clean_dataset(dataset_path=DATASET_PATH):
    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset not found: {dataset_path}")

    data = pd.read_csv(dataset_path)
    data.columns = data.columns.str.strip()

    if data.columns.duplicated().any():
        raise ValueError("The dataset contains duplicate column names.")

    if "crop" in data.columns:
        target_column = "crop"
    elif "label" in data.columns:
        target_column = "label"
    else:
        raise ValueError(
            "Dataset must contain a 'crop' or 'label' target column."
        )

    missing_columns = set(FEATURE_COLUMNS) - set(data.columns)
    if missing_columns:
        raise ValueError(
            "Dataset is missing required feature columns: "
            + ", ".join(sorted(missing_columns))
        )

    data = data[FEATURE_COLUMNS + [target_column]].copy()
    data = data.rename(columns={target_column: TARGET_COLUMN})

    for column in FEATURE_COLUMNS:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    data[TARGET_COLUMN] = (
        data[TARGET_COLUMN]
        .astype(str)
        .str.strip()
        .str.lower()
        .replace({"nan": "", "none": ""})
    )

    data = data.replace([np.inf, -np.inf], np.nan)
    data = data.dropna(subset=FEATURE_COLUMNS + [TARGET_COLUMN])

    invalid_rows = (
        (data["N"] < 0)
        | (data["P"] < 0)
        | (data["K"] < 0)
        | (data["rainfall"] < 0)
        | (data["humidity"] < 0)
        | (data["humidity"] > 100)
        | (data["ph"] < 0)
        | (data["ph"] > 14)
    )
    data = data[~invalid_rows]

    removed_rows = len(pd.read_csv(dataset_path)) - len(data)
    data = data.drop_duplicates().reset_index(drop=True)

    crop_counts = data[TARGET_COLUMN].value_counts()
    if len(crop_counts) < 2:
        raise ValueError("At least two crop classes are required.")

    if (crop_counts < 2).any():
        invalid_crops = crop_counts[crop_counts < 2].index.tolist()
        raise ValueError(
            "Each crop class needs at least two rows. "
            f"Classes with too few rows: {', '.join(invalid_crops)}"
        )

    return data, removed_rows


def prepare_splits(
    dataset_path=DATASET_PATH,
    test_size=TEST_SIZE,
    random_state=RANDOM_STATE,
):
    data, removed_rows = load_and_clean_dataset(dataset_path)

    X = data[FEATURE_COLUMNS]
    y = data[TARGET_COLUMN]

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=y,
    )

    return {
        "X_train": X_train,
        "X_test": X_test,
        "y_train": y_train,
        "y_test": y_test,
        "cleaned_rows": len(data),
        "removed_rows": removed_rows,
        "crop_classes": sorted(y.unique().tolist()),
    }


def save_splits(splits, output_dir=DATA_DIR):
    output_dir.mkdir(parents=True, exist_ok=True)

    splits["X_train"].to_csv(output_dir / "X_train.csv", index=False)
    splits["X_test"].to_csv(output_dir / "X_test.csv", index=False)

    pd.DataFrame(
        {TARGET_COLUMN: splits["y_train"].to_numpy()}
    ).to_csv(output_dir / "y_train.csv", index=False)

    pd.DataFrame(
        {TARGET_COLUMN: splits["y_test"].to_numpy()}
    ).to_csv(output_dir / "y_test.csv", index=False)


def main():
    splits = prepare_splits()
    save_splits(splits)

    print(f"Cleaned rows: {splits['cleaned_rows']}")
    print(f"Rows removed during cleaning: {splits['removed_rows']}")
    print(f"Crop classes: {len(splits['crop_classes'])}")
    print(f"Training rows: {len(splits['X_train'])}")
    print(f"Test rows: {len(splits['X_test'])}")
    print("Saved X_train.csv, X_test.csv, y_train.csv, and y_test.csv.")


if __name__ == "__main__":
    main()