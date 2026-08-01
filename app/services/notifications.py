"""Transactional email and SMS notifications for Revived Windows and Doors.

The database is committed before delivery is attempted. SMTP failures are
recorded in EmailLog and never discard a customer service request.
"""
from __future__ import annotations

import json
import smtplib
import urllib.request
from datetime import datetime, timezone
from email.message import EmailMessage
from html import escape

from flask import current_app

from app import db
from app.models.email_log import EmailLog


def smtp_is_configured() -> bool:
    """Return True only when the minimum SMTP settings are available."""
    return bool(
        current_app.config.get("MAIL_SERVER")
        and current_app.config.get("MAIL_DEFAULT_SENDER")
        and current_app.config.get("OWNER_EMAIL")
    )


def smtp_configuration_summary() -> dict:
    """Safe, password-free SMTP information for the admin dashboard."""
    return {
        "configured": smtp_is_configured(),
        "server": current_app.config.get("MAIL_SERVER") or "Not configured",
        "port": current_app.config.get("MAIL_PORT", 587),
        "tls": bool(current_app.config.get("MAIL_USE_TLS", True)),
        "ssl": bool(current_app.config.get("MAIL_USE_SSL", False)),
        "sender": current_app.config.get("MAIL_DEFAULT_SENDER") or "Not configured",
        "owner_email": current_app.config.get("OWNER_EMAIL") or "Not configured",
    }


def _record_log(
    lead_id,
    recipient,
    subject,
    status,
    error=None,
    notification_type="general",
    retry_count=0,
):
    log = EmailLog(
        lead_id=lead_id,
        recipient=recipient or "(unset)",
        subject=subject,
        notification_type=notification_type,
        delivery_status=status,
        sent_at=datetime.now(timezone.utc) if status == "sent" else None,
        error_details=error,
        retry_count=retry_count,
    )
    db.session.add(log)
    db.session.commit()
    return log


def _smtp_send(recipient: str, subject: str, text_body: str, html_body: str | None = None) -> None:
    server = current_app.config.get("MAIL_SERVER")
    port = current_app.config.get("MAIL_PORT", 587)
    username = current_app.config.get("MAIL_USERNAME")
    password = current_app.config.get("MAIL_PASSWORD")
    sender = current_app.config.get("MAIL_DEFAULT_SENDER") or username
    use_ssl = current_app.config.get("MAIL_USE_SSL", False)
    use_tls = current_app.config.get("MAIL_USE_TLS", True)
    timeout = current_app.config.get("MAIL_TIMEOUT_SECONDS", 20)

    if not server or not sender:
        raise RuntimeError("MAIL_SERVER and MAIL_DEFAULT_SENDER are required")
    if not recipient:
        raise RuntimeError("Email recipient is required")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient
    reply_to = current_app.config.get("BUSINESS_EMAIL")
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    smtp_class = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
    with smtp_class(server, port, timeout=timeout) as smtp:
        smtp.ehlo()
        if use_tls and not use_ssl:
            smtp.starttls()
            smtp.ehlo()
        if username:
            smtp.login(username, password or "")
        smtp.send_message(msg)


def _admin_url(path="/admin/") -> str:
    base = (current_app.config.get("PUBLIC_BASE_URL") or "").rstrip("/")
    return f"{base}{path}" if base else "the secure admin dashboard"


def _owner_body(lead):
    location = lead.project_location
    service = lead.service_request
    lines = [
        "A new Revived Windows and Doors service request has been submitted.",
        "",
        f"Reference: {lead.reference_number}",
        f"Classification: {lead.client_classification or 'Not classified'}",
        f"Priority: {lead.priority}",
        f"Duplicate status: {lead.duplicate_status or 'Unique'}",
        f"Duplicate reason: {lead.duplicate_reason or 'None'}",
        f"Service-area status: {lead.service_area_status or 'Not classified'}",
        f"Name: {lead.full_name}",
        f"Email: {lead.email}",
        f"Phone: {lead.phone}",
        f"Preferred contact: {lead.preferred_contact_method or 'No preference'} / "
        f"{lead.preferred_contact_day or 'No preference'} / {lead.preferred_contact_time or 'No preference'}",
    ]
    if service:
        lines.extend([
            "",
            "Project request:",
            f"Service: {service.service_type}",
            f"Category: {service.service_category}",
            f"Request type: {service.request_type or 'Not provided'}",
            f"Issue: {service.issue_type or 'Not provided'}",
            f"Timeline: {service.project_timeline or 'Not provided'}",
            f"Budget: {service.budget_range or 'Not provided'}",
        ])
    if location:
        lines.extend(["", "Project location:", f"City/State: {location.city}, {location.state}"])
    if lead.user_question:
        lines.extend(["", "Customer note or question:", lead.user_question])
    if lead.submitted_links:
        lines.extend(["", "Submitted links:", *lead.submitted_links])
    lines.extend(["", f"Open {_admin_url(f'/admin/leads/{lead.id}')} to review the full request."])
    return "\n".join(lines)


