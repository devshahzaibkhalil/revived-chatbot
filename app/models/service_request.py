from app import db
from app.models.base import TimestampMixin, gen_uuid


class ServiceRequest(db.Model, TimestampMixin):
    __tablename__ = "revived_service_requests"

    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    lead_id = db.Column(db.String(36), db.ForeignKey("revived_leads.id"), nullable=False, unique=True)

    service_category = db.Column(db.String(60), nullable=False)
    service_type = db.Column(db.String(100), nullable=False)
    request_type = db.Column(db.String(40), nullable=True)
    issue_type = db.Column(db.String(100), nullable=True)
    issue_description = db.Column(db.Text, nullable=True)
    quantity = db.Column(db.String(40), nullable=True)
    urgency = db.Column(db.String(40), nullable=True)
    project_timeline = db.Column(db.String(50), nullable=True)
    budget_range = db.Column(db.String(50), nullable=True)

    measurements_available = db.Column(db.String(20), nullable=True)
    approximate_dimensions = db.Column(db.String(120), nullable=True)
    material_preference = db.Column(db.String(60), nullable=True)
    style_preference = db.Column(db.String(60), nullable=True)

    opening_secure = db.Column(db.Boolean, nullable=True)
    broken_glass_exposed = db.Column(db.Boolean, nullable=True)
    active_water_entry = db.Column(db.Boolean, nullable=True)
    visible_rot = db.Column(db.Boolean, nullable=True)
    operable = db.Column(db.Boolean, nullable=True)
    lock_working = db.Column(db.Boolean, nullable=True)
    upper_floor = db.Column(db.Boolean, nullable=True)

    access_notes = db.Column(db.Text, nullable=True)
    additional_notes = db.Column(db.Text, nullable=True)
    answers = db.Column(db.JSON, default=dict)
