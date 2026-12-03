from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.preprocessing import LabelEncoder


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "model"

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


def load_training_data():
    X_train = pd.read_csv(DATA_DIR / "X_train.csv")
    X_test = pd.read_csv(DATA_DIR / "X_test.csv")
    y_train = pd.read_csv(DATA_DIR / "y_train.csv")[TARGET_COLUMN]
    y_test = pd.read_csv(DATA_DIR / "y_test.csv")[TARGET_COLUMN]

    if list(X_train.columns) != FEATURE_COLUMNS:
        raise ValueError(
            "X_train.csv columns do not match the required feature order."
        )

    if list(X_test.columns) != FEATURE_COLUMNS:
        raise ValueError(
            "X_test.csv columns do not match the required feature order."
        )

    if len(X_train) != len(y_train):
        raise ValueError(
            "X_train.csv and y_train.csv must have the same number of rows."
        )

    if len(X_test) != len(y_test):
        raise ValueError(
            "X_test.csv and y_test.csv must have the same number of rows."
        )

    return X_train, X_test, y_train, y_test


def train_model():
    X_train, X_test, y_train, y_test = load_training_data()

    encoder = LabelEncoder()
    y_train_encoded = encoder.fit_transform(y_train)
    y_test_encoded = encoder.transform(y_test)

    model = RandomForestClassifier(
        n_estimators=200,
        max_depth=15,
        min_samples_split=4,
        random_state=42,
        n_jobs=-1,
    )

    model.fit(X_train, y_train_encoded)

    predictions = model.predict(X_test)

    accuracy = accuracy_score(y_test_encoded, predictions)
 
    report = classification_report(
    y_test_encoded,
    predictions,
    labels=list(range(len(encoder.classes_))),
    target_names=encoder.classes_,
    zero_division=0,
)
    return model, encoder, accuracy, report


def save_artifacts(model, encoder):
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    model_path = MODEL_DIR / "crop_model.pkl"
    encoder_path = MODEL_DIR / "label_encoder.pkl"

    joblib.dump(model, model_path)
    joblib.dump(encoder, encoder_path)

    return model_path, encoder_path


def main():
    model, encoder, accuracy, report = train_model()

    print(f"Test accuracy: {accuracy:.4f}")
    print("\nClassification report:")
    print(report)

    model_path, encoder_path = save_artifacts(model, encoder)

    print(f"Saved model: {model_path}")
    print(f"Saved encoder: {encoder_path}")
    print("Restart Flask before testing the updated model in the app.")


if __name__ == "__main__":
    main()