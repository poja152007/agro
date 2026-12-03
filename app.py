import os
from functools import wraps
from pathlib import Path
import joblib
import pandas as pd
from flask import (
    Flask, flash, jsonify, redirect, request,
    send_from_directory, session, url_for
)
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash
import uuid
from werkzeug.utils import secure_filename
from ml.soil_photo_model import predict_soil_texture
from ml.rotation_optimizer import generate_rotation
from ml.companion_engine import get_companions
from ml.carbon_estimator import estimate_rotation_carbon
from ml.water_filter import (
    evaluate_water_availability,
    filter_recommendations_by_water
)
from model import db, Plot, User, Recommendation,  SoilPhotoAnalysis,  OutcomeFeedback

BASE = Path(__file__).resolve().parent
INSTANCE_DIR = BASE / "instance"
INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
app = Flask(__name__)

SOIL_PHOTO_UPLOAD_DIR = BASE / "uploads" / "soil_photos"
SOIL_PHOTO_ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
SOIL_PHOTO_MAX_SIZE_BYTES = 8 * 1024 * 1024


app.config.update(
    SECRET_KEY=os.environ.get(
        "SECRET_KEY",
        "local-development-only-change-before-deployment"
    ),
    SQLALCHEMY_DATABASE_URI=os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{INSTANCE_DIR / 'agrorotate.db'}"
    ),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=SOIL_PHOTO_MAX_SIZE_BYTES
)
db.init_app(app)

crop_model = joblib.load(BASE / "model/crop_model.pkl")
encoder = joblib.load(BASE / "model/label_encoder.pkl")

ADMIN_EMAILS = {
    email.strip().lower()
    for email in os.environ.get(
        "AGrorotate_ADMIN_EMAILS",
        "admin@agrorotate.com"
    ).split(",")
    if email.strip()
}

USE_SCALER = False
scaler = (
    joblib.load(BASE / "model/scaler.pkl")
    if USE_SCALER else None
)


def page(filename):
    return send_from_directory(BASE / "templates", filename)


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify(error="Please log in first."), 401
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper

def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify(error="Please log in first."), 401
            return redirect(url_for("login"))

        user = User.query.get(session["user_id"])

        if not user or user.email.lower() not in ADMIN_EMAILS:
            if request.path.startswith("/api/"):
                return jsonify(error="Admin access required."), 403
            return redirect(url_for("dashboard"))

        return function(*args, **kwargs)

    return wrapper

def owned_plot(plot_id):
    return Plot.query.filter_by(
        id=plot_id, user_id=session["user_id"]
    ).first()


def predictions(plot):
    fields = {
        "N": plot.nitrogen,
        "P": plot.phosphorus,
        "K": plot.potassium,
        "temperature": plot.temperature,
        "humidity": plot.humidity,
        "ph": plot.soil_ph,
        "rainfall": plot.rainfall
    }

    if any(value is None for value in fields.values()):
        raise ValueError("The plot has missing soil or climate values.")

    features = pd.DataFrame([{
        key: float(value) for key, value in fields.items()
    }])

    inputs = scaler.transform(features) if USE_SCALER else features
    probabilities = crop_model.predict_proba(inputs)[0]

    return [
        {
            "crop": str(encoder.inverse_transform(
                [crop_model.classes_[index]]
            )[0]),
            "confidence": round(float(probabilities[index]) * 100, 2)
        }
        for index in probabilities.argsort()[::-1]
    ]


def form_value(*names):
    for name in names:
        value = request.form.get(name)
        if value is not None:
            return value.strip()
    return ""


def form_error(message):
    return message, 400, {"Content-Type": "text/plain; charset=utf-8"}


def allowed_soil_photo(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in SOIL_PHOTO_ALLOWED_EXTENSIONS
    )


def save_soil_photo(file):
    SOIL_PHOTO_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    original_filename = secure_filename(file.filename or "")
    extension = (
        original_filename.rsplit(".", 1)[1].lower()
        if "." in original_filename
        else ""
    )

    if extension not in SOIL_PHOTO_ALLOWED_EXTENSIONS:
        raise ValueError(
            "Upload a JPG, JPEG, or PNG soil photo."
        )

    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)

    if file_size <= 0:
        raise ValueError("The uploaded soil photo is empty.")

    if file_size > SOIL_PHOTO_MAX_SIZE_BYTES:
        raise ValueError(
            "The soil photo must be 8 MB or smaller."
        )

    stored_filename = f"{uuid.uuid4().hex}.{extension}"
    storage_path = SOIL_PHOTO_UPLOAD_DIR / stored_filename

    file.save(storage_path)

    return stored_filename, storage_path

