from app import db
from app.models.base import TimestampMixin, gen_uuid

FAQ_CATEGORIES = ['General Business FAQs',
 'Window Repair FAQs',
 'Window Replacement FAQs',
 'Window Cleaning FAQs',
 'Door Repair and Replacement FAQs',
 'Glass Replacement FAQs',
 'Window Screen FAQs',
 'Pricing and Estimate FAQs',
 'Warranty and Workmanship FAQs',
 'Skylight FAQs']



class FaqItem(db.Model, TimestampMixin):
    __tablename__ = "revived_faq_items"

    id = db.Column(db.String(36), primary_key=True, default=gen_uuid)
    category = db.Column(db.String(80), nullable=False, index=True)
    question = db.Column(db.String(255), nullable=False)
    answer = db.Column(db.Text, nullable=False)
    service_context = db.Column(db.String(100), nullable=True)
    keywords = db.Column(db.JSON, default=list)
    display_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
