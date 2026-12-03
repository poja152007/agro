from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
CROP_CARBON_PATH = (
    BASE_DIR / "data" / "crop_carbon_factors.csv"
)


CARBON_TO_CO2E_FACTOR = 3.67
MOCK_CREDIT_KG_CO2E = 10.0


LEGUME_CROPS = {
    "chickpea",
    "gram",
    "blackgram",
    "black gram",
    "greengram",
    "green gram",
    "mungbean",
    "mung bean",
    "lentil",
    "peas",
    "kidneybeans",
    "kidney beans",
    "pigeonpeas",
    "pigeon peas",
    "mothbeans",
    "moth beans",
    "soybean",
    "groundnut",
    "ground nut",
    "cowpea",
    "cowpeas",
    "beans",
    "field bean",
    "horse gram"
}


COVER_CROP_CROPS = {
    "green manure",
    "dhaincha",
    "sesbania",
    "sunhemp",
    "crotalaria",
    "gliricidia",
    "cowpea",
    "cowpeas",
    "clusterbean",
    "cluster bean"
}


def normalize_crop_name(crop):
    return str(crop or "").strip().lower().replace("_", " ")


def load_carbon_factors():
    if not CROP_CARBON_PATH.exists():
        raise FileNotFoundError(
            "data/crop_carbon_factors.csv was not found."
        )

    data = pd.read_csv(CROP_CARBON_PATH)

    required_columns = {
        "crop",
        "residue_carbon_input_kg_per_ha",
        "nitrogen_fixing",
        "cover_crop",
        "notes"
    }

    if not required_columns.issubset(data.columns):
        raise ValueError(
            "crop_carbon_factors.csv must contain crop, "
            "residue_carbon_input_kg_per_ha, nitrogen_fixing, "
            "cover_crop, and notes columns."
        )

    data["normalized_crop"] = data["crop"].apply(normalize_crop_name)

    return data


def get_crop_carbon_factor(crop, carbon_data=None):
    if carbon_data is None:
        carbon_data = load_carbon_factors()

    normalized_crop = normalize_crop_name(crop)

    match = carbon_data[
        carbon_data["normalized_crop"] == normalized_crop
    ]

    if match.empty:
        return {
            "crop": str(crop),
            "residue_carbon_input_kg_per_ha": 0.0,
            "nitrogen_fixing": False,
            "cover_crop": False,
            "notes": "No carbon-factor record available for this crop.",
            "status": "information_gap"
        }

    record = match.iloc[0]

    return {
        "crop": str(record["crop"]),
        "residue_carbon_input_kg_per_ha": float(
            record["residue_carbon_input_kg_per_ha"]
        ),
        "nitrogen_fixing": str(
            record["nitrogen_fixing"]
        ).strip().lower() == "true",
        "cover_crop": str(
            record["cover_crop"]
        ).strip().lower() == "true",
        "notes": str(record["notes"]),
        "status": "estimated"
    }