# ---------- Authentication ----------

@app.route("/")
def home():
    return page("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return page("register.html")

    name = form_value("name")
    email = form_value("email").lower()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")

    if not all([name, email, password, confirm]):
        return form_error("Please fill all fields. Go back and try again.")

    if password != confirm or len(password) < 6:
        return form_error(
            "Passwords must match and contain at least 6 characters."
        )

    if User.query.filter_by(email=email).first():
        return form_error("This email is already registered.")

    try:
        db.session.add(User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password)
        ))
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Registration failed")
        return form_error("Unable to register. Please try again.")

    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return page("login.html")

    email = form_value("email").lower()
    password = request.form.get("password", "")
    user = User.query.filter_by(email=email).first()

    if not user or not check_password_hash(user.password_hash, password):
        return form_error("Invalid email or password.")

    session.clear()
    session.update(user_id=user.id, user_name=user.name)
    return redirect(url_for("dashboard"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------- HTML pages ----------

# ---------- Admin portal ----------


@app.route("/admin")
@login_required
@admin_required
def admin_portal():
    return page("admin.html")

    
@app.route("/dashboard")
@login_required
def dashboard():
    return page("dashboard.html")


@app.route("/api/plots/<int:plot_id>", methods=["DELETE"])
@login_required
def delete_plot(plot_id):
    plot = owned_plot(plot_id)

    if not plot:
        return jsonify(error="Plot not found."), 404

    try:
        Recommendation.query.filter_by(plot_id=plot.id).delete(
            synchronize_session=False
        )

        db.session.delete(plot)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Plot deletion failed")

        return jsonify(
            error="Unable to delete the plot. Check the Flask terminal."
        ), 500

    return jsonify(
        message="Plot and its saved recommendations were deleted successfully.",
        plot_id=plot.id
    ), 200

@app.route("/recommendation")
@app.route("/recommendation/<int:plot_id>")
@login_required
def recommendation(plot_id=None):
    if plot_id is not None and not owned_plot(plot_id):
        return "Plot not found.", 404
    return page("recommendation.html")


@app.route("/rotation")
@app.route("/rotation/<int:plot_id>")
@login_required
def rotation_page(plot_id=None):
    if plot_id is not None and not owned_plot(plot_id):
        return "Plot not found.", 404
    return page("rotation.html")


@app.route("/companion")
@app.route("/companion/<int:plot_id>")
@login_required
def companion_page(plot_id=None):
    if plot_id is not None and not owned_plot(plot_id):
        return "Plot not found.", 404
    return page("companion.html")

@app.route("/add-plot", methods=["GET", "POST"])
@app.route("/add_plot", methods=["GET", "POST"])
@login_required
def add_plot():
    if request.method == "GET":
        return page("add_plot.html")


    text = {
        "name": form_value("name", "plot_name"),
        "location": form_value("location"),
        "season": form_value("season"),
        "irrigation_type": form_value("irrigation_type", "irrigation"),
        "previous_crop": form_value("previous_crop").lower(),
        "monsoon_outlook": form_value(
            "monsoon_outlook", "monsoon"
        ).lower(),
        "irrigation_reliability": form_value(
            "irrigation_reliability", "irrigation_reliability"
        ).lower().replace(" ", "_")
    }


    aliases = {
        "area_acres": ("area_acres",),
        "nitrogen": ("nitrogen", "soil_n"),
        "phosphorus": ("phosphorus", "soil_p"),
        "potassium": ("potassium", "soil_k"),
        "soil_ph": ("soil_ph", "ph"),
        "temperature": ("temperature",),
        "humidity": ("humidity",),
        "rainfall": ("rainfall",),
        "groundwater_depth_m": (
            "groundwater_depth_m",
            "groundwater_depth",
            "groundwater"
        )
    }


    try:
        if not all([
            text["name"],
            text["location"],
            text["season"],
            text["irrigation_type"],
            text["previous_crop"]
        ]):
            raise ValueError("Please fill all plot details.")


        if text["monsoon_outlook"] not in {
            "normal",
            "deficit",
            "unknown"
        }:
            raise ValueError(
                "Choose a valid monsoon outlook: normal, deficit, or unknown."
            )


        if text["irrigation_reliability"] not in {
            "reliable",
            "limited",
            "unreliable",
            "unknown"
        }:
            raise ValueError(
                "Choose a valid irrigation reliability: reliable, "
                "limited, unreliable, or unknown."
            )


        numbers = {
            field: float(form_value(*names))
            for field, names in aliases.items()
        }


        if not all(pd.notna(v) and abs(v) != float("inf")
                   for v in numbers.values()):
            raise ValueError("Enter finite numeric values.")


        if numbers["area_acres"] <= 0:
            raise ValueError("Area must be greater than zero.")


        if any(numbers[key] < 0 for key in
               ("nitrogen", "phosphorus", "potassium", "rainfall")):
            raise ValueError("Nutrients and rainfall cannot be negative.")


        if not 0 <= numbers["soil_ph"] <= 14:
            raise ValueError("Soil pH must be between 0 and 14.")


        if not 0 <= numbers["humidity"] <= 100:
            raise ValueError("Humidity must be between 0 and 100.")


        if numbers["groundwater_depth_m"] < 0:
            raise ValueError(
                "Groundwater depth cannot be negative."
            )


    except (ValueError, TypeError) as error:
        return form_error(f"Invalid plot data: {error}")


    try:
        plot = Plot(user_id=session["user_id"], **text, **numbers)
        db.session.add(plot)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Plot saving failed")
        return form_error("Unable to save the plot. Check the Flask terminal.")


    # Open HTML, not the JSON API.
    return redirect(url_for("recommendation", plot_id=plot.id))

@app.route("/outcome-feedback")
@login_required
def outcome_feedback_page():
    return page("outcome_feedback.html")

@app.route("/soil-snap")
@login_required
def soil_snap_page():
    return page("soil_snap.html")


# ---------- JSON APIs ----------

@app.route("/api/recommend/<int:plot_id>")
@login_required
def get_recommendation(plot_id):
    plot = owned_plot(plot_id)
    if not plot:
        return jsonify(error="Plot not found."), 404


    try:
        all_results = predictions(plot)
    except ValueError as error:
        return jsonify(error=str(error)), 422


    water_availability = evaluate_water_availability(
        groundwater_depth_m=plot.groundwater_depth_m,
        monsoon_outlook=plot.monsoon_outlook,
        irrigation_reliability=plot.irrigation_reliability,
        irrigation_type=plot.irrigation_type
    )


    filtered = filter_recommendations_by_water(
        recommendations=all_results,
        water_availability=water_availability
    )


    primary_recommendations = filtered["primary_recommendations"]
    suppressed_recommendations = filtered["suppressed_recommendations"]
    unknown_water_demand = filtered["unknown_water_demand"]


    return jsonify(
        plot_id=plot.id,
        plot_name=plot.name,
        previous_crop=plot.previous_crop,
        recommendations=primary_recommendations[:3],
        suppressed_recommendations=suppressed_recommendations[:3],
        unknown_water_demand=unknown_water_demand[:3],
        water_filter=water_availability,
        filter_applied=filtered["filter_applied"],
        explanation=(
            "Recommendations are ranked by the Random Forest model. "
            "When water availability is limited, high-water-demand crops "
            "are removed from the primary recommendations."
        ),
        warnings=[
            "This is a prototype water filter, not a field-validated "
            "irrigation plan.",
            "Groundwater depth is farmer-entered and may differ from "
            "nearby monitoring-station data.",
            "A crop with unknown water demand is not automatically safe.",
            "Confirm local irrigation availability and expert advice "
            "before planting."
        ]
    )

@app.route("/api/recommend/<int:plot_id>/save", methods=["POST"])
@login_required
def save_recommendation(plot_id):
    plot = owned_plot(plot_id)

    if not plot:
        return jsonify(error="Plot not found."), 404

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify(error="Send a JSON object."), 400

    crop = payload.get("crop")
    confidence = payload.get("confidence")

    if not isinstance(crop, str) or not crop.strip():
        return jsonify(error="A valid recommended crop is required."), 400

    try:
        confidence = float(confidence)
    except (TypeError, ValueError):
        return jsonify(error="A valid confidence percentage is required."), 400

    if not 0 <= confidence <= 100:
        return jsonify(error="Confidence must be between 0 and 100."), 400

    recommendation = Recommendation(
        plot_id=plot.id,
        recommended_crop=crop.strip(),
        confidence=round(confidence, 2),
        explanation=(
            f"Random Forest recommendation generated for plot "
            f"'{plot.name}' based on soil nutrients and climate data."
        )
    )

    try:
        db.session.add(recommendation)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Recommendation saving failed")

        return jsonify(
            error="Unable to save the recommendation. Check the Flask terminal."
        ), 500

    return jsonify(
        message="Recommendation saved successfully.",
        recommendation_id=recommendation.id,
        plot_id=plot.id,
        recommended_crop=recommendation.recommended_crop,
        confidence=float(recommendation.confidence)
    ), 201
@app.route("/api/rotation/<int:plot_id>", methods=["POST"])
@login_required
def rotation_api(plot_id):
    plot = owned_plot(plot_id)

    if not plot:
        return jsonify(error="Plot not found."), 404

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify(error="Send a JSON object."), 400

    seasons = payload.get("seasons", 4)
    start_season = payload.get("start_season")

    if type(seasons) is not int or not 2 <= seasons <= 5:
        return jsonify(error="Choose 2 to 5 seasons."), 400

    season_order = ("kharif", "rabi", "zaid")

    if start_season not in season_order:
        return jsonify(error="Choose kharif, rabi, or zaid."), 400

    warnings = [
        "Season labels assume successive Kharif, Rabi and Zaid periods; "
        "crop-season suitability and crop-duration overlap are not validated.",
        "Future weather and soil nutrient changes are not simulated.",
        "Family restrictions and scoring weights are prototype rules.",
        "This draft is not saved until you click Save Rotation Plan.",
        "Confirm local suitability before planting."
    ]

    try:
        all_results = predictions(plot)

        water_availability = evaluate_water_availability(
            groundwater_depth_m=plot.groundwater_depth_m,
            monsoon_outlook=plot.monsoon_outlook,
            irrigation_reliability=plot.irrigation_reliability,
            irrigation_type=plot.irrigation_type
        )

        filtered = filter_recommendations_by_water(
            recommendations=all_results,
            water_availability=water_availability
        )

        candidates = filtered["primary_recommendations"]

        if not candidates:
            return jsonify(
                error=(
                    "No primary crop candidates remain after water "
                    "screening. Review the plot inputs and data coverage."
                ),
                water_filter=water_availability
            ), 422

        plan = generate_rotation(
            previous_crop=plot.previous_crop,
            recommended_crops=[item["crop"] for item in candidates],
            seasons=seasons
        )

        candidate_details = {
            str(item["crop"]).strip().lower(): (rank, item)
            for rank, item in enumerate(candidates, start=1)
        }

        start_index = season_order.index(start_season)

        for index, item in enumerate(plan):
            season_name = season_order[
                (start_index + index) % len(season_order)
            ]

            rank, details = candidate_details.get(
                str(item["crop"]).strip().lower(),
                (None, {})
            )

            demand = details.get("water_demand") or "unknown"

            item["season_name"] = season_name
            item["season_validated"] = False
            item["candidate_rank"] = rank
            item["model_confidence"] = details.get("confidence")
            item["water_demand"] = demand
            item["water_note"] = details.get("water_note", "")
            item["reason"] = (
                f"{season_name.title()} • "
                f"Water demand: {demand.replace('_', ' ').title()} • "
                "Different family from previous crop. "
                "Season suitability unverified."
            )

        if any(item["water_demand"] == "unknown" for item in plan):
            warnings.append(
                "Some selected crops lack water-demand metadata; "
                "they are not confirmed water-compatible."
            )

        if water_availability.get("information_gaps"):
            warnings.append(
                "Water assessment has missing or invalid inputs: "
                + ", ".join(water_availability["information_gaps"])
                + "."
            )

    except FileNotFoundError:
        app.logger.exception("Rotation data file missing")
        return jsonify(
            error="Required rotation or water CSV is missing. "
                  "Check the Flask terminal."
        ), 503

    except ValueError as error:
        return jsonify(error=str(error)), 422

    except Exception:
        app.logger.exception("Rotation generation failed")
        return jsonify(
            error="Unable to generate rotation. Check the Flask terminal."
        ), 500

    carbon_estimate = None

    try:
        carbon_estimate = estimate_rotation_carbon(
            rotation_plan=plan,
            plot_area_acres=plot.area_acres
        )
    except Exception:
        app.logger.exception("Optional carbon estimate unavailable")
        warnings.append(
            "Carbon estimate is unavailable; the rotation draft "
            "was generated without it."
        )

    if carbon_estimate is not None:
        warnings.append(
            "Carbon values are prototype estimates, not verified "
            "measurements or tradable credits."
        )

    return jsonify(
        plot_id=plot.id,
        plot_name=plot.name,
        previous_crop=plot.previous_crop,
        start_season=start_season,
        rotation_plan=plan,
        carbon_estimate=carbon_estimate,
        water_filter=water_availability,
        filter_applied=filtered["filter_applied"],
        season_validation_applied=False,
        explanation=(
            "Complete no-repeat draft selected using water-screened "
            "model rankings and project CSV family rules. "
            "Season names are planning labels only; regional season "
            "and duration suitability remain unverified."
        ),
        warnings=warnings
    )

@app.route("/api/rotation/<int:plot_id>/save", methods=["POST"])
@login_required
def save_rotation_plan(plot_id):
    plot = owned_plot(plot_id)

    if not plot:
        return jsonify(error="Plot not found."), 404

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify(error="Send a JSON object."), 400

    plan = payload.get("rotation_plan")
    start_season = payload.get("start_season")
    explanation = payload.get("explanation")

    if not isinstance(plan, list) or not plan:
        return jsonify(error="A rotation plan is required before saving."), 400

    if start_season not in {"kharif", "rabi", "zaid"}:
        return jsonify(error="Choose a valid starting season."), 400

    cleaned_plan = []

    for item in plan:
        if not isinstance(item, dict):
            return jsonify(error="The rotation plan contains invalid data."), 400

        crop = item.get("crop")
        season = item.get("season")

        if not isinstance(crop, str) or not crop.strip():
            return jsonify(error="Every rotation entry needs a crop."), 400

        if not isinstance(season, int) or season < 1:
            return jsonify(error="Every rotation entry needs a valid season."), 400

        cleaned_plan.append({
            "season": season,
            "crop": crop.strip(),
            "family": str(item.get("family") or ""),
            "reason": str(item.get("reason") or "")
        })

    if len(cleaned_plan) != len(plan):
        return jsonify(error="The rotation plan contains invalid data."), 400

    saved_explanation = (
        f"Rotation plan for plot '{plot.name}', starting in "
        f"{start_season}. {explanation}".strip()
        if explanation
        else (
            f"Rotation plan for plot '{plot.name}', starting in "
            f"{start_season}."
        )
    )

    recommendation = Recommendation(
        plot_id=plot.id,
        recommended_crop=cleaned_plan[0]["crop"],
        confidence=0.00,
        explanation=saved_explanation,
        rotation_plan=cleaned_plan
    )

    try:
        db.session.add(recommendation)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Rotation plan saving failed")

        return jsonify(
            error="Unable to save the rotation plan. Check the Flask terminal."
        ), 500

    return jsonify(
        message="Rotation plan saved successfully.",
        recommendation_id=recommendation.id,
        plot_id=plot.id,
        start_season=start_season,
        rotation_plan=recommendation.rotation_plan
    ), 201

@app.route("/api/dashboard")
@login_required
def dashboard_api():
    user_id = session["user_id"]

    plots = Plot.query.filter_by(user_id=user_id).order_by(
        Plot.created_at.desc()
    ).all()

    recommendations = Recommendation.query.join(Plot).filter(
        Plot.user_id == user_id
    ).order_by(
        Recommendation.created_at.desc()
    ).all()

    latest_recommendation = recommendations[0] if recommendations else None

    crop_counts = {}

    for recommendation in recommendations:
        crop = str(recommendation.recommended_crop or "").strip().lower()

        if crop:
            crop_counts[crop] = crop_counts.get(crop, 0) + 1

    crop_distribution = [
        {
            "crop": crop,
            "count": count
        }
        for crop, count in sorted(
            crop_counts.items(),
            key=lambda item: (-item[1], item[0])
        )
    ]

    plot_data = []

    for plot in plots:
        plot_recommendations = [
            recommendation
            for recommendation in recommendations
            if recommendation.plot_id == plot.id
        ]

        rotation_plans = [
            recommendation
            for recommendation in plot_recommendations
            if recommendation.rotation_plan
        ]

        plot_data.append({
            "id": plot.id,
            "name": plot.name,
            "location": plot.location,
            "area_acres": float(plot.area_acres) if plot.area_acres is not None else None,
            "season": plot.season,
            "previous_crop": plot.previous_crop,
            "nitrogen": float(plot.nitrogen) if plot.nitrogen is not None else None,
            "phosphorus": float(plot.phosphorus) if plot.phosphorus is not None else None,
            "potassium": float(plot.potassium) if plot.potassium is not None else None,
            "soil_ph": float(plot.soil_ph) if plot.soil_ph is not None else None,
            "temperature": float(plot.temperature) if plot.temperature is not None else None,
            "humidity": float(plot.humidity) if plot.humidity is not None else None,
            "rainfall": float(plot.rainfall) if plot.rainfall is not None else None,
            "recommendation_count": len(plot_recommendations),
            "rotation_plan_count": len(rotation_plans)
        })

    return jsonify(
        summary={
            "total_plots": len(plots),
            "total_recommendations": len(recommendations),
            "total_rotation_plans": sum(
                1 for recommendation in recommendations
                if recommendation.rotation_plan
            ),
            "latest_recommendation": {
                "crop": latest_recommendation.recommended_crop,
                "confidence": float(latest_recommendation.confidence),
                "created_at": latest_recommendation.created_at.isoformat()
            } if latest_recommendation else None
        },
        plots=plot_data,
        recommendations=[
            {
                "id": recommendation.id,
                "plot_id": recommendation.plot_id,
                "recommended_crop": recommendation.recommended_crop,
                "confidence": float(recommendation.confidence),
                "has_rotation_plan": bool(recommendation.rotation_plan),
                "created_at": recommendation.created_at.isoformat()
            }
            for recommendation in recommendations
        ],
        crop_distribution=crop_distribution
    )

@app.route("/api/companions/<int:plot_id>")
@login_required
def companion_api(plot_id):
    plot = owned_plot(plot_id)

    if not plot:
        return jsonify(error="Plot not found."), 404

    try:
        crop = predictions(plot)[0]["crop"]
        companions, avoid, neutral = get_companions(crop)
    except ValueError as error:
        return jsonify(error=str(error)), 422

    return jsonify(
        plot_id=plot.id,
        plot_name=plot.name,
        crop=crop,
        companions=companions,
        avoid=avoid,
        neutral=neutral,
        explanation=(
            f"Companion relationships recorded for '{crop}', including "
            "direct and reverse CSV matches."
        ),
        warnings=[
            "Companion-planting evidence varies by crop, location, pest pressure, and management.",
            "CSV records are manually maintained and should be reviewed before field use.",
            "A missing record does not prove that crops are compatible or incompatible.",
            "Avoid and caution entries are grouped together.",
            "Advice is not saved to the database."
        ]
    )

@app.route("/api/soil-photo/analyze", methods=["POST"])
@login_required
def analyze_soil_photo():
    file = request.files.get("soil_photo")


    if not file or not file.filename:
        return jsonify(
            error="Upload a soil photo to analyze."
        ), 400


    try:
        stored_filename, storage_path = save_soil_photo(file)


        with open(storage_path, "rb") as image_file:
            image_bytes = image_file.read()


        result = predict_soil_texture(image_bytes)


        analysis = SoilPhotoAnalysis(
            user_id=session["user_id"],
            plot_id=None,
            image_filename=stored_filename,
            predicted_texture=str(result["predicted_texture"]),
            confidence=round(float(result["confidence"]), 2),
            probabilities=result["probabilities"],
            status=str(result["status"]),
            message_en=result["message_en"],
            message_ta=result["message_ta"]
        )


        db.session.add(analysis)
        db.session.commit()


        return jsonify(
            analysis_id=analysis.id,
            status=result["status"],
            predicted_texture=result["predicted_texture"],
            confidence=result["confidence"],
            probabilities=result["probabilities"],
            image_filename=stored_filename,
            message_en=result["message_en"],
            message_ta=result["message_ta"],
            warnings=[
                "This is a preliminary visual estimate, not a soil "
                "fertility measurement.",
                "A smartphone photo cannot replace laboratory soil testing "
                "or a Soil Health Card.",
                "Use consistent daylight and a plain background for better "
                "results.",
                "Do not use this result as the only basis for a planting "
                "decision."
            ]
        ), 201


    except ValueError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 400


    except FileNotFoundError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 503


    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Soil-photo analysis could not be saved")
        return jsonify(
            error="The soil photo was analyzed, but its result could not "
            "be saved. Check the Flask terminal."
        ), 500


    except Exception:
        db.session.rollback()
        app.logger.exception("Soil-photo analysis failed")
        return jsonify(
            error="Unable to analyze the soil photo. Check the Flask terminal."
        ), 500


@app.route("/api/soil-photo/history")
@login_required
def soil_photo_history_api():
    analyses = SoilPhotoAnalysis.query.filter_by(
        user_id=session["user_id"]
    ).order_by(
        SoilPhotoAnalysis.created_at.desc()
    ).all()


    return jsonify(
        analyses=[
            {
                "id": analysis.id,
                "plot_id": analysis.plot_id,
                "image_filename": analysis.image_filename,
                "predicted_texture": analysis.predicted_texture,
                "confidence": float(analysis.confidence),
                "probabilities": analysis.probabilities,
                "status": analysis.status,
                "message_en": analysis.message_en,
                "message_ta": analysis.message_ta,
                "created_at": analysis.created_at.isoformat()
            }
            for analysis in analyses
        ],
        total_analyses=len(analyses)
    )


@app.route("/api/outcome-feedback", methods=["POST"])
@login_required
def create_outcome_feedback():
    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify(error="Send a JSON object."), 400

    plot_id = payload.get("plot_id")
    recommendation_id = payload.get("recommendation_id")
    crop_grown = payload.get("crop_grown")
    season = payload.get("season")
    outcome_status = payload.get("outcome_status")
    yield_observed = payload.get("yield_observed")
    yield_unit = payload.get("yield_unit")
    pest_or_disease_issue = payload.get("pest_or_disease_issue")
    water_shortage = payload.get("water_shortage")
    farmer_notes = payload.get("farmer_notes")
    consent = payload.get("consent_anonymous_use")

    plot = owned_plot(plot_id)

    if not plot:
        return jsonify(error="Plot not found."), 404

    if not isinstance(crop_grown, str) or not crop_grown.strip():
        return jsonify(error="Enter the crop actually grown."), 400

    if season not in {"kharif", "rabi", "zaid"}:
        return jsonify(error="Choose kharif, rabi, or zaid."), 400

    if outcome_status not in {
        "good", "moderate", "poor", "crop_failed"
    }:
        return jsonify(
            error="Choose good, moderate, poor, or crop_failed."
        ), 400

    if pest_or_disease_issue not in {"none", "minor", "major", "unknown"}:
        return jsonify(
            error="Choose none, minor, major, or unknown."
        ), 400

    if water_shortage not in {"none", "minor", "major", "unknown"}:
        return jsonify(
            error="Choose none, minor, major, or unknown."
        ), 400

    if not isinstance(consent, bool):
        return jsonify(
            error="Provide consent for anonymous local-evidence use."
        ), 400

    yield_value = None

    if yield_observed is not None:
        try:
            yield_value = float(yield_observed)

            if yield_value < 0:
                return jsonify(
                    error="Yield cannot be negative."
                ), 400
        except (TypeError, ValueError):
            return jsonify(error="Enter a valid yield value."), 400

    if recommendation_id is not None:
        recommendation = Recommendation.query.filter_by(
            id=recommendation_id,
            plot_id=plot.id
        ).first()

        if not recommendation:
            return jsonify(
                error="Recommendation not found for this plot."
            ), 404

    feedback = OutcomeFeedback(
        user_id=session["user_id"],
        plot_id=plot.id,
        recommendation_id=recommendation_id,
        crop_grown=crop_grown.strip(),
        season=season,
        outcome_status=outcome_status,
        yield_observed=yield_value,
        yield_unit=yield_unit,
        pest_or_disease_issue=pest_or_disease_issue,
        water_shortage=water_shortage,
        farmer_notes=farmer_notes,
        consent_anonymous_use=consent
    )

    try:
        db.session.add(feedback)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Outcome feedback saving failed")

        return jsonify(
            error="Unable to save outcome feedback. Check the Flask terminal."
        ), 500

    return jsonify(
        message="Outcome feedback saved successfully.",
        feedback_id=feedback.id,
        plot_id=plot.id
    ), 201


@app.route("/api/outcome-feedback")
@login_required
def outcome_feedback_api():
    feedback_records = OutcomeFeedback.query.join(Plot).filter(
        Plot.user_id == session["user_id"]
    ).order_by(
        OutcomeFeedback.created_at.desc()
    ).all()

    return jsonify(
        feedback=[
            {
                "id": item.id,
                "plot_id": item.plot_id,
                "plot_name": item.plot.name,
                "recommendation_id": item.recommendation_id,
                "crop_grown": item.crop_grown,
                "season": item.season,
                "outcome_status": item.outcome_status,
                "yield_observed": (
                    float(item.yield_observed)
                    if item.yield_observed is not None
                    else None
                ),
                "yield_unit": item.yield_unit,
                "pest_or_disease_issue": item.pest_or_disease_issue,
                "water_shortage": item.water_shortage,
                "farmer_notes": item.farmer_notes,
                "consent_anonymous_use": item.consent_anonymous_use,
                "created_at": item.created_at.isoformat()
            }
            for item in feedback_records
        ],
        total_feedback=len(feedback_records)
    )


@app.route("/api/local-evidence")
@login_required
def local_evidence_api():
    feedback_records = OutcomeFeedback.query.filter(
        OutcomeFeedback.consent_anonymous_use == True
    ).order_by(
        OutcomeFeedback.created_at.desc()
    ).all()

    evidence = {}

    for item in feedback_records:
        crop = item.crop_grown.strip().lower()

        if crop not in evidence:
            evidence[crop] = {
                "crop": item.crop_grown,
                "total_reports": 0,
                "good": 0,
                "moderate": 0,
                "poor": 0,
                "crop_failed": 0,
                "major_water_shortage": 0,
                "major_pest_or_disease": 0
            }

        evidence[crop]["total_reports"] += 1
        evidence[crop][item.outcome_status] += 1

        if item.water_shortage == "major":
            evidence[crop]["major_water_shortage"] += 1

        if item.pest_or_disease_issue == "major":
            evidence[crop]["major_pest_or_disease"] += 1

    return jsonify(
        local_evidence=list(evidence.values()),
        total_anonymous_reports=len(feedback_records),
        warnings=[
            "Local evidence is anonymized and based on farmer-reported outcomes.",
            "It is not a controlled field trial or proof that a crop will succeed.",
            "Reports may reflect weather, pests, irrigation, soil, and management differences.",
            "Use local evidence only as supporting context, not as the sole planting decision."
        ]
    )


@app.route("/api/admin/users")
@login_required
@admin_required
def admin_users_api():
    users = User.query.order_by(User.created_at.desc()).all()

    user_data = []

    for user in users:
        plots = Plot.query.filter_by(user_id=user.id).order_by(
            Plot.created_at.desc()
        ).all()

        user_data.append({
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "created_at": user.created_at.isoformat(),
            "plot_count": len(plots),
            "total_area_acres": round(
                sum(
                    float(plot.area_acres)
                    for plot in plots
                    if plot.area_acres is not None
                ),
                2
            ),
            "plots": [
                {
                    "id": plot.id,
                    "name": plot.name,
                    "location": plot.location,
                    "area_acres": (
                        float(plot.area_acres)
                        if plot.area_acres is not None
                        else None
                    ),
                    "season": plot.season,
                    "previous_crop": plot.previous_crop,
                    "irrigation_type": plot.irrigation_type,
                    "nitrogen": (
                        float(plot.nitrogen)
                        if plot.nitrogen is not None
                        else None
                    ),
                    "phosphorus": (
                        float(plot.phosphorus)
                        if plot.phosphorus is not None
                        else None
                    ),
                    "potassium": (
                        float(plot.potassium)
                        if plot.potassium is not None
                        else None
                    ),
                    "soil_ph": (
                        float(plot.soil_ph)
                        if plot.soil_ph is not None
                        else None
                    ),
                    "temperature": (
                        float(plot.temperature)
                        if plot.temperature is not None
                        else None
                    ),
                    "humidity": (
                        float(plot.humidity)
                        if plot.humidity is not None
                        else None
                    ),
                    "rainfall": (
                        float(plot.rainfall)
                        if plot.rainfall is not None
                        else None
                    ),
                    "created_at": plot.created_at.isoformat()
                }
                for plot in plots
            ]
        })

    return jsonify(
        users=user_data,
        total_users=len(users),
        total_plots=sum(item["plot_count"] for item in user_data),
        total_area_acres=round(
            sum(item["total_area_acres"] for item in user_data),
            2
        )
    )


if __name__ == "__main__":
    with app.app_context():
        db.create_all()

    app.run(debug=True)
