from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import uuid
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import func, or_

from app import db, limiter
from app.models.conversation import Conversation
from app.models.faq_item import FAQ_CATEGORIES, FaqItem
from app.models.file import UploadedFile
from app.models.lead import Lead
from app.models.message import Message
from app.models.project import Project
from app.models.project_location import ProjectLocation
from app.models.service_area import ServiceArea
from app.models.service_request import ServiceRequest
from app.models.unanswered_question import UnansweredQuestion
from app.services import file_security, validators
from app.services.chat_engine import (
    FAQ_MENU_BUTTONS,
    GENERAL_SERVICES,
    WINDOW_SERVICES,
    DOOR_SERVICES,
    SPECIALTY_SERVICES,
    classify_service,
    faq_category_for_service,
    get_step,
    progress_for_step,
)
from app.services.business_rules import (
    client_classification, priority_from_state, service_area_status, submission_validation_errors,
)
from app.services.notifications import (
    send_contact_verification_code,
    send_owner_notification,
    send_user_confirmation,
    send_unanswered_question_notification,
)

api_bp = Blueprint("api", __name__)

ARTICLES = [
    {
        "title": "Essential Home Maintenance Tips Every Homeowner Should Know",
        "summary": "Practical maintenance guidance that can help homeowners identify wear before small problems grow.",
        "url": "https://revivedwindowsanddoor.com/essential-home-maintenance-tips-every-homeowner-should-know/",
        "related_service": "Request a Free Estimate",
    },
    {
        "title": "Signs It’s Time to Replace Your Exterior Doors",
        "summary": "Learn common warning signs involving security, operation, weather protection, and energy efficiency.",
        "url": "https://revivedwindowsanddoor.com/signs-its-time-to-replace-your-exterior-doors/",
        "related_service": "Door Services",
    },
    {
        "title": "How New Windows Can Improve Energy Efficiency",
        "summary": "See how updated windows may reduce drafts and improve comfort when the existing units are failing.",
        "url": "https://revivedwindowsanddoor.com/how-new-windows-can-improve-energy-efficiency/",
        "related_service": "Window Services",
    },
]


def _step_response(session_id: str, step_name: str, state: dict | None = None, **extra):
    step = get_step(step_name)
    payload = {
        "session_id": session_id,
        "step": step_name,
        "prompt": extra.pop("prompt", step.get("prompt")),
        "input_type": extra.pop("input_type", step.get("input_type")),
        "options": extra.pop("options", step.get("options", [])),
        "progress": progress_for_step(step_name),
    }
    for key in ("methods", "days", "times", "time_zones"):
        if step.get(key) is not None:
            payload[key] = step.get(key)
    if state is not None:
        payload["state_preview"] = _safe_state_preview(state)
    payload.update(extra)
    return payload


def _get_or_create_conversation(session_id: str) -> Conversation:
    convo = Conversation.query.filter_by(session_id=session_id).first()
    if not convo:
        convo = Conversation(session_id=session_id, current_step="welcome", state_data={})
        db.session.add(convo)
        db.session.commit()
    return convo


def _log_message(convo: Conversation, sender: str, content: str, message_type="text", validation_status=None):
    msg = Message(
        conversation_id=convo.id,
        sender=sender,
        content=content or "",
        message_type=message_type,
        validation_status=validation_status,
    )
    db.session.add(msg)
    db.session.commit()
    return msg


def _validation_error(convo, message, suggestion=None):
    _log_message(convo, "bot", message, "system", validation_status="invalid")
    payload = {"error": message, "step": convo.current_step}
    if suggestion:
        payload["suggestion"] = suggestion
    return jsonify(payload), 422


def _public_projects(limit=12):
    projects = (
        Project.query.filter(Project.status.in_(["Published", "Completed"]))
        .order_by(Project.featured.desc(), Project.created_at.desc())
        .limit(limit)
        .all()
    )
    return [project.to_public_dict() for project in projects]


def _public_locations(limit=30):
    rows = (
        ServiceArea.query.filter_by(is_active=True)
        .order_by(ServiceArea.display_order, ServiceArea.city)
        .limit(limit)
        .all()
    )
    return [row.to_public_dict() for row in rows]


@api_bp.route("/public/services", methods=["GET"])
@limiter.limit("60 per minute")
def public_services():
    return jsonify({
        "groups": [
            {"name": "General", "services": GENERAL_SERVICES},
            {"name": "Windows", "services": WINDOW_SERVICES},
            {"name": "Doors", "services": DOOR_SERVICES},
            {"name": "Glass, Skylights and Screens", "services": SPECIALTY_SERVICES},
        ]
    })


@api_bp.route("/public/overview", methods=["GET"])
@limiter.limit("60 per minute")
def public_overview():
    return jsonify({
        "business": {
            "name": current_app.config["BUSINESS_NAME"],
            "phone": current_app.config["BUSINESS_PHONE"],
            "email": current_app.config["BUSINESS_EMAIL"],
            "location": current_app.config["BUSINESS_LOCATION"],
            "hours": current_app.config["BUSINESS_HOURS"],
        },
        "locations": _public_locations(8),
        "projects": _public_projects(5),
        "articles": ARTICLES,
    })


@api_bp.route("/public/projects", methods=["GET"])
@limiter.limit("60 per minute")
def public_projects():
    return jsonify({"projects": _public_projects(24)})


@api_bp.route("/public/locations", methods=["GET"])
@limiter.limit("60 per minute")
def public_locations():
    return jsonify({"locations": _public_locations(40)})


@api_bp.route("/public/articles", methods=["GET"])
@limiter.limit("60 per minute")
def public_articles():
    return jsonify({"articles": ARTICLES})


@api_bp.route("/location/zip/<zip_code>", methods=["GET"])
@limiter.limit("30 per minute")
def lookup_zip_location(zip_code):
    result = validators.lookup_us_zip(zip_code)
    if not result.valid:
        return jsonify({"error": result.message}), 422
    return jsonify({
        "zip": result.value.get("zip"),
        "state": result.value.get("state"),
        "state_name": result.value.get("state_name"),
        "places": result.value.get("places", []),
        "validation_status": result.value.get("validation_status"),
        "message": result.message,
    })


def _faq_question_batch(category: str, viewed_ids: list, batch_size=7):
    query = FaqItem.query.filter_by(category=category, is_active=True).order_by(FaqItem.display_order)
    if viewed_ids:
        query = query.filter(~FaqItem.id.in_(viewed_ids))
    return query.limit(batch_size).all()


