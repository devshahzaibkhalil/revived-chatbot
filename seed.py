"""Create the Revived development database and starter content."""
import os
from datetime import date

from app import create_app, db
from app.models.project import Project
from app.models.service_area import ServiceArea
from app.models.user import User
from app.services.security import hash_password

app = create_app(os.environ.get("FLASK_ENV", "development"))

ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "revivedwd@gmail.com").strip().lower()
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Revived Project Portal 2026!")

if os.environ.get("FLASK_ENV") == "production" and not os.environ.get("ADMIN_PASSWORD"):
    raise RuntimeError("ADMIN_PASSWORD must be configured before seeding a production database.")

SERVICE_AREAS = [
    ("Adairsville", "Primary", 1), ("Cartersville", "Primary", 2),
    ("Calhoun", "Primary", 3), ("Rome", "Primary", 4),
    ("Acworth", "Primary", 5), ("Kennesaw", "Primary", 6),
    ("Marietta", "Primary", 7), ("Canton", "Extended", 20),
    ("Dallas", "Extended", 21), ("Dalton", "Extended", 22),
    ("Jasper", "Extended", 23), ("Milton", "Extended", 24),
    ("Smyrna", "Extended", 25), ("Cumming", "Extended", 26),
    ("Ellijay", "Extended", 27), ("Roswell", "Extended", 28),
    ("Ringgold", "Extended", 29), ("Alpharetta", "Extended", 30),
    ("Johns Creek", "Extended", 31), ("Big Canoe", "Extended", 32),
]

PROJECTS = [
    {
        "title": "Exterior Door Replacement",
        "slug": "exterior-door-replacement",
        "project_category": "Door Replacement",
        "property_type": "Residential",
        "public_location": "North Georgia",
        "description": "A residential exterior door replacement focused on reliable operation, weather protection, and a clean finished opening.",
        "image_paths": ["/static/img/revived/front-door-project-wide.jpg"],
        "featured": True,
    },
    {
        "title": "Entry Door Upgrade",
        "slug": "entry-door-upgrade",
        "project_category": "Door Installation",
        "property_type": "Residential",
        "public_location": "Adairsville, Georgia",
        "description": "An entry door improvement with careful fitting, frame attention, and a refreshed exterior appearance.",
        "image_paths": ["/static/img/revived/entry-door-project-wide.jpg"],
        "featured": True,
    },
    {
        "title": "Window Frame and Rot Repair",
        "slug": "window-frame-rot-repair",
        "project_category": "Window Repair",
        "property_type": "Residential",
        "public_location": "North Georgia",
        "description": "Window frame repair addressing visible deterioration and helping restore the opening before further damage develops.",
        "image_paths": ["/static/img/revived/window-rot-project-wide.jpg"],
        "featured": True,
    },
    {
        "title": "Residential Window Project",
        "slug": "residential-window-project",
        "project_category": "Window Installation",
        "property_type": "Residential",
        "public_location": "North Georgia",
        "description": "A residential window project planned around fit, operation, appearance, and the condition of the surrounding frame.",
        "image_paths": ["/static/img/revived/window-project-wide.jpg"],
        "featured": True,
    },
    {
        "title": "Door and Frame Replacement",
        "slug": "door-frame-replacement",
        "project_category": "Door Replacement",
        "property_type": "Residential",
        "public_location": "Georgia",
        "description": "A door and frame replacement request prepared for inspection, measurements, material selection, and scheduling.",
        "image_paths": ["/static/img/revived/door-replacement-project-wide.jpg"],
        "featured": False,
    },
]


def run():
    with app.app_context():
        db.create_all()

        admin = User.query.filter_by(email=ADMIN_EMAIL).first()
        if not admin:
            admin = User(
                name="Revived Owner",
                email=ADMIN_EMAIL,
                role="owner",
                password_hash=hash_password(ADMIN_PASSWORD),
                account_status="active",
            )
            db.session.add(admin)
        else:
            admin.name = "Revived Owner"
            admin.role = "owner"
            admin.account_status = "active"
            # Always resync the password hash to whatever ADMIN_PASSWORD is
            # currently set to in the environment. This means changing
            # ADMIN_PASSWORD on Render and redeploying always updates the
            # real login password, even if the account already existed.
            admin.password_hash = hash_password(ADMIN_PASSWORD)

        for city, tier, order in SERVICE_AREAS:
            row = ServiceArea.query.filter_by(city=city, state="GA").first()
            if not row:
                row = ServiceArea(city=city, state="GA")
                db.session.add(row)
            row.service_tier = tier
            row.display_order = order
            row.is_active = True
            row.supported_services = ["Windows", "Doors", "Glass", "Skylights", "Screens"]
            row.description = (
                "Regular Revived service area." if tier == "Primary"
                else "Availability depends on project details, distance, and scheduling."
            )

        for item in PROJECTS:
            project = Project.query.filter_by(slug=item["slug"]).first()
            if not project:
                project = Project(slug=item["slug"], title=item["title"])
                db.session.add(project)
            for key, value in item.items():
                setattr(project, key, value)
            project.status = "Published"
            project.state = "GA"
            project.completion_date = date.today()

        db.session.commit()
        print("Revived chatbot database is ready.")
        print(f"Admin email: {ADMIN_EMAIL}")
        if os.environ.get("FLASK_ENV") != "production":
            print(f"Development admin password: {ADMIN_PASSWORD}")
            print("Change the password immediately after first sign-in.")
        else:
            print("Production admin password is configured through the environment and is not written to logs.")


if __name__ == "__main__":
    run()
