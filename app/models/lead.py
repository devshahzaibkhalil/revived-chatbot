from app import db
from app.models.base import TimestampMixin, gen_uuid, gen_reference

LEAD_TYPES = [
    "window_installation", "window_replacement", "window_repair", "window_boardup",
    "door_installation", "door_replacement", "door_repair", "glass_service",
    "skylight_installation", "skylight_repair", "screen_repair",
    "general_estimate", "general_enquiry", "human_review",
]

QUALIFICATION_LEVELS = [
    "New", "Contact Information Incomplete", "Contact Verification Pending",
    "Contact Verified", "Project Details Incomplete", "Photos Requested",
    "Photos Received", "Service Area Review", "Human Review Required",
    "Callback Required", "Customer Contacted", "Inspection Requested",
    "Inspection Scheduled", "Estimate Required", "Estimate In Progress",
    "Estimate Sent", "Customer Follow-Up", "Waiting for Customer",
    "Project Approved", "Project Scheduled", "Work in Progress",
    "Project Completed", "Project Lost", "Outside Service Area", "Spam", "Archived",
]

SERVICE_AREA_STATUS = [
    "Primary Service Area", "Extended Service Area", "Service Area Review Required",
    "Outside Current Service Area",
]

DUPLICATE_STATUSES = ["Unique", "Flagged", "Confirmed", "Cleared"]


class Lead(db.Model, TimestampMixin):
    __tablename__ = "revived_leads"

    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    reference_number = db.Column(db.String(20), unique=True, default=gen_reference, index=True)
    session_id = db.Column(db.String(36), db.ForeignKey("revived_conversations.session_id"), nullable=True, unique=True)

    lead_type = db.Column(db.String(40), nullable=False, default="general_estimate")
    client_classification = db.Column(db.String(80), nullable=True)
    qualification_level = db.Column(db.String(60), default="New")
    service_area_status = db.Column(db.String(60), nullable=True)

    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    email_verified = db.Column(db.Boolean, default=False)
    phone = db.Column(db.String(20), nullable=False)
    phone_verified = db.Column(db.Boolean, default=False)

    preferred_contact_method = db.Column(db.String(30), nullable=True)
    preferred_contact_day = db.Column(db.String(20), nullable=True)
    preferred_contact_time = db.Column(db.String(40), nullable=True)
    preferred_time_zone = db.Column(db.String(40), default="Eastern Time")
    consent_service = db.Column(db.Boolean, default=False)
    consent_marketing = db.Column(db.Boolean, default=False)

    user_question = db.Column(db.Text, nullable=True)
    submitted_links = db.Column(db.JSON, default=list)

    status = db.Column(db.String(60), default="New")
    priority = db.Column(db.String(20), default="Normal")
    assigned_user_id = db.Column(db.String(36), db.ForeignKey("revived_users.id"), nullable=True)

    # Duplicate detection never deletes or blocks a submission. It flags likely
    # repeat enquiries for a human review in the admin dashboard.
    duplicate_status = db.Column(db.String(20), default="Unique", nullable=False, index=True)
    duplicate_of_lead_id = db.Column(db.String(36), db.ForeignKey("revived_leads.id"), nullable=True, index=True)
    duplicate_reason = db.Column(db.String(500), nullable=True)
    duplicate_checked_at = db.Column(db.DateTime, nullable=True)
    duplicate_of = db.relationship("Lead", remote_side=[id], foreign_keys=[duplicate_of_lead_id], uselist=False)

    service_request = db.relationship(
        "ServiceRequest", backref="lead", uselist=False, cascade="all, delete-orphan"
    )
    project_location = db.relationship(
        "ProjectLocation", backref="lead", uselist=False, cascade="all, delete-orphan"
    )
    files = db.relationship("UploadedFile", backref="lead", cascade="all, delete-orphan")

    @property
    def is_duplicate(self):
        return self.duplicate_status in {"Flagged", "Confirmed"}

    def __repr__(self):
        return f"<Lead {self.reference_number} {self.lead_type} {self.full_name}>"
