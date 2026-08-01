from app import db
from app.models.base import TimestampMixin, gen_uuid


class ProjectLocation(db.Model, TimestampMixin):
    __tablename__ = "revived_project_locations"

    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    lead_id = db.Column(db.String(36), db.ForeignKey("revived_leads.id"), nullable=False, unique=True)

    street_address = db.Column(db.String(255), nullable=True)
    unit_number = db.Column(db.String(30), nullable=True)
    city = db.Column(db.String(100), nullable=False)
    state = db.Column(db.String(2), nullable=False)
    zip_code = db.Column(db.String(10), nullable=False)
    county = db.Column(db.String(100), nullable=True)
    property_type = db.Column(db.String(60), nullable=True)
    floor_level = db.Column(db.String(40), nullable=True)
    access_information = db.Column(db.Text, nullable=True)
    occupancy_status = db.Column(db.String(40), nullable=True)
    address_validation_status = db.Column(db.String(40), nullable=True)
    service_area_status = db.Column(db.String(60), nullable=True)
