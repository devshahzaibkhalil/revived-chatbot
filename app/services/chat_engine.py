"""Conversation definitions for the Revived Windows and Doors service assistant."""

try:
    from app.services.faq_catalog import SERVICE_FAQ_CATEGORY
except ModuleNotFoundError:  # Dependency-light source validation without Flask installed.
    import importlib.util
    from pathlib import Path

    _faq_path = Path(__file__).with_name("faq_catalog.py")
    _faq_spec = importlib.util.spec_from_file_location("revived_faq_catalog", _faq_path)
    _faq_module = importlib.util.module_from_spec(_faq_spec)
    assert _faq_spec and _faq_spec.loader
    _faq_spec.loader.exec_module(_faq_module)
    SERVICE_FAQ_CATEGORY = _faq_module.SERVICE_FAQ_CATEGORY

WELCOME_BUTTONS = [
    "Request a Free Estimate",
    "Window Services",
    "Door Services",
    "Urgent Repair Help",
    "Recent Projects",
    "Service Areas",
    "Contact Revived",
]

FAQ_MENU_BUTTONS = ['General Business FAQs',
 'Window Repair FAQs',
 'Window Replacement FAQs',
 'Door Repair and Replacement FAQs',
 'Glass Replacement FAQs',
 'Window Screen FAQs',
 'Pricing and Estimate FAQs',
 'Warranty and Workmanship FAQs',
 'Skylight FAQs']


WINDOW_SERVICES = [
    "Window Installation",
    "Window Cleaning Services",
    "General Window Replacement",
    "Casement Window Installation",
    "Casement Window Replacement",
    "Double Pane Window Installation",
    "Double Pane Window Replacement",
    "Vinyl Window Installation",
    "Vinyl Window Replacement",
    "Storm Window Installation",
    "Storm Window Replacement",
    "Window Repair",
    "Window Frame Repair or Replacement",
    "Window Screen Repair",
    "Window Rot Repair",
    "Window Board-Up",
    "Not Sure Which Window Service",
]

DOOR_SERVICES = [
    "General Door Installation",
    "General Door Replacement",
    "General Door Repair",
    "Front Entry Door Installation",
    "Exterior Door Replacement",
    "Sliding Glass Door Installation",
    "Sliding Glass Door Replacement",
    "Sliding Glass Door Repair",
    "Storm Door Installation",
    "Storm Door Replacement",
    "Storm Door Repair",
    "Door Frame or Rot Repair",
    "Not Sure Which Door Service",
]

SPECIALTY_SERVICES = [
    "Glass Installation or Replacement",
    "Skylight Installation",
    "Skylight Repair",
    "Window Screen Repair",
    "Other Home Improvement Enquiry",
]

GENERAL_SERVICES = [
    "Window Installation or Replacement",
    "Window Repair",
    "Door Installation or Replacement",
    "Door Repair",
    "Glass Service",
    "Skylight Service",
    "Screen Repair",
    "Urgent Board-Up or Security Issue",
    "Other Home Improvement Enquiry",
]

CONTACT_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "No Preference"]
CONTACT_TIMES = [
    "7:00 AM to 9:00 AM",
    "9:00 AM to 11:00 AM",
    "11:00 AM to 1:00 PM",
    "1:00 PM to 3:00 PM",
    "3:00 PM to 5:30 PM",
    "No Preference",
]
CONTACT_METHODS = ["Phone Call", "Text Message", "Email", "No Preference"]
TIME_ZONES = ["Eastern Time", "Central Time", "Mountain Time", "Pacific Time", "Alaska Time", "Hawaii Time"]

PROPERTY_TYPES = [
    "Single-Family Home", "Townhouse", "Condominium", "Apartment or Rental Property",
    "Multi-Unit Residential Property", "Commercial Property", "Other",
]

PROJECT_TIMELINES = [
    "As Soon as Possible", "Within One Week", "Within Two to Four Weeks",
    "Within One to Three Months", "More Than Three Months", "Just Researching", "Not Sure",
]

BUDGET_RANGES = [
    "Under $1,000", "$1,000 to $2,500", "$2,500 to $5,000",
    "$5,000 to $10,000", "More than $10,000", "Need an Estimate", "Prefer Not to Say",
]