def _service_menu_step(state: dict) -> str:
    step = state.get("service_menu_step")
    return step if step in {"general_service", "window_service", "door_service", "specialty_service"} else "general_service"


def _start_request_step(state: dict) -> str:
    return "collect_name" if state.get("service_type") else "general_service"


def _faq_batch_response(session_id, state):
    category = state.get("faq_category")
    viewed = state.get("faq_viewed", [])
    batch = _faq_question_batch(category, viewed)
    questions = [{"id": item.id, "question": item.question} for item in batch]
    options = [item["question"] for item in questions]
    is_window_cleaning_flow = state.get("faq_flow") == "window_cleaning"

    if is_window_cleaning_flow:
        if batch:
            options.append("Back to Services")
            prompt = "Choose a window cleaning question."
        else:
            options = ["Send My Details", "Back to Services"]
            prompt = "You have viewed all available window cleaning questions. You can now send your contact details to the Revived team."
    else:
        if category != "Pricing and Estimate FAQs":
            options.append("Pricing and Estimate Questions")
        if category != "Warranty and Workmanship FAQs":
            options.append("Warranty and Workmanship Questions")
        options.extend(["Ask My Own Question", "Start My Service Request", "Back to Services"])

        service_name = state.get("service_type")
        if batch:
            prompt = f"Choose a common question about {service_name}." if service_name else f"Choose a question from {category}."
        else:
            prompt = f"You have viewed all available questions in {category}. You can start your request, ask your own question, or return to the service list."
    return {
        "session_id": session_id,
        "step": "faq_questions",
        "prompt": prompt,
        "input_type": "faq_questions",
        "options": options,
        "questions": questions,
        "progress": None,
        "state_preview": _safe_state_preview(state),
    }

def _otp_digest(session_id: str, code: str) -> str:
    secret = current_app.config["SECRET_KEY"].encode("utf-8")
    return hmac.new(secret, f"{session_id}:{code}".encode("utf-8"), hashlib.sha256).hexdigest()


def _deliver_contact_code_background(app, session_id: str, email: str | None, phone: str | None, code: str) -> None:
    """Send the OTP email/SMS outside the request/response cycle.

    The email or SMS provider API call can take a few seconds. Running it
    here, in a background thread, lets the chat reply return to the visitor
    immediately instead of the widget appearing to "hang" after they submit
    their phone number. The actual delivery outcome is written back to the
    conversation once the send finishes, well before a human could read and
    type back a 6-digit code.
    """
    with app.app_context():
        try:
            delivery = send_contact_verification_code(email, phone, code)
        except Exception:  # noqa: BLE001
            current_app.logger.exception("Background OTP delivery failed")
            delivery = {"email_sent": False, "sms_sent": False}

        convo = Conversation.query.filter_by(session_id=session_id).first()
        if not convo:
            return
        state = convo.state_data or {}
        # Only overwrite if this is still the OTP the state is waiting on
        # (a new chat / new code request could have replaced it already).
        if state.get("otp_hash") == _otp_digest(session_id, code):
            state["otp_email_sent"] = delivery.get("email_sent", False)
            state["otp_sms_sent"] = delivery.get("sms_sent", False)
            convo.state_data = state
            db.session.commit()


def _issue_contact_code(convo: Conversation, state: dict):
    code = f"{secrets.randbelow(1_000_000):06d}"
    ttl = current_app.config.get("CONTACT_OTP_TTL_SECONDS", 600)
    state["otp_hash"] = _otp_digest(convo.session_id, code)
    state["otp_expires_at"] = (datetime.now(timezone.utc) + timedelta(seconds=ttl)).isoformat()
    state["otp_attempts"] = 0
    # Assume delivery will succeed; the background thread corrects this
    # once the email/SMS API call actually finishes (see function above).
    state["otp_email_sent"] = bool(state.get("email"))
    state["otp_sms_sent"] = False
    convo.state_data = state
    db.session.commit()

    app = current_app._get_current_object()
    threading.Thread(
        target=_deliver_contact_code_background,
        args=(app, convo.session_id, state.get("email"), state.get("phone"), code),
        daemon=True,
    ).start()

    delivery = {"email_sent": state["otp_email_sent"], "sms_sent": state["otp_sms_sent"]}
    return code, delivery


def _verify_contact_code(convo: Conversation, state: dict, raw_code: str):
    code = "".join(ch for ch in (raw_code or "") if ch.isdigit())
    max_attempts = current_app.config.get("CONTACT_OTP_MAX_ATTEMPTS", 5)
    attempts = state.get("otp_attempts", 0) + 1
    state["otp_attempts"] = attempts
    convo.state_data = state
    db.session.commit()

    if attempts > max_attempts:
        return False, "Too many verification attempts. Start a new chat or contact Revived directly."
    try:
        expires_at = datetime.fromisoformat(state.get("otp_expires_at"))
    except (TypeError, ValueError):
        return False, "The verification code is no longer available. Please start a new chat."
    if datetime.now(timezone.utc) > expires_at:
        return False, "The verification code has expired. Please start a new chat to request another code."
    if len(code) != 6 or not hmac.compare_digest(state.get("otp_hash", ""), _otp_digest(convo.session_id, code)):
        return False, "The verification code is incorrect. Please check the six-digit code and try again."

    state["email_verified"] = bool(state.get("otp_email_sent"))
    state["phone_verified"] = bool(state.get("otp_sms_sent"))
    state["verification_method"] = (
        "email" if state["email_verified"] else "sms" if state["phone_verified"] else "unverified"
    )
    state.pop("otp_hash", None)
    state.pop("otp_expires_at", None)
    return True, None


def _set_service(state: dict, service_label: str):
    meta = classify_service(service_label)
    state.update({
        "service_type": service_label,
        "service_category": meta["category"],
        "lead_type": meta["lead_type"],
        "request_type": meta["request_type"],
    })
    return meta


