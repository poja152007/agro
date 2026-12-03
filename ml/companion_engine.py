from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
COMPANION_PATH = BASE_DIR / "data" / "companion_relationships.csv"

REQUIRED_COLUMNS = {"crop_a", "crop_b", "relationship"}

BENEFICIAL_LABELS = {"beneficial", "good", "compatible"}
AVOID_LABELS = {"avoid", "caution", "poor", "incompatible"}


def normalize(value):
    return str(value).strip().lower()


def get_companions(crop):
    if not COMPANION_PATH.exists():
        raise FileNotFoundError(
            f"Companion relationships file not found: {COMPANION_PATH}"
        )

    data = pd.read_csv(COMPANION_PATH).fillna("")

    missing_columns = REQUIRED_COLUMNS - set(data.columns)
    if missing_columns:
        raise ValueError(
            "Companion CSV is missing columns: "
            + ", ".join(sorted(missing_columns))
        )

    target = normalize(crop)
    if not target:
        raise ValueError("A crop name is required.")

    beneficial = []
    avoid = []
    neutral = []
    seen = set()

    for _, row in data.iterrows():
        crop_a = normalize(row["crop_a"])
        crop_b = normalize(row["crop_b"])
        relationship = normalize(row["relationship"])

        if crop_a == target:
            other_crop = crop_b
            direction = "direct"
        elif crop_b == target:
            other_crop = crop_a
            direction = "reverse"
        else:
            continue

        if not other_crop or other_crop == target:
            continue

        key = (other_crop, relationship)
        if key in seen:
            continue
        seen.add(key)

        entry = {
            "crop": other_crop,
            "relationship": relationship or "unrecognized",
            "direction": direction,
        }

        if relationship in BENEFICIAL_LABELS:
            beneficial.append(entry)
        elif relationship in AVOID_LABELS:
            avoid.append(entry)
        else:
            neutral.append(entry)

    return beneficial, avoid, neutral