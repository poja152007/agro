from pathlib import Path

import joblib
import numpy as np
import tensorflow as tf
from tensorflow.keras import layers, models
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input



BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "soil_photos"
MODEL_DIR = BASE_DIR / "model"


MODEL_PATH = MODEL_DIR / "soil_texture_cnn.keras"
CLASS_NAMES_PATH = MODEL_DIR / "soil_texture_classes.joblib"


IMAGE_SIZE = (224, 224)
BATCH_SIZE = 16
EPOCHS = 25
VALIDATION_SPLIT = 0.2
RANDOM_SEED = 42


_model_cache = None
_class_names_cache = None



def build_model(class_count):
    base_model = tf.keras.applications.MobileNetV2(
        input_shape=IMAGE_SIZE + (3,),
        include_top=False,
        weights="imagenet",
        pooling="avg"
    )

    base_model.trainable = False

    inputs = layers.Input(shape=IMAGE_SIZE + (3,))

    x = base_model(inputs, training=False)
    x = layers.Dropout(0.30)(x)
    x = layers.Dense(128, activation="relu")(x)
    x = layers.Dropout(0.40)(x)
    outputs = layers.Dense(
        class_count,
        activation="softmax"
    )(x)

    model = models.Model(
        inputs=inputs,
        outputs=outputs
    )

    model.compile(
        optimizer=tf.keras.optimizers.Adam(
            learning_rate=0.0005
        ),
        loss="categorical_crossentropy",
        metrics=["accuracy"]
    )

    return model



def create_data_generators():
    if not DATA_DIR.exists():
        raise FileNotFoundError(
            "data/soil_photos was not found. Create it and add "
            "one subfolder for each soil-texture class."
        )

    train_generator = ImageDataGenerator(
        preprocessing_function=preprocess_input,
        rotation_range=20,
        width_shift_range=0.12,
        height_shift_range=0.12,
        brightness_range=(0.80, 1.20),
        zoom_range=0.15,
        horizontal_flip=True,
        fill_mode="nearest",
        validation_split=VALIDATION_SPLIT
    )

    validation_generator = ImageDataGenerator(
        preprocessing_function=preprocess_input,
        validation_split=VALIDATION_SPLIT
    )

    train_data = train_generator.flow_from_directory(
        DATA_DIR,
        target_size=IMAGE_SIZE,
        batch_size=BATCH_SIZE,
        class_mode="categorical",
        subset="training",
        shuffle=True,
        seed=RANDOM_SEED
    )

    validation_data = validation_generator.flow_from_directory(
        DATA_DIR,
        target_size=IMAGE_SIZE,
        batch_size=BATCH_SIZE,
        class_mode="categorical",
        subset="validation",
        shuffle=False,
        seed=RANDOM_SEED
    )

    return train_data, validation_data



def train_soil_photo_model():
    train_data, validation_data = create_data_generators()

    if train_data.num_classes < 2:
        raise ValueError(
            "Soil-photo training requires at least two texture classes."
        )

    model = build_model(train_data.num_classes)

    early_stopping = tf.keras.callbacks.EarlyStopping(
        monitor="val_accuracy",
        patience=6,
        restore_best_weights=True
    )

    reduce_learning_rate = tf.keras.callbacks.ReduceLROnPlateau(
        monitor="val_loss",
        factor=0.5,
        patience=3,
        min_lr=0.00001
    )

    history = model.fit(
        train_data,
        validation_data=validation_data,
        epochs=EPOCHS,
        callbacks=[
            early_stopping,
            reduce_learning_rate
        ]
    )

    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    model.save(MODEL_PATH)
    joblib.dump(train_data.class_indices, CLASS_NAMES_PATH)

    validation_loss, validation_accuracy = model.evaluate(
        validation_data,
        verbose=0
    )

    predictions = model.predict(validation_data, verbose=0)
    predicted_indices = np.argmax(predictions, axis=1)
    true_indices = validation_data.classes

    confusion_matrix = tf.math.confusion_matrix(
        true_indices,
        predicted_indices,
        num_classes=train_data.num_classes
    ).numpy().tolist()

    per_class_accuracy = {}

    for index, class_name in enumerate(train_data.class_indices):
        total = sum(confusion_matrix[index])
        correct = confusion_matrix[index][index]

        per_class_accuracy[class_name] = (
            round((correct / total) * 100, 2)
            if total else 0.00
        )

    return {
        "model_path": str(MODEL_PATH),
        "class_names_path": str(CLASS_NAMES_PATH),
        "class_indices": train_data.class_indices,
        "training_images": train_data.samples,
        "validation_images": validation_data.samples,
        "validation_accuracy": round(
            float(validation_accuracy) * 100,
            2
        ),
        "validation_loss": round(float(validation_loss), 4),
        "confusion_matrix": confusion_matrix,
        "per_class_accuracy": per_class_accuracy
    }



def load_soil_photo_model():
    global _model_cache, _class_names_cache

    if _model_cache is not None and _class_names_cache is not None:
        return _model_cache, _class_names_cache

    if not MODEL_PATH.exists() or not CLASS_NAMES_PATH.exists():
        raise FileNotFoundError(
            "Soil-photo model artifacts were not found. Run "
            "python ml/soil_photo_model.py first."
        )

    model = tf.keras.models.load_model(MODEL_PATH)
    class_indices = joblib.load(CLASS_NAMES_PATH)

    class_names = [
        class_name
        for class_name, index in sorted(
            class_indices.items(),
            key=lambda item: item[1]
        )
    ]

    _model_cache = model
    _class_names_cache = class_names

    return model, class_names



def predict_soil_texture(image_bytes):
    model, class_names = load_soil_photo_model()

    image = tf.io.decode_image(
        image_bytes,
        channels=3,
        expand_animations=False
    )

    image = tf.image.resize(image, IMAGE_SIZE)
    image = tf.cast(image, tf.float32)
    image = preprocess_input(image)
    image = tf.expand_dims(image, axis=0)

    probabilities = model.predict(image, verbose=0)[0]
    best_index = int(np.argmax(probabilities))

    return {
        "predicted_texture": class_names[best_index],
        "confidence": round(float(probabilities[best_index]) * 100, 2),
        "probabilities": {
            class_names[index]: round(
                float(probabilities[index]) * 100,
                2
            )
            for index in range(len(class_names))
        },
        "status": "preliminary",
        "message_en": (
            "Soil-photo classification is a preliminary visual estimate. "
            "It cannot replace laboratory soil testing or a Soil Health Card."
        ),
        "message_ta": (
            "மண் புகைப்பட வகைப்பாடு ஒரு துவக்க காட்சி மதிப்பீடு ஆகும். "
            "இது ஆய்வக மண் பரிசோதனை அல்லது மண் ஆரோக்கிய அட்டையை "
            "மாற்றாது."
        )
    }



if __name__ == "__main__":
    result = train_soil_photo_model()

    print("Soil-photo model training complete.")
    print(f"Model saved: {result['model_path']}")
    print(f"Classes saved: {result['class_names_path']}")
    print(f"Training images: {result['training_images']}")
    print(f"Validation images: {result['validation_images']}")
    print(f"Validation accuracy: {result['validation_accuracy']}%")
    print("Per-class accuracy:")
    print(result["per_class_accuracy"])
    print("Confusion matrix:")
    print(result["confusion_matrix"])