def _service_area_status(state: dict):
    city = (state.get("city") or "").strip()
    state_code = (state.get("state") or "").strip().upper()
    if state_code != "GA":
        return "Outside Current Service Area"
    try:
        configured_count = ServiceArea.query.filter_by(is_active=True).count()
        if configured_count:
            row = ServiceArea.query.filter(
                ServiceArea.is_active.is_(True),
                db.func.lower(ServiceArea.city) == city.lower(),
                ServiceArea.state == state_code,
            ).first()
            if not row:
                return "Service Area Review Required"
            return {
                "Primary": "Primary Service Area",
                "Extended": "Extended Service Area",
                "Review Required": "Service Area Review Required",
                "Outside": "Outside Current Service Area",
            }.get(row.service_tier, "Service Area Review Required")
    except Exception:
        db.session.rollback()
    return service_area_status(state)


def _yes_no(value):
    if isinstance(value, bool):
        return value
    cleaned = str(value or "").strip().lower()
    if cleaned == "yes":
        return True
    if cleaned == "no":
        return False
    return None


def _safe_state_preview(state: dict, detailed=False):
    keys = [
        "service_type", "service_category", "lead_type", "request_type", "full_name", "email",
        "phone", "phone_display", "email_verified", "phone_verified", "city", "state",
        "address_validation_status", "timeline", "budget_range", "contact_method",
        "contact_day", "contact_time", "time_zone", "user_question", "submitted_links",
    ]
    preview = {key: state.get(key) for key in keys if state.get(key) not in (None, "", [])}
    preview["service_area_status"] = _service_area_status(state) if state.get("state") else None
    preview["priority"] = priority_from_state(state)
    preview["client_classification"] = client_classification(state) if state.get("service_type") else None
    if detailed:
        preview["service_details"] = state.get("service_details", {})
        preview["consent_service"] = state.get("consent_service", False)
        preview["consent_marketing"] = state.get("consent_marketing", False)
    return preview


def _normalise_phone_for_duplicate(value: str | None) -> str:
    return "".join(ch for ch in (value or "") if ch.isdigit())[-10:]


def _find_duplicate_candidate(state: dict):
    """Return the strongest recent contact match without blocking submission."""
    email = (state.get("email") or "").strip().lower()
    phone = _normalise_phone_for_duplicate(state.get("phone"))
    if not email and not phone:
        return None, None

    cutoff = datetime.now(timezone.utc) - timedelta(days=current_app.config.get("DUPLICATE_LOOKBACK_DAYS", 30))
    clauses = []
    if email:
        clauses.append(func.lower(Lead.email) == email)
    if phone:
        # Stored numbers are already normalised by the validator in normal flows.
        clauses.append(Lead.phone.like(f"%{phone}"))
    candidates = Lead.query.filter(Lead.created_at >= cutoff, or_(*clauses)).order_by(Lead.created_at.desc()).limit(25).all()

    best = None
    best_score = -1
    best_reasons = []
    state_service = (state.get("service_type") or "").strip().lower()
    state_city = (state.get("city") or "").strip().lower()
    state_region = (state.get("state") or "").strip().lower()

    for candidate in candidates:
        reasons = []
        score = 0
        if email and (candidate.email or "").strip().lower() == email:
            reasons.append("same email address")
            score += 4
        if phone and _normalise_phone_for_duplicate(candidate.phone) == phone:
            reasons.append("same phone number")
            score += 4
        if state_service and candidate.service_request and (candidate.service_request.service_type or "").strip().lower() == state_service:
            reasons.append("same requested service")
            score += 2
        if state_city and state_region and candidate.project_location:
            if (candidate.project_location.city or "").strip().lower() == state_city and (candidate.project_location.state or "").strip().lower() == state_region:
                reasons.append("same city and state")
                score += 1
        if score > best_score:
            best = candidate
            best_score = score
            best_reasons = reasons

    if not best or best_score < 4:
        return None, None
    reason = f"Possible repeat of {best.reference_number}: " + ", ".join(best_reasons)
    return best, reason


def _send_lead_notifications_background(app, lead_id: int, send_confirmation: bool) -> None:
    """Send the owner/customer emails after the lead is already saved.

    The lead row is committed before this runs, so a slow or failing email
    provider can never lose a submission — it only affects how quickly the
    notification/confirmation emails go out, not whether the lead is saved.
    """
    with app.app_context():
        lead = Lead.query.get(lead_id)
        if not lead:
            return
        try:
            send_owner_notification(lead)
        except Exception:  # noqa: BLE001
            current_app.logger.exception("Background owner notification failed")
        if send_confirmation:
            try:
                send_user_confirmation(lead)
            except Exception:  # noqa: BLE001
                current_app.logger.exception("Background user confirmation failed")


def _dispatch_lead_notifications(lead: Lead, send_confirmation: bool) -> None:
    app = current_app._get_current_object()
    threading.Thread(
        target=_send_lead_notifications_background,
        args=(app, lead.id, send_confirmation),
        daemon=True,
    ).start()


def _send_unanswered_question_notification_background(app, question_id: int) -> None:
    with app.app_context():
        question = UnansweredQuestion.query.get(question_id)
        if not question:
            return
        try:
            send_unanswered_question_notification(question)
        except Exception:  # noqa: BLE001
            current_app.logger.exception("Background unanswered-question notification failed")


def _dispatch_unanswered_question_notification(question: UnansweredQuestion) -> None:
    app = current_app._get_current_object()
    threading.Thread(
        target=_send_unanswered_question_notification_background,
        args=(app, question.id),
        daemon=True,
    ).start()