def _owner_html(lead):
    location = lead.project_location
    service = lead.service_request
    duplicate_banner = ""
    if lead.is_duplicate:
        duplicate_banner = (
            "<div style='margin:16px 0;padding:12px;border:1px solid #d6a44a;background:#fff7e6;border-radius:8px'>"
            "<strong>Possible duplicate lead</strong><br>"
            f"{escape(lead.duplicate_reason or 'Matching contact information was found.')}</div>"
        )
    admin_link = _admin_url(f"/admin/leads/{lead.id}")
    admin_button = (
        f"<p><a href='{escape(admin_link)}' style='display:inline-block;padding:11px 16px;background:#c7a96b;color:#111;"
        "text-decoration:none;border-radius:8px;font-weight:bold'>Open Lead in Admin</a></p>"
        if admin_link.startswith("http") else ""
    )
    return (
        "<div style='font-family:Arial,sans-serif;color:#222;line-height:1.55;max-width:680px'>"
        "<div style='background:#111;padding:18px;color:#fff;border-bottom:4px solid #c7a96b'>"
        "<strong>Revived Windows and Doors LLC</strong><br><span style='font-size:12px'>New website service request</span></div>"
        f"<h2 style='margin-bottom:4px'>{escape(lead.full_name)}</h2>"
        f"<p style='margin-top:0;color:#666'>Reference {escape(lead.reference_number)} · {escape(lead.priority)} priority</p>"
        f"{duplicate_banner}"
        "<table style='border-collapse:collapse;width:100%;font-size:14px'>"
        f"<tr><td style='padding:7px;border-bottom:1px solid #eee'><strong>Email</strong></td><td style='padding:7px;border-bottom:1px solid #eee'>{escape(lead.email)}</td></tr>"
        f"<tr><td style='padding:7px;border-bottom:1px solid #eee'><strong>Phone</strong></td><td style='padding:7px;border-bottom:1px solid #eee'>{escape(lead.phone)}</td></tr>"
        f"<tr><td style='padding:7px;border-bottom:1px solid #eee'><strong>Service</strong></td><td style='padding:7px;border-bottom:1px solid #eee'>{escape(service.service_type if service else lead.lead_type)}</td></tr>"
        f"<tr><td style='padding:7px;border-bottom:1px solid #eee'><strong>Location</strong></td><td style='padding:7px;border-bottom:1px solid #eee'>{escape(f'{location.city}, {location.state}' if location else 'Not provided')}</td></tr>"
        f"<tr><td style='padding:7px;border-bottom:1px solid #eee'><strong>Preferred contact</strong></td><td style='padding:7px;border-bottom:1px solid #eee'>{escape(lead.preferred_contact_method or 'No preference')} · {escape(lead.preferred_contact_day or 'No preference')} · {escape(lead.preferred_contact_time or 'No preference')}</td></tr>"
        "</table>"
        f"{admin_button}"
        "<p style='font-size:12px;color:#777'>This message was sent automatically by the Revived Service Assistant.</p></div>"
    )


def send_owner_notification(lead):
    owner_email = current_app.config.get("OWNER_EMAIL")
    location = lead.project_location
    city_state = f" - {location.city}, {location.state}" if location else ""
    prefix = "Possible Duplicate - " if lead.is_duplicate else ""
    subject = f"{prefix}New {lead.priority} Revived Lead - {lead.full_name}{city_state}"

    if not owner_email:
        _record_log(lead.id, "(unset)", subject, "failed", error="OWNER_EMAIL not configured", notification_type="lead_owner")
        return False

    try:
        _smtp_send(owner_email, subject, _owner_body(lead), _owner_html(lead))
        _record_log(lead.id, owner_email, subject, "sent", notification_type="lead_owner")
        return True
    except Exception as exc:  # noqa: BLE001
        _record_log(lead.id, owner_email, subject, "failed", error=str(exc), notification_type="lead_owner")
        return False


