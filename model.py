from datetime import datetime
from flask_sqlalchemy import SQLAlchemy



db = SQLAlchemy()




class User(db.Model):
    __tablename__ = "users"



    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)



    plots = db.relationship(
        "Plot",
        back_populates="user",
        cascade="all, delete-orphan",
    )




class Plot(db.Model):
    __tablename__ = "plots"



    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )



    name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(255))
    area_acres = db.Column(db.Numeric(8, 2))



    nitrogen = db.Column(db.Numeric(8, 2))
    phosphorus = db.Column(db.Numeric(8, 2))
    potassium = db.Column(db.Numeric(8, 2))
    temperature = db.Column(db.Numeric(6, 2))
    humidity = db.Column(db.Numeric(6, 2))
    soil_ph = db.Column(db.Numeric(4, 2))
    rainfall = db.Column(db.Numeric(8, 2))



    previous_crop = db.Column(db.String(100))
    season = db.Column(db.String(50))
    irrigation_type = db.Column(db.String(100))



    groundwater_depth_m = db.Column(db.Numeric(6, 2))
    monsoon_outlook = db.Column(db.String(50))
    irrigation_reliability = db.Column(db.String(50))



    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)



    user = db.relationship("User", back_populates="plots")
    recommendations = db.relationship(
        "Recommendation",
        back_populates="plot",
        cascade="all, delete-orphan",
    )




class Recommendation(db.Model):
    __tablename__ = "recommendations"



    id = db.Column(db.Integer, primary_key=True)
    plot_id = db.Column(
        db.Integer,
        db.ForeignKey("plots.id", ondelete="CASCADE"),
        nullable=False,
    )



    recommended_crop = db.Column(db.String(100), nullable=False)
    confidence = db.Column(db.Numeric(5, 2), nullable=False)
    explanation = db.Column(db.Text)



    # These columns store Python lists or dictionaries as JSON.
    rotation_plan = db.Column(db.JSON)
    companion_crops = db.Column(db.JSON)
    crops_to_avoid = db.Column(db.JSON)



    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)



    plot = db.relationship("Plot", back_populates="recommendations")




class SoilPhotoAnalysis(db.Model):
    __tablename__ = "soil_photo_analyses"



    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )



    plot_id = db.Column(
        db.Integer,
        db.ForeignKey("plots.id", ondelete="SET NULL"),
        nullable=True,
    )



    image_filename = db.Column(db.String(255), nullable=False)
    predicted_texture = db.Column(db.String(100), nullable=False)
    confidence = db.Column(db.Numeric(5, 2), nullable=False)
    probabilities = db.Column(db.JSON)
    status = db.Column(db.String(50), nullable=False, default="success")



    message_en = db.Column(db.Text)
    message_ta = db.Column(db.Text)



    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)



    user = db.relationship("User", backref="soil_photo_analyses")
    plot = db.relationship("Plot", backref="soil_photo_analyses")

    
class OutcomeFeedback(db.Model):
    __tablename__ = "outcome_feedback"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    plot_id = db.Column(
        db.Integer,
        db.ForeignKey("plots.id", ondelete="CASCADE"),
        nullable=False,
    )

    recommendation_id = db.Column(
        db.Integer,
        db.ForeignKey("recommendations.id", ondelete="SET NULL"),
        nullable=True,
    )

    crop_grown = db.Column(db.String(100), nullable=False)
    season = db.Column(db.String(50), nullable=False)

    outcome_status = db.Column(db.String(50), nullable=False)
    yield_observed = db.Column(db.Numeric(10, 2))
    yield_unit = db.Column(db.String(30))

    pest_or_disease_issue = db.Column(db.String(50))
    water_shortage = db.Column(db.String(50))
    farmer_notes = db.Column(db.Text)

    consent_anonymous_use = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", backref="outcome_feedback")
    plot = db.relationship("Plot", backref="outcome_feedback")
    recommendation = db.relationship("Recommendation", backref="outcome_feedback")