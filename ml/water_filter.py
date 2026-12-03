from pathlib import Path
import math
import re

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
WATER_REQUIREMENTS_PATH = (
    BASE_DIR / "data" / "crop_water_requirements.csv"
)

# Retained for compatibility only. Not used as a scarcity threshold.
GROUNDWATER_CRITICAL_DEPTH_M = 15.0

DEFICIT_MONSOON_OUTLOOKS = {
    "deficit",
    "below_normal",
    "poor",
}

LIMITED_IRRIGATION_VALUES = {
    "limited",
    "unreliable",
    "rain_fed",
    "rainfed",
    "none",
    "no_irrigation",
}

WATER_DEMAND_ORDER = {
    "low": 1,
    "medium": 2,
    "high": 3,
    "very_high": 4,
}

CROP_ALIASES = {
    "paddy": "rice",
    "corn": "maize",
    "ground nut": "groundnut",
    "gram": "chickpea",
    "black gram": "blackgram",
    "greengram": "mungbean",
    "green gram": "mungbean",
    "mung bean": "mungbean",
    "kidney beans": "kidneybeans",
    "pigeon peas": "pigeonpeas",
    "moth beans": "mothbeans",
}

REQUIRED_COLUMNS = {
    "crop",
    "water_demand",
    "relative_water_need",
    "notes",
}


def normalize_crop_name(crop):
    text = str(crop or "").strip().lower()
    text = re.sub(r"[_\s]+", " ", text)
    return CROP_ALIASES.get(text, text)


def normalize_token(value):
    text = str(value or "").strip().lower()
    return re.sub(r"[\s-]+", "_", text)


def normalize_demand(value):
    demand = normalize_token(value)

    if demand in WATER_DEMAND_ORDER:
        return demand

    return "unknown"


def parse_relative_need(value):
    text = str(value).strip()

    if not text:
        return None

    try:
        number = float(text)
    except (TypeError, ValueError) as error:
        raise ValueError(
            f"Invalid relative_water_need value: '{value}'."
        ) from error

    if (
        not math.isfinite(number)
        or number < 0
        or not number.is_integer()
    ):
        raise ValueError(
            "relative_water_need must be a finite, "
            "non-negative whole number."
        )

    return int(number)


def load_water_requirements():
    if not WATER_REQUIREMENTS_PATH.exists():
        raise FileNotFoundError(
            "data/crop_water_requirements.csv was not found."
        )

    data = pd.read_csv(
        WATER_REQUIREMENTS_PATH,
        dtype=str,
        keep_default_na=False,
    )

    data.columns = data.columns.str.strip()

    missing = REQUIRED_COLUMNS - set(data.columns)

    if missing:
        raise ValueError(
            "Water CSV is missing columns: "
            + ", ".join(sorted(missing))
        )

    records = {}
    signatures = {}

    for row_number, (_, row) in enumerate(data.iterrows(), start=2):
        crop = str(row["crop"]).strip()
        key = normalize_crop_name(crop)

        if not key:
            raise ValueError(
                f"Water CSV row {row_number} has no crop name."
            )

        raw_demand = str(row["water_demand"]).strip()
        demand = normalize_demand(raw_demand)

        try:
            relative_need = parse_relative_need(
                row["relative_water_need"]
            )
        except ValueError as error:
            raise ValueError(
                f"Water CSV row {row_number}, crop '{crop}': {error}"
            ) from error

        notes = str(row["notes"]).strip()

        if demand == "unknown":
            notes = (
                f"{notes} Unrecognized or missing water-demand "
                f"category '{raw_demand}'; requires review."
            ).strip()

        # Different invalid categories also count as conflicting data.
        category_signature = (
            demand
            if demand != "unknown"
            else normalize_token(raw_demand)
        )

        signature = (
            category_signature,
            relative_need,
            notes,
        )

        if key in records:
            if signatures[key] != signature:
                raise ValueError(
                    "Conflicting water records after alias matching "
                    f"for '{crop}'. Review the CSV; no file was changed."
                )

            # Identical duplicate/alias rows are collapsed in memory.
            continue

        records[key] = {
            "crop": crop,
            "water_demand": demand,
            "relative_water_need": relative_need,
            "notes": notes,
            "normalized_crop": key,
        }
        signatures[key] = signature

    return pd.DataFrame(
        list(records.values()),
        columns=[
            "crop",
            "water_demand",
            "relative_water_need",
            "notes",
            "normalized_crop",
        ],
    )


def get_water_requirement(crop, water_data=None):
    if water_data is None:
        water_data = load_water_requirements()

    normalized_crop = normalize_crop_name(crop)

    if "normalized_crop" not in water_data.columns:
        water_data = water_data.copy()
        water_data["normalized_crop"] = water_data["crop"].apply(
            normalize_crop_name
        )

    match = water_data[
        water_data["normalized_crop"] == normalized_crop
    ]

    if match.empty:
        return {
            "crop": str(crop or ""),
            "water_demand": "unknown",
            "relative_water_need": None,
            "notes": "No water-demand record available for this crop.",
        }

    record = match.iloc[0]
    relative_need = record["relative_water_need"]

    if pd.isna(relative_need) or str(relative_need).strip() == "":
        relative_need = None
    else:
        relative_need = parse_relative_need(relative_need)

    notes = record["notes"]

    return {
        "crop": str(record["crop"]),
        "water_demand": normalize_demand(record["water_demand"]),
        "relative_water_need": relative_need,
        "notes": "" if pd.isna(notes) else str(notes),
    }


