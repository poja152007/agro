from functools import lru_cache
from pathlib import Path
import re

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
ROTATION_PATH = BASE_DIR / "data" / "crop_rotation_rules.csv"

REQUIRED_COLUMNS = {
    "crop",
    "family",
    "avoid_next_family",
    "preferred_next_family",
}

# Project-defined scoring values, not validated agronomic weights.
PREFERRED_FAMILY_BONUS = 0.20
PERIOD_DISCOUNT = 0.90

CROP_ALIASES = {
    "greengram": "mungbean",
    "green gram": "mungbean",
    "green_gram": "mungbean",
    "mung bean": "mungbean",
    "mung_bean": "mungbean",
    "black gram": "blackgram",
    "black_gram": "blackgram",
    "chick pea": "chickpea",
    "chick_pea": "chickpea",
}

# Compatibility mapping for this project's CSV vocabulary.
# This is not a general botanical classification.
FAMILY_ALIASES = {
    "cereal": "grass",
}


def normalize(value):
    if value is None:
        return ""
    return str(value).strip().lower()


def crop_key(value):
    crop = normalize(value)
    return CROP_ALIASES.get(crop, crop)


def family_key(value):
    family = normalize(value)
    return FAMILY_ALIASES.get(family, family)


def family_values(value):
    text = normalize(value)

    if not text:
        return set()

    return {
        family_key(part)
        for part in re.split(r"[;,|]", text)
        if normalize(part)
    }


def load_rotation_rules():
    if not ROTATION_PATH.exists():
        raise FileNotFoundError(
            f"Rotation rules file not found: {ROTATION_PATH}"
        )

    rules = pd.read_csv(
        ROTATION_PATH,
        dtype=str,
        keep_default_na=False,
    )

    rules.columns = rules.columns.str.strip()

    missing_columns = REQUIRED_COLUMNS - set(rules.columns)

    if missing_columns:
        raise ValueError(
            "Rotation CSV is missing columns: "
            + ", ".join(sorted(missing_columns))
        )

    seen = set()

    for row_number, (_, row) in enumerate(rules.iterrows(), start=2):
        key = crop_key(row["crop"])

        if not key:
            raise ValueError(
                f"Rotation CSV row {row_number} has an empty crop."
            )

        if not family_key(row["family"]):
            raise ValueError(
                f"Rotation CSV row {row_number} has no family "
                f"for '{row['crop']}'."
            )

        if key in seen:
            raise ValueError(
                "Rotation CSV contains duplicate crop rules after "
                f"alias matching: '{row['crop']}'."
            )

        seen.add(key)

    return rules


def get_crop_rule(crop, rules=None):
    if rules is None:
        rules = load_rotation_rules()

    target = crop_key(crop)
    matches = rules[rules["crop"].map(crop_key) == target]

    return matches.iloc[0] if not matches.empty else None


