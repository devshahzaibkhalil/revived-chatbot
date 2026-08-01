"""Pure business rules for Revived lead classification and submission checks.

This module intentionally has no Flask or database dependency, so its rules can
be tested in lightweight build environments and reused by background jobs.
"""

PRIMARY_CITIES = {
    "adairsville", "cartersville", "calhoun", "rome", "acworth", "kennesaw", "marietta"
}
EXTENDED_CITIES = {
    "canton", "dallas", "dalton", "jasper", "milton", "smyrna", "cumming", "ellijay",
    "roswell", "ringgold", "alpharetta", "johns creek", "big canoe"
}

REQUIRED_SUBMISSION_FIELDS = (
    "service_type", "full_name", "email", "phone", "city", "state", "timeline",
)


def service_area_status(state: dict) -> str:
    city = (state.get("city") or "").strip().lower()
    state_code = (state.get("state") or "").strip().upper()
    if state_code != "GA":
        return "Outside Current Service Area"
    if city in PRIMARY_CITIES:
        return "Primary Service Area"
    if city in EXTENDED_CITIES:
        return "Extended Service Area"
    return "Service Area Review Required"


def priority_from_state(state: dict) -> str:
    if state.get("lead_type") == "window_boardup":
        return "Urgent"
    details = state.get("service_details") or {}
    issue = (details.get("issue_type") or "").lower()
    if details.get("opening_secure") is False or details.get("broken_glass_exposed") is True:
        return "Urgent"
    if any(token in issue for token in ("unsecured", "board-up", "shattered", "safety concern")):
        return "Urgent"
    if details.get("active_water_entry") is True or details.get("visible_rot") is True:
        return "High"
    if state.get("timeline") in {"As Soon as Possible", "Within One Week"}:
        return "High"
    if state.get("timeline") == "Just Researching":
        return "Low"
    return "Normal"


def client_classification(state: dict) -> str:
    category = state.get("service_category") or "General"
    request_type = state.get("request_type") or "Service"
    return f"{category} {request_type} Lead"


def submission_validation_errors(state: dict) -> list[str]:
    errors = []
    for key in REQUIRED_SUBMISSION_FIELDS:
        if not state.get(key):
            errors.append(f"Missing required information: {key.replace('_', ' ')}")
    if not state.get("consent_service"):
        errors.append("Contact consent is required before submission.")
    return errors
