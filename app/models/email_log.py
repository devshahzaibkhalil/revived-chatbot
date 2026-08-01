from app import db
from app.models.base import TimestampMixin, gen_uuid


class EmailLog(db.Model, TimestampMixin):
    __tablename__ = "revived_email_logs"

    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    lead_id = db.Column(db.String(36), db.ForeignKey("revived_leads.id"), nullable=True, index=True)

    recipient = db.Column(db.String(255), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    notification_type = db.Column(db.String(40), default="general", nullable=False, index=True)
    delivery_status = db.Column(db.String(20), default="pending", index=True)  # pending | sent | failed
    sent_at = db.Column(db.DateTime, nullable=True)
    error_details = db.Column(db.Text, nullable=True)
    retry_count = db.Column(db.Integer, default=0)
