from app import db
from app.models.base import TimestampMixin, gen_uuid


class ServiceArea(db.Model, TimestampMixin):
    __tablename__ = "revived_service_areas"

    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    city = db.Column(db.String(100), nullable=False, index=True)
    state = db.Column(db.String(2), nullable=False, default="GA")
    county = db.Column(db.String(100), nullable=True)
    zip_codes = db.Column(db.JSON, default=list)
    service_tier = db.Column(db.String(30), nullable=False, default="Primary")
    supported_services = db.Column(db.JSON, default=list)
    description = db.Column(db.Text, nullable=True)
    display_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)

    def to_public_dict(self):
        return {
            "id": self.id,
            "city": self.city,
            "state": self.state,
            "county": self.county,
            "service_tier": self.service_tier,
            "description": self.description,
            "supported_services": self.supported_services or [],
        }