BOOL_OPTIONS = ["Yes", "No", "Not Sure"]
QUANTITY_OPTIONS = ["1", "2 to 3", "4 to 6", "7 to 10", "More than 10", "Entire Property", "Not Sure"]


def field(name, label, field_type="text", options=None, required=False, placeholder=None, help_text=None):
    item = {"name": name, "label": label, "type": field_type, "required": required}
    if options is not None:
        item["options"] = options
    if placeholder:
        item["placeholder"] = placeholder
    if help_text:
        item["help"] = help_text
    return item


WINDOW_INSTALL_FIELDS = [
    field("project_reason", "What is the main reason for this project?", "select", [
        "Improve Energy Efficiency", "Replace Damaged Windows", "Stop Drafts",
        "Resolve Condensation Between Panes", "Repair Water Leakage", "Improve Curb Appeal",
        "Make Windows Easier to Operate", "Replace Rotted Frames", "Remodel or Renovate", "Other",
    ], True),
    field("quantity", "How many windows are involved?", "select", QUANTITY_OPTIONS, True),
    field("opening_type", "Is this a replacement or a new opening?", "select", ["Replacement", "New Opening", "Both", "Not Sure"], True),
    field("measurements_available", "Are approximate measurements available?", "select", BOOL_OPTIONS),
    field("approximate_dimensions", "Approximate dimensions", "text", placeholder="Example: 36 x 60 inches"),
    field("material_preference", "Preferred frame material", "select", ["Vinyl", "Wood", "Aluminium", "Fibreglass", "No Preference", "Not Sure"]),
    field("style_preference", "Preferred window style", "select", ["Casement", "Double-Hung", "Single-Hung", "Sliding", "Picture Window", "Bay or Bow", "Awning", "Storm Window", "No Preference", "Not Sure"]),
    field("visible_rot", "Is visible frame rot present?", "select", BOOL_OPTIONS),
    field("active_water_entry", "Is water actively entering?", "select", BOOL_OPTIONS),
    field("upper_floor", "Is any window on an upper floor?", "select", BOOL_OPTIONS),
    field("issue_description", "Describe the project or current condition", "textarea", required=True, placeholder="Tell us what you are noticing and what you would like changed."),
]

WINDOW_REPAIR_FIELDS = [
    field("issue_type", "Which window problem best matches?", "select", [
        "Broken or Cracked Glass", "Fog or Condensation Between Panes", "Will Not Open",
        "Will Not Close", "Will Not Lock", "Hardware Problem", "Draft Around Window",
        "Water Leak", "Damaged Frame", "Rotted Frame", "Torn Screen", "Bent Screen Frame",
        "Storm Window Problem", "Board-Up Needed", "Other",
    ], True),
    field("quantity", "How many windows are affected?", "select", QUANTITY_OPTIONS, True),
    field("opening_secure", "Is the opening currently secure?", "select", BOOL_OPTIONS, True),
    field("broken_glass_exposed", "Is broken glass exposed?", "select", BOOL_OPTIONS),
    field("active_water_entry", "Is water actively entering?", "select", BOOL_OPTIONS),
    field("visible_rot", "Is the frame soft, damaged, or visibly rotted?", "select", BOOL_OPTIONS),
    field("operable", "Can the window still open and close?", "select", BOOL_OPTIONS),
    field("lock_working", "Does the lock work?", "select", BOOL_OPTIONS),
    field("upper_floor", "Is the affected window on an upper floor?", "select", BOOL_OPTIONS),
    field("issue_description", "When did the problem start and what are you noticing?", "textarea", required=True),
]

DOOR_INSTALL_FIELDS = [
    field("door_type", "Which door type is involved?", "select", ["Front Entry Door", "Exterior Door", "Storm Door", "Sliding Glass Door", "Patio Door", "Interior or General Door", "Other", "Not Sure"], True),
    field("quantity", "How many doors are involved?", "select", ["1", "2", "3 to 5", "More than 5", "Not Sure"], True),
    field("opening_type", "What work is needed?", "select", ["New Installation", "Replace Existing Door", "Replace Door and Frame", "Replace Damaged Components", "Not Sure"], True),
    field("opening_secure", "Is the current opening secure?", "select", BOOL_OPTIONS),
    field("visible_rot", "Is visible frame or jamb rot present?", "select", BOOL_OPTIONS),
    field("glass_included", "Does the door include glass?", "select", BOOL_OPTIONS),
    field("measurements_available", "Are approximate measurements available?", "select", BOOL_OPTIONS),
    field("approximate_dimensions", "Approximate dimensions", "text", placeholder="Example: 36 x 80 inches"),
    field("material_preference", "Preferred door material", "select", ["Wood", "Fibreglass", "Steel", "Aluminium", "Glass", "No Preference", "Not Sure"]),
    field("style_preference", "Preferred style or appearance", "text", placeholder="Optional style, colour, glass, or security preferences"),
    field("issue_description", "Describe the installation or replacement project", "textarea", required=True),
]