def _create_lead_from_state(convo: Conversation, state: dict) -> Lead:
    existing = Lead.query.filter_by(session_id=convo.session_id).first()
    if existing:
        return existing

    priority = priority_from_state(state)
    area_status = _service_area_status(state)
    duplicate_lead, duplicate_reason = _find_duplicate_candidate(state)
    lead = Lead(
        session_id=convo.session_id,
        lead_type=state.get("lead_type", "general_estimate"),
        client_classification=client_classification(state),
        qualification_level="Contact Verified" if state.get("email_verified") or state.get("phone_verified") else "Contact Verification Pending",
        service_area_status=area_status,
        full_name=state["full_name"],
        email=state["email"],
        email_verified=bool(state.get("email_verified")),
        phone=state["phone"],
        phone_verified=bool(state.get("phone_verified")),
        preferred_contact_method=state.get("contact_method"),
        preferred_contact_day=state.get("contact_day"),
        preferred_contact_time=state.get("contact_time"),
        preferred_time_zone=state.get("time_zone", "Eastern Time"),
        consent_service=bool(state.get("consent_service")),
        consent_marketing=bool(state.get("consent_marketing")),
        user_question=state.get("user_question"),
        submitted_links=state.get("submitted_links", []),
        status="New",
        priority=priority,
        duplicate_status="Flagged" if duplicate_lead else "Unique",
        duplicate_of_lead_id=duplicate_lead.id if duplicate_lead else None,
        duplicate_reason=duplicate_reason,
        duplicate_checked_at=datetime.now(timezone.utc),
    )
    db.session.add(lead)
    db.session.flush()

    location = ProjectLocation(
        lead_id=lead.id,
        street_address=None,
        city=state.get("city"),
        state=state.get("state"),
        zip_code="",
        county=None,
        property_type=None,
        floor_level=None,
        access_information=None,
        occupancy_status=None,
        address_validation_status=state.get("address_validation_status"),
        service_area_status=area_status,
    )
    db.session.add(location)

    details = state.get("service_details", {})
    request_row = ServiceRequest(
        lead_id=lead.id,
        service_category=state.get("service_category", "Other"),
        service_type=state.get("service_type", "Other Home Improvement Enquiry"),
        request_type=state.get("request_type"),
        issue_type=details.get("issue_type") or details.get("project_reason"),
        issue_description=details.get("issue_description"),
        quantity=details.get("quantity"),
        urgency=priority,
        project_timeline=state.get("timeline"),
        budget_range=state.get("budget_range"),
        measurements_available=details.get("measurements_available"),
        approximate_dimensions=details.get("approximate_dimensions"),
        material_preference=details.get("material_preference"),
        style_preference=details.get("style_preference"),
        opening_secure=details.get("opening_secure"),
        broken_glass_exposed=details.get("broken_glass_exposed"),
        active_water_entry=details.get("active_water_entry"),
        visible_rot=details.get("visible_rot"),
        operable=details.get("operable"),
        lock_working=details.get("lock_working"),
        upper_floor=details.get("upper_floor"),
        access_notes=None,
        additional_notes=state.get("user_question"),
        answers=details,
    )
    db.session.add(request_row)

    UploadedFile.query.filter_by(conversation_id=convo.id, lead_id=None).update({"lead_id": lead.id})
    UnansweredQuestion.query.filter_by(conversation_id=convo.id, lead_id=None).update({"lead_id": lead.id})

    convo.lead_id = lead.id
    convo.status = "completed"
    convo.completed_at = datetime.now(timezone.utc)
    convo.current_step = "submit"
    db.session.commit()

    _dispatch_lead_notifications(lead, send_confirmation=bool(lead.consent_service))
    return lead


def _create_contact_lead_from_state(convo: Conversation, state: dict) -> Lead:
    """Create a lightweight lead from the Contact Revived form.

    This route intentionally requires only a name, at least one contact method,
    a short message, and permission to respond. It does not force visitors
    through the full project-estimate questionnaire.
    """
    existing = Lead.query.filter_by(session_id=convo.session_id).first()
    if existing:
        return existing

    duplicate_lead, duplicate_reason = _find_duplicate_candidate(state)
    is_service_contact = state.get("entry_mode") == "service_contact" and bool(state.get("service_type"))
    service_type = state.get("service_type") if is_service_contact else "General Contact Request"
    service_category = state.get("service_category") if is_service_contact else "Other"
    lead_type = state.get("lead_type") if is_service_contact else "general_enquiry"
    request_type = "Enquiry"
    lead = Lead(
        session_id=convo.session_id,
        lead_type=lead_type,
        client_classification=f"{service_type} Enquiry" if is_service_contact else "General Contact Enquiry",
        qualification_level="Contact Information Incomplete",
        service_area_status="Service Area Review Required",
        full_name=state["full_name"],
        email=state.get("email") or "",
        email_verified=False,
        phone=state.get("phone") or "",
        phone_verified=False,
        preferred_contact_method=state.get("contact_method") or "No preference",
        preferred_contact_day="No preference",
        preferred_contact_time="No preference",
        preferred_time_zone="Eastern Time",
        consent_service=True,
        consent_marketing=False,
        user_question=state.get("user_question"),
        submitted_links=[],
        status="New",
        priority="Normal",
        duplicate_status="Flagged" if duplicate_lead else "Unique",
        duplicate_of_lead_id=duplicate_lead.id if duplicate_lead else None,
        duplicate_reason=duplicate_reason,
        duplicate_checked_at=datetime.now(timezone.utc),
    )
    db.session.add(lead)
    db.session.flush()

    request_row = ServiceRequest(
        lead_id=lead.id,
        service_category=service_category,
        service_type=service_type,
        request_type=request_type,
        issue_description=state.get("user_question"),
        urgency="Normal",
        additional_notes=state.get("user_question"),
        answers={"contact_message": state.get("user_question")},
    )
    db.session.add(request_row)

    UnansweredQuestion.query.filter_by(conversation_id=convo.id, lead_id=None).update({"lead_id": lead.id})
    convo.lead_id = lead.id
    convo.status = "completed"
    convo.completed_at = datetime.now(timezone.utc)
    convo.current_step = "submit"
    db.session.commit()

    _dispatch_lead_notifications(lead, send_confirmation=bool(lead.email))
    return lead


def _submission_response(lead: Lead):
    location = lead.project_location
    service = lead.service_request
    is_contact_request = bool(service and service.request_type == "Enquiry")
    location_text = (
        f"{location.city}, {location.state}"
        if location and location.city and location.state
        else "Not provided"
    )
    return {
        "session_id": lead.session_id,
        "step": "submit",
        "prompt": (
            f"Thank you, {lead.full_name}. Your message has been sent to Revived Windows and Doors LLC."
            if is_contact_request
            else f"Thank you, {lead.full_name}. Your service request has been submitted to Revived Windows and Doors LLC."
        ),
        "input_type": "terminal",
        "request_kind": "contact" if is_contact_request else "service",
        "reference_number": lead.reference_number,
        "service": service.service_type if service else lead.lead_type,
        "location": location_text,
        "preferred_contact": lead.preferred_contact_method or "No preference",
        "message": lead.user_question or "",
        "priority": lead.priority,
        "notice": (
            "The Revived team will review your message and contact you during business hours."
            if is_contact_request
            else "The team will review the project details and contact you regarding the next step. An urgent submission does not guarantee an immediate arrival time."
        ),
        "business_phone": current_app.config["BUSINESS_PHONE"],
        "business_email": current_app.config["BUSINESS_EMAIL"],
        "progress": None,
    }