def generate_rotation(previous_crop, recommended_crops, seasons=4):
    """
    Return the highest-scoring complete sequence under project rules.

    Input order represents model ranking, not calibrated suitability.
    This function does not predict future soil or weather conditions.
    """
    if type(seasons) is not int or not 2 <= seasons <= 5:
        raise ValueError("Choose between 2 and 5 seasons.")

    if isinstance(recommended_crops, (str, bytes)):
        raise ValueError(
            "Pass an ordered list of crop names, not a single string."
        )

    try:
        raw_candidates = list(recommended_crops)
    except TypeError as error:
        raise ValueError(
            "Pass an ordered list of recommended crop names."
        ) from error

    rules = load_rotation_rules()

    rule_map = {
        crop_key(row["crop"]): row.to_dict()
        for _, row in rules.iterrows()
    }

    previous_key = crop_key(previous_crop)

    if previous_key not in rule_map:
        raise ValueError(
            f"No rotation rule exists for previous crop "
            f"'{previous_crop}'. Review the crop name and rule coverage. "
            "The optimizer has not changed the CSV."
        )

    candidates = []
    seen = set()
    skipped = []

    for crop in raw_candidates:
        if not isinstance(crop, str):
            raise ValueError(
                "Every recommended crop must be a crop-name string."
            )

        supplied_name = normalize(crop)
        key = crop_key(crop)

        if not key or key in seen:
            continue

        seen.add(key)

        if key not in rule_map:
            skipped.append(supplied_name)
            continue

        if key == previous_key:
            continue

        candidates.append({
            "key": key,
            "crop": supplied_name,
        })

    if len(candidates) < seasons:
        excluded_text = (
            " Missing rules for: " + ", ".join(skipped) + "."
            if skipped else ""
        )

        raise ValueError(
            f"A {seasons}-period no-repeat plan needs at least "
            f"{seasons} eligible crops other than the previous crop; "
            f"only {len(candidates)} have matching rules."
            + excluded_text
        )

    count = len(candidates)

    # Preserve ranking order among candidates with matching rules.
    rank_scores = [
        (count - index) / count
        for index in range(count)
    ]

    def transition_allowed(current_key, next_key):
        current_rule = rule_map[current_key]
        next_rule = rule_map[next_key]

        current_family = family_key(current_rule["family"])
        next_family = family_key(next_rule["family"])
        avoided = family_values(current_rule["avoid_next_family"])

        return (
            next_family != current_family
            and next_family not in avoided
        )

    def preferred_transition(current_key, next_key):
        preferred = family_values(
            rule_map[current_key]["preferred_next_family"]
        )

        return family_key(rule_map[next_key]["family"]) in preferred

    @lru_cache(maxsize=None)
    def search(current_key, used_mask, remaining):
        if remaining == 0:
            return 0.0, ()

        best = None

        for index, candidate in enumerate(candidates):
            bit = 1 << index

            if used_mask & bit:
                continue

            next_key = candidate["key"]

            if not transition_allowed(current_key, next_key):
                continue

            tail = search(
                next_key,
                used_mask | bit,
                remaining - 1,
            )

            if tail is None:
                continue

            preference_bonus = (
                PREFERRED_FAMILY_BONUS
                if preferred_transition(current_key, next_key)
                else 0.0
            )

            score = (
                rank_scores[index]
                + preference_bonus
                + PERIOD_DISCOUNT * tail[0]
            )

            sequence = (index,) + tail[1]

            # Candidate iteration order gives deterministic tie-breaking.
            if best is None or score > best[0] + 1e-12:
                best = score, sequence

        return best

    result = search(previous_key, 0, seasons)

    if result is None:
        raise ValueError(
            f"No complete {seasons}-period sequence satisfies the "
            "current CSV restrictions: no crop repetition, no "
            "consecutive same-family crops, and no avoided successor "
            "families. Choose fewer periods or review rule coverage. "
            "No restrictions were silently relaxed."
        )

    plan = []
    current_key = previous_key
    current_name = normalize(previous_crop)

    coverage_note = ""

    if skipped:
        coverage_note = (
            " Candidates excluded because rotation rules were missing: "
            + ", ".join(skipped)
            + "."
        )

    for period, index in enumerate(result[1], start=1):
        candidate = candidates[index]
        next_key = candidate["key"]

        current_rule = rule_map[current_key]
        next_rule = rule_map[next_key]

        preferred = preferred_transition(current_key, next_key)

        reason = (
            f"Selected after {current_name} as part of the "
            f"highest-scoring complete {seasons}-period sequence "
            "under the project's rank-and-preference score. "
            f"Its family ({next_rule['family']}) differs from the "
            f"previous family ({current_rule['family']}) and is not "
            "listed as an avoided successor. "
            f"Candidate rank: {index + 1} of {count} crops with "
            "matching rules."
        )

        if preferred:
            reason += " Matches the CSV's preferred successor family."

        reason += (
            " Project rules only; season windows, crop duration, "
            "future soil changes, and field suitability are not "
            "validated by this optimizer."
        )

        if period == 1:
            reason += coverage_note

        plan.append({
            "season": period,
            "crop": candidate["crop"],
            "family": str(next_rule["family"]).strip(),
            "reason": reason,
        })

        current_key = next_key
        current_name = candidate["crop"]

    return plan