def estimate_rotation_carbon(
    rotation_plan,
    plot_area_acres,
    carbon_data=None,
    residue_retention_fraction=0.50
):
    if carbon_data is None:
        carbon_data = load_carbon_factors()

    if not isinstance(rotation_plan, list) or not rotation_plan:
        raise ValueError("A rotation plan is required.")

    try:
        plot_area_acres = float(plot_area_acres)
    except (TypeError, ValueError):
        raise ValueError("Plot area must be a valid number.")

    if plot_area_acres <= 0:
        raise ValueError("Plot area must be greater than zero.")

    if not 0 <= float(residue_retention_fraction) <= 1:
        raise ValueError(
            "Residue retention fraction must be between 0 and 1."
        )

    plot_area_ha = plot_area_acres * 0.404686

    total_carbon_input_kg_per_ha = 0.0
    legume_count = 0
    cover_crop_count = 0
    crop_details = []
    information_gaps = []

    for index, item in enumerate(rotation_plan, start=1):
        if not isinstance(item, dict):
            raise ValueError(
                "Every rotation entry must be an object containing a crop."
            )

        crop = item.get("crop")

        if not isinstance(crop, str) or not crop.strip():
            raise ValueError(
                "Every rotation entry needs a valid crop name."
            )

        factor = get_crop_carbon_factor(crop, carbon_data)

        carbon_input = factor[
            "residue_carbon_input_kg_per_ha"
        ] * float(residue_retention_fraction)

        if factor["nitrogen_fixing"]:
            carbon_input += 150.0
            legume_count += 1

        if factor["cover_crop"]:
            carbon_input += 250.0
            cover_crop_count += 1

        total_carbon_input_kg_per_ha += carbon_input

        crop_details.append({
            "season": item.get("season", index),
            "crop": factor["crop"],
            "residue_carbon_input_kg_per_ha": round(
                factor["residue_carbon_input_kg_per_ha"],
                2
            ),
            "adjusted_carbon_input_kg_per_ha": round(
                carbon_input,
                2
            ),
            "nitrogen_fixing": factor["nitrogen_fixing"],
            "cover_crop": factor["cover_crop"],
            "status": factor["status"],
            "notes": factor["notes"]
        })

        if factor["status"] == "information_gap":
            information_gaps.append(factor["crop"])

    estimated_soil_carbon_kg_per_ha = round(
        total_carbon_input_kg_per_ha * 0.25,
        2
    )

    estimated_total_soil_carbon_kg = round(
        estimated_soil_carbon_kg_per_ha * plot_area_ha,
        2
    )

    estimated_co2e_kg = round(
        estimated_total_soil_carbon_kg * CARBON_TO_CO2E_FACTOR,
        2
    )

    mock_credit_bonus = int(
        estimated_co2e_kg // MOCK_CREDIT_KG_CO2E
    )

    if legume_count > 0 and cover_crop_count > 0:
        sustainability_status = "strong"
    elif legume_count > 0 or cover_crop_count > 0:
        sustainability_status = "moderate"
    else:
        sustainability_status = "basic"

    return {
        "plot_area_acres": round(plot_area_acres, 2),
        "plot_area_hectares": round(plot_area_ha, 2),
        "rotation_length_seasons": len(rotation_plan),
        "residue_retention_fraction": float(
            residue_retention_fraction
        ),
        "estimated_soil_carbon_kg_per_ha_per_rotation":
            estimated_soil_carbon_kg_per_ha,
        "estimated_total_soil_carbon_kg":
            estimated_total_soil_carbon_kg,
        "estimated_co2e_kg": estimated_co2e_kg,
        "mock_carbon_credit_bonus": mock_credit_bonus,
        "sustainability_status": sustainability_status,
        "legume_count": legume_count,
        "cover_crop_count": cover_crop_count,
        "crop_details": crop_details,
        "information_gaps": information_gaps,
        "assumptions": {
            "residue_retention_fraction":
                float(residue_retention_fraction),
            "legume_bonus_kg_carbon_per_ha": 150.0,
            "cover_crop_bonus_kg_carbon_per_ha": 250.0,
            "carbon_to_co2e_factor": CARBON_TO_CO2E_FACTOR,
            "mock_credit_kg_co2e": MOCK_CREDIT_KG_CO2E
        },
        "message_en": (
            "This is a simplified prototype estimate of potential soil "
            "carbon benefit. It is not a verified soil-carbon measurement "
            "or a tradable carbon credit."
        ),
        "message_ta": (
            "இது சாத்தியமான மண் கார்பன் நன்மைக்கான எளிமைப்படுத்தப்பட்ட "
            "முன்மாதிரி மதிப்பீடு ஆகும். இது சரிபார்க்கப்பட்ட மண் கார்பன் "
            "அளவீடு அல்லது வர்த்தகம் செய்யக்கூடிய கார்பன் கடன் அல்ல."
        ),
        "warnings": [
            "Actual soil-carbon change depends on soil type, climate, "
            "tillage, residue management, irrigation, and local practices.",
            "This estimate does not measure current soil organic carbon.",
            "The mock carbon credit bonus is not a financial reward or "
            "tradable carbon credit.",
            "Crops without a carbon-factor record are information gaps, "
            "not automatically low-carbon crops."
        ]
    }