@api_bp.route("/chat/start", methods=["POST"])
@limiter.limit("30 per minute")
def chat_start():
    body = request.get_json(silent=True) or {}
    session_id = body.get("session_id") or str(uuid.uuid4())
    convo = _get_or_create_conversation(session_id)

    # Move older saved Contact Revived sessions onto the new form automatically.
    if convo.status != "completed" and convo.current_step == "contact_info":
        state = dict(convo.state_data or {})
        state.update({
            "entry_mode": "contact",
            "lead_type": "general_enquiry",
            "service_category": "Other",
            "service_type": "General Contact Request",
            "request_type": "Enquiry",
        })
        convo.current_step = "contact_form"
        convo.state_data = state
        db.session.commit()

    if convo.status == "completed":
        lead = Lead.query.filter_by(session_id=session_id).first()
        if lead:
            return jsonify(_submission_response(lead))
        return jsonify({
            "session_id": session_id, "step": "submit",
            "prompt": "This conversation has been completed. Start a new chat to submit another request.",
            "input_type": "terminal", "progress": None,
        })

    response = _step_response(session_id, convo.current_step, convo.state_data or {})
    existing_messages = convo.messages[-50:] if convo.messages else []
    if existing_messages:
        response["history"] = [
            {"sender": m.sender, "content": m.content, "validation_status": m.validation_status}
            for m in existing_messages
        ]
    else:
        _log_message(convo, "bot", response.get("prompt", ""), "system")
    return jsonify(response)


