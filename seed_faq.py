"""Seed the approved Revived FAQ catalogue."""
import os

from app import create_app, db
from app.models.faq_item import FaqItem
from app.services.faq_catalog import FAQ_CATALOG

app = create_app(os.environ.get("FLASK_ENV", "development"))


def _keywords(question: str):
    return [word.lower().strip("?.,:;!()") for word in question.split() if len(word.strip("?.,:;!()")) > 4]


def run():
    with app.app_context():
        db.create_all()
        order = 0
        imported = 0
        for category, items in FAQ_CATALOG.items():
            for question, answer in items:
                order += 1
                row = FaqItem.query.filter_by(category=category, question=question).first()
                if not row:
                    row = FaqItem(category=category, question=question, answer=answer)
                    db.session.add(row)
                    imported += 1
                row.answer = answer
                row.service_context = category
                row.display_order = order
                row.is_active = True
                row.keywords = _keywords(question)
        db.session.commit()
        print(f"Seeded {order} approved Revived FAQ answers ({imported} new).")


if __name__ == "__main__":
    run()