DOOR_REPAIR_FIELDS = [
    field("issue_type", "Which door problem best matches?", "select", [
        "Door Sticks or Drags", "Will Not Open", "Will Not Close", "Will Not Lock",
        "Handle or Lock Problem", "Hinge Problem", "Frame or Jamb Damage", "Door or Frame Rot",
        "Draft or Weatherstripping", "Water Leak", "Broken Door Glass", "Sliding Track Problem",
        "Sliding Roller Problem", "Storm Door Closer Problem", "Screen Damage", "Other",
    ], True),
    field("opening_secure", "Is the property currently secure?", "select", BOOL_OPTIONS, True),
    field("operable", "Can the door still open and close?", "select", BOOL_OPTIONS),
    field("lock_working", "Can the door lock?", "select", BOOL_OPTIONS),
    field("broken_glass_exposed", "Is broken glass exposed?", "select", BOOL_OPTIONS),
    field("visible_rot", "Is visible rot present?", "select", BOOL_OPTIONS),
    field("active_water_entry", "Is water entering around the frame?", "select", BOOL_OPTIONS),
    field("issue_description", "When did the problem begin and what are you noticing?", "textarea", required=True),
]

GLASS_FIELDS = [
    field("issue_type", "What is the glass condition?", "select", ["Cracked", "Shattered", "Fogged", "Condensation Between Panes", "Missing", "Scratched", "New Glass Installation", "Not Sure"], True),
    field("glass_location", "Is the glass part of a window or door?", "select", ["Window", "Door", "Skylight", "Other", "Not Sure"], True),
    field("pane_type", "Do you know the pane type?", "select", ["Single Pane", "Double Pane", "Triple Pane", "Not Sure"]),
    field("quantity", "How many panes or openings are affected?", "select", QUANTITY_OPTIONS, True),
    field("opening_secure", "Is the opening secure?", "select", BOOL_OPTIONS, True),
    field("broken_glass_exposed", "Is broken glass exposed?", "select", BOOL_OPTIONS),
    field("measurements_available", "Are approximate measurements available?", "select", BOOL_OPTIONS),
    field("approximate_dimensions", "Approximate dimensions", "text"),
    field("upper_floor", "Is it on an upper floor?", "select", BOOL_OPTIONS),
    field("issue_description", "Describe the glass service needed", "textarea", required=True),
]

SKYLIGHT_FIELDS = [
    field("issue_type", "Which skylight service is needed?", "select", ["New Installation", "Replacement", "Leak Repair", "Cracked Glass", "Fog or Condensation", "Inspection", "Not Sure"], True),
    field("quantity", "How many skylights are involved?", "select", ["1", "2", "3 or More", "Not Sure"], True),
    field("active_water_entry", "Is the skylight actively leaking?", "select", BOOL_OPTIONS),
    field("broken_glass_exposed", "Is the glass cracked or broken?", "select", BOOL_OPTIONS),
    field("ceiling_damage", "Is interior ceiling damage or staining visible?", "select", BOOL_OPTIONS),
    field("roof_type", "What type of roof is involved?", "select", ["Asphalt Shingle", "Metal", "Tile", "Flat or Low Slope", "Other", "Not Sure"]),
    field("accessible", "Is the skylight safely accessible?", "select", BOOL_OPTIONS),
    field("issue_description", "Describe the skylight project or symptoms", "textarea", required=True),
]