@api_bp.route("/chat/message", methods=["POST"])
@limiter.limit("60 per minute")
def chat_message():
    data = request.get_json(force=True) or {}
    session_id = data.get("session_id")
    user_input = str(data.get("input", "") or "").strip()
    if not session_id:
        return jsonify({"error": "session_id is required"}), 400
    convo = Conversation.query.filter_by(session_id=session_id).first()
    if not convo:
        return jsonify({"error": "Conversation not found."}), 404
    if convo.status == "completed":
        lead = Lead.query.filter_by(session_id=session_id).first()
        return jsonify(_submission_response(lead)) if lead else (jsonify({"error": "Conversation completed."}), 409)

    state = dict(convo.state_data or {})
    current_step = convo.current_step
    if user_input:
        _log_message(convo, "user", user_input, "text")

    if current_step == "welcome":
        if user_input == "Request a Free Estimate":
            state["entry_mode"] = "estimate"
            target_step = "general_service"
        elif user_input == "Window Services":
            state["entry_mode"] = "faq"
            target_step = "window_service"
        elif user_input == "Door Services":
            state["entry_mode"] = "faq"
            target_step = "door_service"
        elif user_input == "Glass, Skylight and Screen":
            # Backward compatibility for an older open browser session.
            state["entry_mode"] = "faq"
            target_step = "specialty_service"
        elif user_input == "Urgent Repair Help":
            state["entry_mode"] = "estimate"
            _set_service(state, "Urgent Board-Up or Security Issue")
            target_step = "collect_name"
        elif user_input == "Recent Projects":
            convo.current_step = "public_projects"
            convo.state_data = state
            db.session.commit()
            return jsonify({
                "session_id": session_id, "step": "public_projects", "prompt": "Explore recent Revived window and door work.",
                "input_type": "projects", "projects": _public_projects(12),
                "options": ["Request a Similar Service", "Return to Main Menu"], "progress": None,
            })
        elif user_input == "FAQs and Helpful Articles":
            target_step = "faq_menu"
        elif user_input == "Service Areas":
            convo.current_step = "public_locations"
            convo.state_data = state
            db.session.commit()
            return jsonify({
                "session_id": session_id, "step": "public_locations", "prompt": "Revived serves Adairsville and surrounding North Georgia and Atlanta communities.",
                "input_type": "locations", "locations": _public_locations(40),
                "options": ["Check My Project Location", "Return to Main Menu"], "progress": None,
            })
        elif user_input == "Contact Revived":
            state.update({
                "entry_mode": "contact",
                "lead_type": "general_enquiry",
                "service_category": "Other",
                "service_type": "General Contact Request",
                "request_type": "Enquiry",
            })
            convo.current_step = "contact_form"
            convo.state_data = state
            db.session.commit()
            return jsonify(_step_response(session_id, "contact_form", state, progress=None))
        elif len(user_input) >= 4:
            question = UnansweredQuestion(
                conversation_id=convo.id,
                question=user_input[:2000],
                service_context=state.get("service_type") or "Welcome screen",
            )
            db.session.add(question)
            state["user_question"] = user_input[:2000]
            convo.current_step = "faq_no_answer"
            convo.state_data = state
            db.session.commit()
            _dispatch_unanswered_question_notification(question)
            return jsonify({
                "session_id": session_id, "step": "faq_no_answer",
                "prompt": "I do not have an approved answer for that yet. Your question has been saved and sent to the Revived team.",
                "input_type": "buttons",
                "options": ["Include It With a Service Request", "Return to Main Menu"], "progress": None,
            })
        else:
            return _validation_error(convo, "Please choose one of the available options or type a complete question.")

    elif current_step in {"general_service", "window_service", "door_service", "specialty_service"}:
        allowed_by_step = {
            "general_service": GENERAL_SERVICES,
            "window_service": WINDOW_SERVICES,
            "door_service": DOOR_SERVICES,
            "specialty_service": SPECIALTY_SERVICES,
        }
        if user_input not in allowed_by_step[current_step]:
            return _validation_error(convo, "Please choose one of the available Revived services.")
        state["service_menu_step"] = current_step
        state.pop("faq_flow", None)
        _set_service(state, user_input)
        if user_input == "Window Cleaning Services" and state.get("entry_mode") != "estimate":
            state["faq_flow"] = "window_cleaning"
        # The estimate button is a direct lead-capture journey. Service cards
        # selected from Window Services or Door Services remain FAQ-first.
        if state.get("entry_mode") == "estimate":
            target_step = "collect_name"
        else:
            faq_category = faq_category_for_service(user_input)
            if faq_category:
                state.update({"faq_category": faq_category, "faq_viewed": []})
                convo.current_step = "faq_questions"
                convo.state_data = state
                db.session.commit()
                return jsonify(_faq_batch_response(session_id, state))
            target_step = "collect_name"

    elif current_step == "public_projects":
        if user_input == "Return to Main Menu":
            target_step = "welcome"
        elif user_input == "Request a Similar Service":
            state["entry_mode"] = "estimate"
            target_step = "general_service"
        else:
            return _validation_error(convo, "Choose Request a Similar Service or Return to Main Menu.")

    elif current_step == "public_locations":
        if user_input == "Return to Main Menu":
            target_step = "welcome"
        elif user_input == "Check My Project Location":
            state["entry_mode"] = "estimate"
            target_step = "general_service"
        else:
            return _validation_error(convo, "Choose Check My Project Location or Return to Main Menu.")

    elif current_step == "contact_info":
        # Backward compatibility for a browser or database session created before V9.6.
        state.update({
            "entry_mode": "contact",
            "lead_type": "general_enquiry",
            "service_category": "Other",
            "service_type": "General Contact Request",
            "request_type": "Enquiry",
        })
        convo.current_step = "contact_form"
        convo.state_data = state
        db.session.commit()
        return jsonify(_step_response(session_id, "contact_form", state, progress=None))

    elif current_step == "contact_form":
        contact = data.get("contact_request") or {}
        name_result = validators.validate_name(str(contact.get("full_name") or ""))
        if not name_result.valid:
            return _validation_error(convo, name_result.message)

        raw_email = str(contact.get("email") or "").strip()
        raw_phone = str(contact.get("phone") or "").strip()
        if not raw_email and not raw_phone:
            return _validation_error(convo, "Please enter an email address or phone number so the Revived team can contact you.")

        email = ""
        if raw_email:
            email_result = validators.validate_email(raw_email)
            if not email_result.valid:
                return _validation_error(convo, email_result.message, email_result.suggestion)
            email = email_result.value

        phone = ""
        phone_display = ""
        if raw_phone:
            phone_result = validators.validate_us_phone(raw_phone)
            if not phone_result.valid:
                return _validation_error(convo, phone_result.message)
            phone = phone_result.value
            phone_display = phone_result.message

        details = str(contact.get("details") or "").strip()
        if len(details) < 8:
            return _validation_error(convo, "Please add a few details about how the Revived team can help.")
        if len(details) > 3000:
            return _validation_error(convo, "Please keep your message under 3,000 characters.")
        if not bool(contact.get("consent_service")):
            return _validation_error(convo, "Please allow the Revived team to contact you about this enquiry.")

        method = "Email and Phone" if email and phone else "Email" if email else "Phone"
        state.update({
            "full_name": name_result.value,
            "email": email,
            "phone": phone,
            "phone_display": phone_display,
            "email_verified": False,
            "phone_verified": False,
            "contact_method": method,
            "consent_service": True,
            "consent_marketing": False,
            "user_question": details,
            "service_details": {"issue_description": details},
        })
        convo.state_data = state
        _log_message(convo, "user", "Submitted the Contact Revived form.", "form")
        lead = _create_contact_lead_from_state(convo, state)
        return jsonify(_submission_response(lead))

    elif current_step == "faq_menu":
        if user_input == "Return to Main Menu":
            target_step = "welcome"
        elif user_input == "Ask My Own Question":
            target_step = "faq_own_question"
        elif user_input == "Helpful Articles":
            convo.current_step = "articles"
            db.session.commit()
            return jsonify({
                "session_id": session_id, "step": "articles", "prompt": "Helpful articles from Revived Windows and Doors.",
                "input_type": "articles", "articles": ARTICLES,
                "options": ["Start a Service Request", "Return to FAQ Menu"], "progress": None,
            })
        elif user_input in FAQ_MENU_BUTTONS:
            state.update({"faq_category": user_input, "faq_viewed": []})
            convo.current_step = "faq_questions"
            convo.state_data = state
            db.session.commit()
            return jsonify(_faq_batch_response(session_id, state))
        else:
            return _validation_error(convo, "Choose an FAQ category.")

    elif current_step == "articles":
        if user_input == "Return to FAQ Menu":
            target_step = "faq_menu"
        elif user_input == "Start a Service Request":
            state["entry_mode"] = "estimate"
            target_step = "general_service"
        else:
            return _validation_error(convo, "Choose Start a Service Request or Return to FAQ Menu.")

    elif current_step == "faq_questions":
        if state.get("faq_flow") == "window_cleaning" and user_input == "Send My Details":
            state["entry_mode"] = "service_contact"
            state["request_type"] = "Enquiry"
            convo.current_step = "contact_form"
            convo.state_data = state
            db.session.commit()
            return jsonify(_step_response(
                session_id,
                "contact_form",
                state,
                prompt="Please share your name, email address or phone number, and any details about the window cleaning service you need.",
                progress=None,
            ))
        if user_input in {"Back to Services", "Return to FAQ Menu"}:
            target_step = _service_menu_step(state) if state.get("service_type") else "faq_menu"
        elif user_input in {"Start My Service Request", "Start a Service Request"}:
            target_step = _start_request_step(state)
        elif user_input == "Ask My Own Question":
            target_step = "faq_own_question"
        elif user_input == "Pricing and Estimate Questions":
            state.update({"faq_category": "Pricing and Estimate FAQs", "faq_viewed": []})
            convo.current_step = "faq_questions"
            convo.state_data = state
            db.session.commit()
            return jsonify(_faq_batch_response(session_id, state))
        elif user_input == "Warranty and Workmanship Questions":
            state.update({"faq_category": "Warranty and Workmanship FAQs", "faq_viewed": []})
            convo.current_step = "faq_questions"
            convo.state_data = state
            db.session.commit()
            return jsonify(_faq_batch_response(session_id, state))
        else:
            item = FaqItem.query.filter_by(category=state.get("faq_category"), question=user_input, is_active=True).first()
            if not item:
                return _validation_error(convo, "Choose one of the available question buttons.")
            state["faq_viewed"] = list(dict.fromkeys(state.get("faq_viewed", []) + [item.id]))
            state["last_faq_question"] = item.question
            convo.current_step = "faq_after_answer"
            convo.state_data = state
            db.session.commit()
            is_window_cleaning_flow = state.get("faq_flow") == "window_cleaning"
            return jsonify({
                "session_id": session_id,
                "step": "faq_after_answer",
                "prompt": f"{item.answer}\n\nAre you interested in moving forward with this service?",
                "input_type": "buttons",
                "options": ["Yes", "No", "Back to Services"] if is_window_cleaning_flow else ["Yes, Start My Request", "No, Show More Questions", "Back to Services"],
                "progress": None,
                "state_preview": _safe_state_preview(state),
            })

    elif current_step == "faq_after_answer":
        if state.get("faq_flow") == "window_cleaning":
            if user_input == "Yes":
                convo.current_step = "faq_questions"
                convo.state_data = state
                db.session.commit()
                return jsonify(_faq_batch_response(session_id, state))
            if user_input == "No":
                state["entry_mode"] = "service_contact"
                state["request_type"] = "Enquiry"
                convo.current_step = "contact_form"
                convo.state_data = state
                db.session.commit()
                return jsonify(_step_response(
                    session_id,
                    "contact_form",
                    state,
                    prompt="Please share your name, email address or phone number, and any details about the window cleaning service you need.",
                    progress=None,
                ))
            if user_input == "Back to Services":
                target_step = _service_menu_step(state)
            else:
                return _validation_error(convo, "Choose Yes, No, or Back to Services.")
        elif user_input == "No, Show More Questions":
            convo.current_step = "faq_questions"
            convo.state_data = state
            db.session.commit()
            return jsonify(_faq_batch_response(session_id, state))
        elif user_input == "Yes, Start My Request":
            target_step = _start_request_step(state)
        elif user_input == "Back to Services":
            target_step = _service_menu_step(state)
        else:
            return _validation_error(convo, "Choose Yes, Start My Request, No, Show More Questions, or Back to Services.")

    elif current_step == "faq_own_question":
        if not user_input:
            return _validation_error(convo, "Please enter your question.")
        question = UnansweredQuestion(
            conversation_id=convo.id,
            question=user_input,
            service_context=state.get("service_type"),
        )
        db.session.add(question)
        state["user_question"] = user_input
        convo.current_step = "faq_no_answer"
        convo.state_data = state
        db.session.commit()
        _dispatch_unanswered_question_notification(question)
        return jsonify({
            "session_id": session_id, "step": "faq_no_answer",
            "prompt": "I do not have an approved answer for that yet. Your question has been saved for the Revived team.",
            "input_type": "buttons",
            "options": ["Continue With This Service", "Show More Questions", "Back to Services"], "progress": None,
        })

    elif current_step == "faq_no_answer":
        if user_input in {"Continue With This Service", "Include It With a Service Request"}:
            state["user_question"] = state.get("user_question") or "Question submitted for human review"
            target_step = _start_request_step(state)
        elif user_input == "Show More Questions":
            convo.current_step = "faq_questions"
            convo.state_data = state
            db.session.commit()
            return jsonify(_faq_batch_response(session_id, state))
        elif user_input in {"Back to Services", "Return to Main Menu"}:
            target_step = _service_menu_step(state) if state.get("service_type") else "welcome"
        else:
            return _validation_error(convo, "Choose Continue With This Service, Show More Questions, or Back to Services.")

    elif current_step == "collect_name":
        result = validators.validate_name(user_input)
        if not result.valid:
            return _validation_error(convo, result.message)
        state["full_name"] = result.value
        target_step = "collect_email"

    elif current_step == "collect_email":
        result = validators.validate_email(user_input)
        if not result.valid:
            return _validation_error(convo, result.message, result.suggestion)
        state["email"] = result.value
        target_step = "collect_phone"

    elif current_step == "collect_phone":
        result = validators.validate_us_phone(user_input)
        if not result.valid:
            return _validation_error(convo, result.message)
        state["phone"] = result.value
        state["phone_display"] = result.message
        code, delivery = _issue_contact_code(convo, state)
        delivered = bool(delivery.get("email_sent") or delivery.get("sms_sent"))
        if delivered:
            target_step = "verify_contact"
            channels = []
            if delivery.get("email_sent"):
                channels.append("email")
            if delivery.get("sms_sent"):
                channels.append("text message")
            extra = {
                "delivery_channels": channels,
                "allow_unverified": True,
                "can_resend": True,
            }
        else:
            # Local development and unconfigured deployments continue without
            # exposing a development OTP in the customer interface.
            state["email_verified"] = False
            state["phone_verified"] = False
            state["verification_method"] = "unverified"
            state.pop("otp_hash", None)
            state.pop("otp_expires_at", None)
            state.pop("otp_attempts", None)
            target_step = "collect_location"
            extra = {"prompt": "Contact details saved. Please add the project city and state."}
    elif current_step == "verify_contact":
        if user_input == "continue_unverified":
            state["email_verified"] = False
            state["phone_verified"] = False
            state["verification_method"] = "unverified"
            state.pop("otp_hash", None)
            state.pop("otp_expires_at", None)
            target_step = "collect_location"
        elif user_input == "resend_code":
            code, delivery = _issue_contact_code(convo, state)
            channels = []
            if delivery.get("email_sent"):
                channels.append("email")
            if delivery.get("sms_sent"):
                channels.append("text message")
            extra = {
                "delivery_channels": channels,
                "allow_unverified": True,
                "can_resend": bool(delivery.get("email_sent") or current_app.config.get("SMS_WEBHOOK_URL")),
                "prompt": "A new six-digit verification code has been issued.",
            }
            target_step = "verify_contact"
        else:
            verified, message = _verify_contact_code(convo, state, user_input)
            if not verified:
                return _validation_error(convo, message)
            target_step = "collect_location"

    elif current_step == "collect_location":
        location = data.get("location") or {}
        result = validators.validate_location(location.get("city"), location.get("state"))
        if not result.valid:
            return _validation_error(convo, result.message, result.suggestion)
        state.update({
            "city": result.value["city"],
            "state": result.value["state"],
            "zip": "",
            "street_address": None,
            "county": None,
            "address_validation_status": result.value.get("validation_status"),
            "property_type": None,
            "floor_level": None,
            "access_information": None,
            "occupancy_status": None,
            "service_details": {},
        })
        target_step = "collect_timeline"

    elif current_step == "collect_timeline":
        if user_input not in get_step("collect_timeline")["options"]:
            return _validation_error(convo, "Please select a project timeline.")
        state["timeline"] = user_input
        target_step = "collect_budget"

    elif current_step == "collect_budget":
        if user_input not in get_step("collect_budget")["options"]:
            return _validation_error(convo, "Please select a budget option.")
        state["budget_range"] = user_input
        target_step = "collect_contact_preference"

    elif current_step == "collect_contact_preference":
        pref = data.get("contact_preference") or {}
        method = pref.get("method")
        if method not in get_step("collect_contact_preference")["methods"]:
            return _validation_error(convo, "Please choose a contact method.")
        result = validators.validate_contact_preference(pref.get("day"), pref.get("time"), pref.get("time_zone"))
        if not result.valid:
            return _validation_error(convo, result.message)
        state.update({
            "contact_method": method, "contact_day": result.value["day"],
            "contact_time": result.value["time"], "time_zone": result.value["time_zone"],
        })
        target_step = "ask_question"

    elif current_step == "ask_question":
        state["user_question"] = user_input or None
        target_step = "upload_files"

    elif current_step == "upload_files":
        target_step = "consent"

    elif current_step == "consent":
        consent = data.get("consent") or {}
        if not consent.get("service"):
            return _validation_error(convo, "You must allow Revived to contact you about this service request.")
        state["consent_service"] = True
        state["consent_marketing"] = bool(consent.get("marketing"))
        target_step = "review"

    elif current_step == "review":
        if user_input == "edit_callback":
            target_step = "collect_contact_preference"
        elif user_input == "start_over":
            target_step = "welcome"
            state = {}
        elif user_input == "submit":
            errors = submission_validation_errors(state)
            if errors:
                return _validation_error(convo, " ".join(errors))
            lead = _create_lead_from_state(convo, state)
            return jsonify(_submission_response(lead))
        else:
            return _validation_error(convo, "Choose Submit Service Request or edit the enquiry.")

    else:
        target_step = "welcome"

    convo.current_step = target_step
    convo.flow_type = state.get("lead_type")
    convo.state_data = state
    db.session.commit()

    response_extra = locals().get("extra", {})
    if target_step == "review":
        review_data = _safe_state_preview(state, detailed=True)
        review_data["validation_errors"] = submission_validation_errors(state)
        review_data["uploaded_files"] = [
            {"name": f.original_filename, "category": f.document_category, "scan_status": f.scan_status}
            for f in UploadedFile.query.filter_by(conversation_id=convo.id).all()
        ]
        response_extra["review_data"] = review_data
    response = _step_response(session_id, target_step, state, **response_extra)
    _log_message(convo, "bot", response.get("prompt", ""), "system")
    return jsonify(response)


