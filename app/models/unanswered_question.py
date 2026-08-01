from app import db
from app.models.base import TimestampMixin, gen_uuid


class UnansweredQuestion(db.Model, TimestampMixin):
    __tablename__ = "revived_unanswered_questions"

    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    conversation_id = db.Column(db.String(36), db.ForeignKey("revived_conversations.id"), nullable=True)
    lead_id = db.Column(db.String(36), db.ForeignKey("revived_leads.id"), nullable=True)
    question = db.Column(db.Text, nullable=False)
    service_context = db.Column(db.String(100), nullable=True)
    review_status = db.Column(db.String(30), default="New")
    approved_answer = db.Column(db.Text, nullable=True)
