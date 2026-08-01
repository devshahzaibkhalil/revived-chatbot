from app import db
from app.models.base import TimestampMixin, gen_uuid


class LeadNote(db.Model, TimestampMixin):
    __tablename__ = "revived_lead_notes"

    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    lead_id = db.Column(db.String(36), db.ForeignKey("revived_leads.id"), nullable=False, index=True)
    user_id = db.Column(db.String(36), db.ForeignKey("revived_users.id"), nullable=True)
    author_name = db.Column(db.String(120), nullable=True)
    content = db.Column(db.Text, nullable=False)

    lead = db.relationship("Lead", backref=db.backref("notes", cascade="all, delete-orphan", order_by="LeadNote.created_at.desc()"))