@api_bp.route("/chat/upload", methods=["POST"])
@limiter.limit("15 per minute")
def chat_upload():
    session_id = request.form.get("session_id")
    if not session_id:
        return jsonify({"error": "session_id is required"}), 400
    convo = Conversation.query.filter_by(session_id=session_id).first()
    if not convo:
        return jsonify({"error": "Conversation not found."}), 404
    if convo.status == "completed":
        return jsonify({"error": "This request has already been submitted. Start a new chat to upload files for another project."}), 409
    uploaded = request.files.get("file")
    if not uploaded:
        return jsonify({"error": "No file provided."}), 400

    existing_count = UploadedFile.query.filter_by(conversation_id=convo.id).count()
    max_files = current_app.config["MAX_FILES_PER_SUBMISSION"]
    if existing_count >= max_files:
        return jsonify({"error": f"You may upload a maximum of {max_files} files."}), 422

    file_bytes = uploaded.read()
    result = file_security.validate_upload(
        uploaded.filename,
        file_bytes,
        current_app.config["ALLOWED_EXTENSIONS"],
        current_app.config.get("MAX_FILE_SIZE", 10 * 1024 * 1024),
    )
    if not result.valid:
        return jsonify({"error": result.message}), 422

    storage_path = file_security.save_upload(file_bytes, result.safe_filename, current_app.config["UPLOAD_FOLDER"])
    scan_status = file_security.run_malware_scan(
        storage_path,
        current_app.config.get("CLAMSCAN_PATH", ""),
        current_app.config.get("CLAMSCAN_TIMEOUT_SECONDS", 45),
    )
    file_record = UploadedFile(
        conversation_id=convo.id,
        original_filename=uploaded.filename,
        stored_filename=result.safe_filename,
        file_type=result.extension,
        document_category=request.form.get("document_category") or "Project Photo",
        file_size=len(file_bytes),
        storage_path=storage_path,
        scan_status=scan_status,
        scanned_at=datetime.now(timezone.utc) if scan_status != "pending" else None,
    )
    db.session.add(file_record)
    db.session.commit()
    _log_message(convo, "user", f"Uploaded file: {uploaded.filename}", "file")
    scan_messages = {
        "clean": "File received and security scanning reported it as clean.",
        "infected": "File received but security scanning flagged it. The file is locked.",
        "error": "File received but security scanning could not complete. The file is locked.",
        "pending": "File received and remains locked until security scanning is configured and completed.",
    }
    return jsonify({
        "file_id": file_record.id,
        "original_filename": file_record.original_filename,
        "scan_status": file_record.scan_status,
        "message": scan_messages.get(file_record.scan_status, scan_messages["pending"]),
    })