SCREEN_FIELDS = [
    field("issue_type", "Which screen problem best matches?", "select", ["Torn Mesh", "Bent Frame", "Missing Screen", "Loose Screen", "Damaged Corners", "Full Replacement", "Not Sure"], True),
    field("screen_type", "Is it a window or door screen?", "select", ["Window Screen", "Door Screen", "Not Sure"], True),
    field("quantity", "How many screens are affected?", "select", QUANTITY_OPTIONS, True),
    field("frame_reusable", "Does the frame appear reusable?", "select", BOOL_OPTIONS),
    field("measurements_available", "Are approximate measurements available?", "select", BOOL_OPTIONS),
    field("approximate_dimensions", "Approximate dimensions", "text"),
    field("issue_description", "Add any screen details", "textarea", required=True),
]

URGENT_FIELDS = [
    field("issue_type", "Which urgent problem best matches?", "select", ["Window Board-Up", "Unsecured Window", "Unsecured Exterior Door", "Exposed Broken Glass", "Active Water Entry", "Other Safety Concern"], True),
    field("quantity", "How many openings are affected?", "select", ["1", "2", "3 to 5", "More than 5", "Not Sure"], True),
    field("opening_secure", "Is the property currently secure?", "select", BOOL_OPTIONS, True),
    field("broken_glass_exposed", "Is broken glass exposed?", "select", BOOL_OPTIONS),
    field("active_water_entry", "Is water actively entering?", "select", BOOL_OPTIONS),
    field("issue_description", "Briefly describe the urgent condition", "textarea", required=True),
]

GENERAL_FIELDS = [
    field("issue_description", "Tell us what work you need", "textarea", required=True),
    field("quantity", "How many windows, doors, or openings may be involved?", "select", QUANTITY_OPTIONS),
    field("opening_secure", "Is the property currently secure?", "select", BOOL_OPTIONS),
    field("active_water_entry", "Is water actively entering?", "select", BOOL_OPTIONS),
]



def faq_category_for_service(service_label: str):
    """Return the approved FAQ category connected to a selected service."""
    return SERVICE_FAQ_CATEGORY.get(service_label)


def classify_service(service_label: str) -> dict:
    label = (service_label or "").lower()
    if "not sure" in label or "other home improvement" in label:
        category = "Window" if "window" in label else "Door" if "door" in label else "Other"
        return {"category": category, "lead_type": "human_review", "request_type": "Human Review", "fields": GENERAL_FIELDS}
    if "board-up" in label or "boardup" in label or "urgent" in label:
        return {"category": "Urgent Repair", "lead_type": "window_boardup", "request_type": "Repair", "fields": URGENT_FIELDS}
    if "skylight" in label:
        lead_type = "skylight_installation" if "installation" in label else "skylight_repair"
        return {"category": "Skylight", "lead_type": lead_type, "request_type": "Installation" if "installation" in label else "Repair", "fields": SKYLIGHT_FIELDS}
    if "screen" in label:
        return {"category": "Screen", "lead_type": "screen_repair", "request_type": "Repair", "fields": SCREEN_FIELDS}
    if "glass" in label and "sliding" not in label:
        return {"category": "Glass", "lead_type": "glass_service", "request_type": "Installation or Replacement", "fields": GLASS_FIELDS}
    if "window cleaning" in label:
        return {"category": "Window", "lead_type": "window_cleaning", "request_type": "Cleaning", "fields": GENERAL_FIELDS}
    if "window" in label:
        if "repair" in label or "rot" in label or "frame" in label:
            return {"category": "Window", "lead_type": "window_repair", "request_type": "Repair", "fields": WINDOW_REPAIR_FIELDS}
        if "replacement" in label:
            return {"category": "Window", "lead_type": "window_replacement", "request_type": "Replacement", "fields": WINDOW_INSTALL_FIELDS}
        return {"category": "Window", "lead_type": "window_installation", "request_type": "Installation", "fields": WINDOW_INSTALL_FIELDS}
    if "door" in label:
        if "repair" in label or "rot" in label:
            return {"category": "Door", "lead_type": "door_repair", "request_type": "Repair", "fields": DOOR_REPAIR_FIELDS}
        if "replacement" in label:
            return {"category": "Door", "lead_type": "door_replacement", "request_type": "Replacement", "fields": DOOR_INSTALL_FIELDS}
        return {"category": "Door", "lead_type": "door_installation", "request_type": "Installation", "fields": DOOR_INSTALL_FIELDS}
    return {"category": "Other", "lead_type": "human_review", "request_type": "Human Review", "fields": GENERAL_FIELDS}