def send_user_confirmation(lead):
    service = lead.service_request
    location = lead.project_location
    subject = f"Revived received your service request - {lead.reference_number}"
    if not lead.email:
        _record_log(lead.id, "(unset)", subject, "failed", error="Email address is missing", notification_type="lead_customer")
        return False

    service_name = service.service_type if service else lead.lead_type.replace("_", " ").title()
    location_text = f"{location.city}, {location.state}" if location else "Not provided"
    text = (
        f"Hello {lead.full_name},\n\n"
        "Thank you for contacting Revived Windows and Doors LLC. Your service request has been received.\n\n"
        f"Reference: {lead.reference_number}\n"
        f"Service: {service_name}\n"
        f"Location: {location_text}\n"
        f"Preferred contact: {lead.preferred_contact_method or 'No preference'} / "
        f"{lead.preferred_contact_day or 'No preference'} / {lead.preferred_contact_time or 'No preference'}\n\n"
        "The team will review your project details and contact you regarding the next step. "
        "Submitting an urgent request does not guarantee an immediate arrival time.\n"
    )
    html = (
        "<div style='font-family:Arial,sans-serif;color:#222;line-height:1.6'>"
        "<div style='background:#111;padding:18px;color:#fff;border-bottom:4px solid #c7a96b'><strong>Revived Windows and Doors LLC</strong></div>"
        f"<p>Hello {escape(lead.full_name)},</p>"
        "<p>Thank you for contacting Revived Windows and Doors LLC. Your service request has been received.</p>"
        f"<p><strong>Reference:</strong> {escape(lead.reference_number)}<br>"
        f"<strong>Service:</strong> {escape(service_name)}<br>"
        f"<strong>Location:</strong> {escape(location_text)}</p>"
        "<p style='font-size:12px;color:#667085'>The team will review your project details and contact you regarding the next step. "
        "An urgent submission does not guarantee an immediate arrival time.</p></div>"
    )
    try:
        _smtp_send(lead.email, subject, text, html)
        _record_log(lead.id, lead.email, subject, "sent", notification_type="lead_customer")
        return True
    except Exception as exc:  # noqa: BLE001
        _record_log(lead.id, lead.email, subject, "failed", error=str(exc), notification_type="lead_customer")
        return False


def send_unanswered_question_notification(question) -> bool:
    """Email the owner as soon as the chatbot saves an unanswered question."""
    owner_email = current_app.config.get("OWNER_EMAIL")
    subject = "New Unanswered Chatbot Question"
    context = question.service_context or "General"
    text = (
        "The Revived Service Assistant received a question without an approved answer.\n\n"
        f"Question: {question.question}\n"
        f"Service context: {context}\n"
        f"Review: {_admin_url('/admin/unanswered-questions')}\n"
    )
    html = (
        "<div style='font-family:Arial,sans-serif;color:#222;line-height:1.55;max-width:650px'>"
        "<div style='background:#111;color:#fff;padding:18px;border-bottom:4px solid #c7a96b'><strong>Unanswered Chatbot Question</strong></div>"
        f"<p><strong>Question</strong><br>{escape(question.question)}</p>"
        f"<p><strong>Service context</strong><br>{escape(context)}</p>"
        f"<p><a href='{escape(_admin_url('/admin/unanswered-questions'))}' style='display:inline-block;padding:10px 14px;background:#c7a96b;color:#111;text-decoration:none;border-radius:8px;font-weight:bold'>Review Question</a></p>"
        "</div>"
    )
    if not owner_email:
        _record_log(None, "(unset)", subject, "failed", error="OWNER_EMAIL not configured", notification_type="unanswered_question")
        return False
    try:
        _smtp_send(owner_email, subject, text, html)
        _record_log(None, owner_email, subject, "sent", notification_type="unanswered_question")
        return True
    except Exception as exc:  # noqa: BLE001
        _record_log(None, owner_email, subject, "failed", error=str(exc), notification_type="unanswered_question")
        return False


def send_test_notification(recipient: str | None = None) -> bool:
    recipient = recipient or current_app.config.get("OWNER_EMAIL")
    subject = "Revived SMTP Test Successful"
    text = (
        "This is a test email from the Revived Service Assistant.\n\n"
        "SMTP is connected and owner notifications can be delivered."
    )
    html = (
        "<div style='font-family:Arial,sans-serif;color:#222;line-height:1.6'>"
        "<div style='background:#111;color:#fff;padding:18px;border-bottom:4px solid #c7a96b'><strong>Revived SMTP Test</strong></div>"
        "<p>SMTP is connected and owner notifications can be delivered.</p></div>"
    )
    if not recipient:
        _record_log(None, "(unset)", subject, "failed", error="Test recipient is missing", notification_type="smtp_test")
        return False
    try:
        _smtp_send(recipient, subject, text, html)
        _record_log(None, recipient, subject, "sent", notification_type="smtp_test")
        return True
    except Exception as exc:  # noqa: BLE001
        _record_log(None, recipient, subject, "failed", error=str(exc), notification_type="smtp_test")
        return False


def send_contact_verification_code(email: str, phone: str, code: str) -> dict:
    result = {"email_sent": False, "sms_sent": False, "errors": []}
    subject = "Your Revived verification code"
    body = (
        f"Your Revived Windows and Doors verification code is {code}. It expires in "
        f"{current_app.config.get('CONTACT_OTP_TTL_SECONDS', 600) // 60} minutes. Do not share this code."
    )

    if email:
        try:
            _smtp_send(email, subject, body)
            result["email_sent"] = True
        except Exception as exc:  # noqa: BLE001
            result["errors"].append(f"email: {exc}")

    webhook = current_app.config.get("SMS_WEBHOOK_URL")
    if phone and webhook:
        payload = json.dumps({"to": phone, "message": body}).encode("utf-8")
        req = urllib.request.Request(
            webhook,
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {current_app.config.get('SMS_WEBHOOK_TOKEN', '')}",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as response:
                result["sms_sent"] = 200 <= response.status < 300
        except Exception as exc:  # noqa: BLE001
            result["errors"].append(f"sms: {exc}")

    return result