@api_bp.route("/chat/link", methods=["POST"])
@limiter.limit("20 per minute")
def chat_link():
    data = request.get_json(force=True) or {}
    session_id = data.get("session_id")
    convo = Conversation.query.filter_by(session_id=session_id).first()
    if not convo:
        return jsonify({"error": "Conversation not found."}), 404
    if convo.status == "completed":
        return jsonify({"error": "This request has already been submitted. Start a new chat to add another reference link."}), 409
    result = validators.validate_url(data.get("url"))
    if not result.valid:
        return jsonify({"error": result.message}), 422
    state = dict(convo.state_data or {})
    links = list(dict.fromkeys(state.get("submitted_links", []) + [result.value]))
    if len(links) > 5:
        return jsonify({"error": "You may add a maximum of five links."}), 422
    state["submitted_links"] = links
    convo.state_data = state
    db.session.commit()
    _log_message(convo, "user", f"Added link: {result.value}", "link")
    return jsonify({"url": result.value, "message": "Link added to your service request."})


@api_bp.route("/chat/new", methods=["POST"])
@limiter.limit("20 per minute")
def chat_new():
    session_id = str(uuid.uuid4())
    convo = _get_or_create_conversation(session_id)
    return jsonify(_step_response(session_id, convo.current_step, convo.state_data or {}))