STEPS = {
    "welcome": {
        "prompt": "Welcome to Revived Windows and Doors. How can I help with your project today?",
        "input_type": "welcome_menu",
        "options": WELCOME_BUTTONS,
    },
    "general_service": {
        "prompt": "Which service best matches your project?",
        "input_type": "service_cards",
        "options": GENERAL_SERVICES,
    },
    "window_service": {
        "prompt": "Choose the window service that best matches your project.",
        "input_type": "service_cards",
        "options": WINDOW_SERVICES,
    },
    "door_service": {
        "prompt": "Choose the door service that best matches your project.",
        "input_type": "service_cards",
        "options": DOOR_SERVICES,
    },
    "specialty_service": {
        "prompt": "Choose a glass, skylight, screen, or related service.",
        "input_type": "service_cards",
        "options": SPECIALTY_SERVICES,
    },
    "faq_menu": {
        "prompt": "Choose a Revived FAQ section.",
        "input_type": "buttons",
        "options": FAQ_MENU_BUTTONS + ["Helpful Articles", "Ask My Own Question", "Return to Main Menu"],
    },
    "faq_own_question": {
        "prompt": "What would you like to ask the Revived team?",
        "input_type": "text",
    },
    "contact_form": {
        "prompt": "Send your contact details and tell the Revived team how they can help.",
        "input_type": "contact_form",
    },
    "collect_name": {"prompt": "What is your full name?", "input_type": "text"},
    "collect_email": {"prompt": "What is your email address?", "input_type": "email"},
    "collect_phone": {"prompt": "What is the best phone number for contacting you?", "input_type": "phone"},
    "verify_contact": {"prompt": "Enter the six-digit verification code sent to your available contact channel.", "input_type": "verification_code"},
    "collect_location": {"prompt": "Which city and state is the project located in?", "input_type": "location"},
    "collect_timeline": {"prompt": "When would you like the project completed?", "input_type": "buttons", "options": PROJECT_TIMELINES},
    "collect_budget": {"prompt": "Do you have an approximate project budget? This is optional.", "input_type": "buttons", "options": BUDGET_RANGES},
    "collect_contact_preference": {
        "prompt": "Choose the best method, day, and time for the Revived team to contact you.",
        "input_type": "contact_preference",
        "methods": CONTACT_METHODS,
        "days": CONTACT_DAYS,
        "times": CONTACT_TIMES,
        "time_zones": TIME_ZONES,
    },
    "ask_question": {"prompt": "Add any final question or note for the Revived team. This is optional.", "input_type": "text_optional"},
    "upload_files": {"prompt": "Upload up to five project photos or documents. This is optional, but photos help the team understand the work.", "input_type": "attachment_optional"},
    "consent": {"prompt": "Please confirm that Revived Windows and Doors may contact you about this service request.", "input_type": "consent"},
    "review": {"prompt": "Review your project information before submitting.", "input_type": "review"},
    "submit": {"prompt": "Your service request has been submitted successfully.", "input_type": "terminal"},
}

FLOW_PROGRESS = {
    "general_service": (1, 7, "Service"), "window_service": (1, 7, "Service"),
    "door_service": (1, 7, "Service"), "specialty_service": (1, 7, "Service"),
    "collect_name": (2, 7, "Contact"), "collect_email": (2, 7, "Contact"),
    "collect_phone": (2, 7, "Contact"), "verify_contact": (2, 7, "Verification"),
    "collect_location": (3, 7, "Location"),
    "collect_timeline": (4, 7, "Timing"), "collect_budget": (4, 7, "Timing"),
    "collect_contact_preference": (5, 7, "Callback"), "ask_question": (5, 7, "Notes"),
    "upload_files": (6, 7, "Photos"), "consent": (7, 7, "Consent"),
    "review": (7, 7, "Review"),
}


def get_step(step_name: str) -> dict:
    return dict(STEPS.get(step_name, STEPS["welcome"]))


def progress_for_step(step_name: str):
    value = FLOW_PROGRESS.get(step_name)
    if not value:
        return None
    current, total, label = value
    return {"current": current, "total": total, "label": label, "percent": round(current / total * 100)}