def evaluate_water_availability(
    groundwater_depth_m,
    monsoon_outlook,
    irrigation_reliability,
    irrigation_type=None,
):
    groundwater_depth = None
    information_gaps = []

    if groundwater_depth_m is not None:
        try:
            parsed_depth = float(groundwater_depth_m)

            if math.isfinite(parsed_depth) and parsed_depth >= 0:
                groundwater_depth = parsed_depth
        except (TypeError, ValueError):
            pass

    if groundwater_depth is None:
        information_gaps.append("groundwater_depth_m")

    monsoon = normalize_token(monsoon_outlook) or "unknown"
    reliability = (
        normalize_token(irrigation_reliability) or "unknown"
    )
    irrigation = normalize_token(irrigation_type)

    if (
        reliability == "unknown"
        and irrigation in LIMITED_IRRIGATION_VALUES
    ):
        reliability = irrigation

    known_monsoon = (
        monsoon == "normal"
        or monsoon in DEFICIT_MONSOON_OUTLOOKS
    )

    known_reliability = (
        reliability == "reliable"
        or reliability in LIMITED_IRRIGATION_VALUES
    )

    if not known_monsoon:
        information_gaps.append("monsoon_outlook")

    if not known_reliability:
        information_gaps.append("irrigation_reliability")

    deficit_monsoon = monsoon in DEFICIT_MONSOON_OUTLOOKS
    limited_irrigation = reliability in LIMITED_IRRIGATION_VALUES

    # Project-defined screen, not a validated irrigation assessment.
    rule_triggered = deficit_monsoon and limited_irrigation

    if rule_triggered:
        status = "restricted"
    elif deficit_monsoon or limited_irrigation or information_gaps:
        status = "review_required"
    else:
        status = "no_restriction_triggered"

    if rule_triggered:
        message_en = (
            "The prototype filter excludes high and very-high "
            "water-demand crops from primary candidates because "
            "a deficit monsoon and limited or unreliable irrigation "
            "were reported. Groundwater depth is recorded as context, "
            "not used as a standalone scarcity threshold."
        )
        message_ta = (
            "பருவமழை பற்றாக்குறையும் குறைந்த அல்லது நம்பகமற்ற "
            "பாசன வசதியும் தெரிவிக்கப்பட்டதால், இந்த முன்மாதிரி "
            "வடிகட்டி அதிக நீர் தேவையுள்ள பயிர்களை முதன்மைப் "
            "பட்டியலில் இருந்து விலக்குகிறது. நிலத்தடி நீர்மட்ட "
            "ஆழம் கூடுதல் தகவலாக மட்டுமே பயன்படுத்தப்படுகிறது."
        )
    else:
        message_en = (
            "The prototype suppression rule did not trigger. "
            "This does not confirm adequate irrigation water. "
            "Review incomplete information and crop-demand records."
        )
        message_ta = (
            "முன்மாதிரி நீர் கட்டுப்பாட்டு விதி செயல்படவில்லை. "
            "இதனால் போதுமான பாசன நீர் உள்ளது என்று உறுதியாகக் "
            "கூற முடியாது. முழுமையற்ற தகவல்களையும் பயிர்களின் "
            "நீர் தேவைப் பதிவுகளையும் சரிபார்க்கவும்."
        )

    return {
        "status": status,
        "groundwater_depth_m": groundwater_depth,
        "groundwater_depth_interpretation": (
            "Depth below ground level to the water table."
        ),
        "monsoon_outlook": monsoon,
        "irrigation_reliability": reliability,
        "irrigation_type": irrigation or None,
        "rule_triggered": rule_triggered,
        "critical_depth_m": None,
        "checks": {
            "shallow_groundwater": None,
            "groundwater_depth_used_for_restriction": False,
            "deficit_monsoon": deficit_monsoon,
            "limited_irrigation": limited_irrigation,
        },
        "information_gaps": information_gaps,
        "rule_basis": (
            "Project-defined screening rule: deficit monsoon "
            "AND limited/unreliable irrigation."
        ),
        "message_en": message_en,
        "message_ta": message_ta,
    }


def filter_recommendations_by_water(
    recommendations,
    water_availability,
    water_data=None,
):
    if water_data is None:
        water_data = load_water_requirements()

    filter_applied = bool(
        water_availability.get("rule_triggered")
    )

    primary = []
    suppressed = []
    unknown = []

    for recommendation in recommendations:
        if not isinstance(recommendation, dict):
            raise ValueError(
                "Each recommendation must be a dictionary."
            )

        crop = recommendation.get("crop")

        if not isinstance(crop, str) or not crop.strip():
            raise ValueError(
                "Each recommendation needs a valid crop name."
            )

        requirement = get_water_requirement(crop, water_data)

        enriched = dict(recommendation)
        enriched["water_demand"] = requirement["water_demand"]
        enriched["relative_water_need"] = requirement[
            "relative_water_need"
        ]
        enriched["water_note"] = requirement["notes"]

        demand = requirement["water_demand"]

        if demand == "unknown":
            unknown.append(enriched)

            # Preserve the original unfiltered ranking when inactive.
            # Unknown entries are also listed separately for review.
            if not filter_applied:
                primary.append(enriched)

        elif (
            filter_applied
            and WATER_DEMAND_ORDER[demand] >= WATER_DEMAND_ORDER["high"]
        ):
            suppressed.append(enriched)

        else:
            primary.append(enriched)

    return {
        "primary_recommendations": primary,
        "suppressed_recommendations": suppressed,
        "unknown_water_demand": unknown,
        "filter_applied": filter_applied,
    }