from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "model"

FEATURE_COLUMNS = [
    "N", "P", "K", "temperature", "humidity", "ph", "rainfall"
]


def evaluate_model():
    X_test = pd.read_csv(DATA_DIR / "X_test.csv")
    y_test = pd.read_csv(DATA_DIR / "y_test.csv")["crop"]

    if list(X_test.columns) != FEATURE_COLUMNS:
        raise ValueError("X_test.csv feature columns are incorrect.")

    if len(X_test) != len(y_test):
        raise ValueError("X_test.csv and y_test.csv row counts do not match.")

    model = joblib.load(MODEL_DIR / "crop_model.pkl")
    encoder = joblib.load(MODEL_DIR / "label_encoder.pkl")

    y_test_encoded = encoder.transform(y_test)
    predictions = model.predict(X_test)

    accuracy = accuracy_score(y_test_encoded, predictions)
    report = classification_report(
        y_test_encoded,
        predictions,
        target_names=encoder.classes_,
        zero_division=0,
    )

    return accuracy, report


if __name__ == "__main__":
    accuracy, report = evaluate_model()

    print(f"Accuracy: {accuracy:.4f}")
    print("\nClassification report:")
    print(report)