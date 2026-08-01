from functools import wraps
from datetime import datetime, timezone, timedelta
import secrets
import re
import os

from flask import (
    Blueprint, render_template, request, redirect, url_for,
    session, flash, current_app, abort, send_file,
)
from app import db, limiter
from app.models.user import User
from app.models.lead import Lead, QUALIFICATION_LEVELS, DUPLICATE_STATUSES
from app.models.project import Project
from app.models.faq_item import FaqItem, FAQ_CATEGORIES
from app.models.service_area import ServiceArea
from app.models.unanswered_question import UnansweredQuestion
from app.models.email_log import EmailLog
from app.models.file import UploadedFile
from app.models.lead_note import LeadNote
from app.models.conversation import Conversation
from app.services import security
from app.services.audit import log_event
from app.services.notifications import (
    send_owner_notification, send_test_notification, smtp_configuration_summary,
)

admin_bp = Blueprint("admin", __name__, template_folder="../templates/admin")

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION = timedelta(minutes=15)


def csrf_token():
    token = session.get("admin_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["admin_csrf_token"] = token
    return token


@admin_bp.app_context_processor
def inject_admin_helpers():
    return {"csrf_token": csrf_token, "admin_current_user": current_user()}


@admin_bp.before_request
def protect_admin_posts():
    if request.method == "POST":
        submitted = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        expected = session.get("admin_csrf_token")
        if not expected or not submitted or not secrets.compare_digest(expected, submitted):
            abort(400, description="Invalid or expired security token.")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("admin.login"))
        user = User.query.get(session.get("user_id"))
        if not user or user.account_status == "disabled":
            session.clear()
            return redirect(url_for("admin.login"))
        return view(*args, **kwargs)
    return wrapped


def permission_required(action):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = User.query.get(session.get("user_id"))
            if not user or not user.has_permission(action):
                flash("You do not have permission to access that.", "error")
                return redirect(url_for("admin.dashboard"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


def current_user():
    uid = session.get("user_id")
    return User.query.get(uid) if uid else None


def _lead_query_for_user(user):
    if user and (user.has_permission("*") or user.has_permission("leads.edit")):
        return Lead.query
    if user and user.has_permission("leads.view_assigned"):
        return Lead.query.filter_by(assigned_user_id=user.id)
    return Lead.query.filter(Lead.id == "__no_access__")


def _can_view_lead(user, lead):
    if user and (user.has_permission("*") or user.has_permission("leads.edit")):
        return True
    return bool(user and user.has_permission("leads.view_assigned") and lead.assigned_user_id == user.id)


@admin_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def login():
    if request.method == "GET":
        return render_template("admin/login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    user = User.query.filter_by(email=email).first()

    # Constant-time-ish: always run verify_password even on missing user
    # by comparing against a dummy hash, to reduce user-enumeration timing signal.
    dummy_hash = "$argon2id$v=19$m=65536,t=3,p=4$AAAAAAAAAAAAAAAAAAAAAA$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    password_ok = security.verify_password(password, user.password_hash if user else dummy_hash)

    # --- Active lockout check (time-based, auto-expires) ---
    if user and user.locked_until and user.locked_until > datetime.utcnow():
        minutes_left = int((user.locked_until - datetime.utcnow()).total_seconds() // 60) + 1
        flash(f"This account is temporarily locked. Please try again in about {minutes_left} minute(s).", "error")
        log_event("login_failed", "Login attempt while account locked", user=user, resolved=False)
        return redirect(url_for("admin.login"))

    if not user or not password_ok:
        if user:
            user.failed_login_count = (user.failed_login_count or 0) + 1
            if user.failed_login_count >= MAX_FAILED_ATTEMPTS:
                user.locked_until = datetime.utcnow() + LOCKOUT_DURATION
                user.account_status = "locked"
                log_event("account_locked",
                           f"Locked after {user.failed_login_count} failed attempts", user=user, resolved=False)
            db.session.commit()
            log_event("login_failed", "Incorrect password", user=user, resolved=False)
        flash("Invalid email or password.", "error")
        return redirect(url_for("admin.login"))

    if user.account_status == "disabled":
        flash("This account has been disabled. Contact the owner for access.", "error")
        return redirect(url_for("admin.login"))

    # --- Success: reset lockout state, rotate session ---
    session.clear()
    session.permanent = True
    session["user_id"] = user.id

    user.last_login_at = datetime.now(timezone.utc)
    user.last_login_ip = request.remote_addr
    user.failed_login_count = 0
    user.locked_until = None
    if user.account_status == "locked":
        user.account_status = "active"
    db.session.commit()

    log_event("login_success", None, user=user)

    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/logout")
def logout():
    user = current_user()
    if user:
        log_event("logout", None, user=user)
    session.clear()
    return redirect(url_for("admin.login"))


@admin_bp.route("/")
@login_required
def dashboard():
    admin_user = User.query.get(session["user_id"])
    visible_leads = _lead_query_for_user(admin_user)

    total_leads = visible_leads.count()
    new_leads = visible_leads.filter_by(status="New").count()
    urgent_leads = visible_leads.filter_by(priority="Urgent").count()
    window_leads = visible_leads.filter(Lead.lead_type.like("window_%")).count()
    door_leads = visible_leads.filter(Lead.lead_type.like("door_%")).count()

    cards = {
        "total_leads": total_leads,
        "new_leads": new_leads,
        "urgent_leads": urgent_leads,
        "window_leads": window_leads,
        "door_leads": door_leads,
        "duplicate_leads": visible_leads.filter(Lead.duplicate_status.in_(["Flagged", "Confirmed"])).count(),
        "active_conversations": Conversation.query.filter_by(status="active").count(),
        "unanswered_questions": UnansweredQuestion.query.filter(UnansweredQuestion.review_status != "Resolved").count(),
        "pending_files": UploadedFile.query.filter(UploadedFile.scan_status.in_(["pending", "error"])).count(),
        "failed_emails": EmailLog.query.filter_by(delivery_status="failed").count(),
        "sent_emails": EmailLog.query.filter_by(delivery_status="sent").count(),
    }
    recent_leads = visible_leads.order_by(Lead.created_at.desc()).limit(8).all()
    recent_questions = UnansweredQuestion.query.filter(
        UnansweredQuestion.review_status != "Resolved"
    ).order_by(UnansweredQuestion.created_at.desc()).limit(5).all()
    recent_email_failures = EmailLog.query.filter_by(delivery_status="failed").order_by(EmailLog.created_at.desc()).limit(5).all()
    return render_template(
        "admin/dashboard.html", cards=cards,
        can_manage_content=bool(admin_user.has_permission("faq.manage") or admin_user.has_permission("projects.manage")),
        recent_leads=recent_leads,
        recent_questions=recent_questions,
        recent_email_failures=recent_email_failures,
        smtp=smtp_configuration_summary(),
    )


@admin_bp.route("/leads")
@login_required
def leads_list():
    status = request.args.get("status", "").strip()
    lead_type = request.args.get("lead_type", "").strip()
    duplicate = request.args.get("duplicate", "").strip()

    query = _lead_query_for_user(current_user())
    if status:
        query = query.filter_by(status=status)
    if lead_type:
        query = query.filter_by(lead_type=lead_type)
    if duplicate == "flagged":
        query = query.filter(Lead.duplicate_status == "Flagged")
    elif duplicate == "confirmed":
        query = query.filter(Lead.duplicate_status == "Confirmed")
    elif duplicate == "all":
        query = query.filter(Lead.duplicate_status.in_(["Flagged", "Confirmed"]))

    leads = query.order_by(Lead.created_at.desc()).limit(300).all()
    return render_template(
        "admin/leads_list.html", leads=leads, status=status, lead_type=lead_type, duplicate=duplicate,
        status_options=QUALIFICATION_LEVELS,
    )


@admin_bp.route("/leads/<lead_id>")
@login_required
def lead_detail(lead_id):
    lead = Lead.query.get_or_404(lead_id)
    if not _can_view_lead(current_user(), lead):
        abort(403)
    assignable_users = User.query.filter_by(account_status="active").order_by(User.name.asc()).all()
    conversation = Conversation.query.filter_by(session_id=lead.session_id).first() if lead.session_id else None
    email_logs = EmailLog.query.filter_by(lead_id=lead.id).order_by(EmailLog.created_at.desc()).limit(25).all()
    return render_template(
        "admin/lead_detail.html",
        lead=lead,
        conversation=conversation,
        admin_user=current_user(),
        assignable_users=assignable_users,
        status_options=QUALIFICATION_LEVELS,
        priority_options=["Low", "Normal", "High", "Urgent"],
        duplicate_status_options=DUPLICATE_STATUSES,
        email_logs=email_logs,
    )


@admin_bp.route("/leads/<lead_id>/update", methods=["POST"])
@login_required
@permission_required("leads.edit")
def update_lead(lead_id):
    lead = Lead.query.get_or_404(lead_id)
    status = request.form.get("status", "").strip()
    qualification_level = request.form.get("qualification_level", "").strip()
    priority = request.form.get("priority", "").strip()
    assigned_user_id = request.form.get("assigned_user_id", "").strip() or None

    if status not in QUALIFICATION_LEVELS:
        flash("Select a valid lead status.", "error")
        return redirect(url_for("admin.lead_detail", lead_id=lead.id))
    if qualification_level not in QUALIFICATION_LEVELS:
        flash("Select a valid qualification level.", "error")
        return redirect(url_for("admin.lead_detail", lead_id=lead.id))
    if priority not in {"Low", "Normal", "High", "Urgent"}:
        flash("Select a valid priority.", "error")
        return redirect(url_for("admin.lead_detail", lead_id=lead.id))
    if assigned_user_id and not User.query.filter_by(id=assigned_user_id, account_status="active").first():
        flash("Select an active team member.", "error")
        return redirect(url_for("admin.lead_detail", lead_id=lead.id))

    before = f"status={lead.status}, qualification={lead.qualification_level}, priority={lead.priority}, assigned={lead.assigned_user_id}"
    lead.status = status
    lead.qualification_level = qualification_level
    lead.priority = priority
    lead.assigned_user_id = assigned_user_id
    db.session.commit()
    log_event(
        "lead_updated",
        f"{lead.reference_number}: {before} -> status={status}, qualification={qualification_level}, priority={priority}, assigned={assigned_user_id}",
        user=current_user(),
    )
    flash("Service request updated.", "success")
    return redirect(url_for("admin.lead_detail", lead_id=lead.id))


@admin_bp.route("/leads/<lead_id>/notes", methods=["POST"])
@login_required
def add_lead_note(lead_id):
    user = current_user()
    if not user or not (user.has_permission("leads.edit") or user.has_permission("notes.add")):
        flash("You do not have permission to add notes.", "error")
        return redirect(url_for("admin.lead_detail", lead_id=lead_id))

    lead = Lead.query.get_or_404(lead_id)
    if not _can_view_lead(user, lead):
        abort(403)
    content = request.form.get("content", "").strip()
    if len(content) < 2:
        flash("Enter a useful internal note.", "error")
        return redirect(url_for("admin.lead_detail", lead_id=lead.id))
    if len(content) > 4000:
        flash("Internal notes are limited to 4,000 characters.", "error")
        return redirect(url_for("admin.lead_detail", lead_id=lead.id))

    note = LeadNote(
        lead_id=lead.id,
        user_id=user.id,
        author_name=user.name or user.email,
        content=content,
    )
    db.session.add(note)
    db.session.commit()
    log_event("lead_note_added", f"Note added to {lead.reference_number}", user=user)
    flash("Internal note added.", "success")
    return redirect(url_for("admin.lead_detail", lead_id=lead.id))


@admin_bp.route("/leads/<lead_id>/duplicate-review", methods=["POST"])
@login_required
@permission_required("leads.edit")
def review_duplicate_lead(lead_id):
    lead = Lead.query.get_or_404(lead_id)
    action = request.form.get("action", "").strip()
    if action == "confirm":
        lead.duplicate_status = "Confirmed"
        message = "Duplicate flag confirmed."
    elif action == "clear":
        lead.duplicate_status = "Cleared"
        lead.duplicate_reason = (lead.duplicate_reason or "") + " | Cleared by admin"
        message = "Lead marked as not a duplicate."
    elif action == "flag":
        lead.duplicate_status = "Flagged"
        message = "Lead flagged for duplicate review."
    else:
        flash("Choose a valid duplicate-review action.", "error")
        return redirect(url_for("admin.lead_detail", lead_id=lead.id))
    db.session.commit()
    log_event("duplicate_lead_reviewed", f"{lead.reference_number}: {lead.duplicate_status}", user=current_user())
    flash(message, "success")
    return redirect(url_for("admin.lead_detail", lead_id=lead.id))


@admin_bp.route("/leads/<lead_id>/resend-owner-email", methods=["POST"])
@login_required
@permission_required("leads.edit")
def resend_owner_email(lead_id):
    lead = Lead.query.get_or_404(lead_id)
    if send_owner_notification(lead):
        flash("Owner notification sent successfully.", "success")
    else:
        flash("Owner email could not be sent. Review Email Notifications for the SMTP error.", "error")
    return redirect(url_for("admin.lead_detail", lead_id=lead.id))


@admin_bp.route("/email-notifications")
@login_required
def email_notifications():
    user = current_user()
    if not user or not (user.has_permission("*") or user.has_permission("leads.edit")):
        abort(403)
    status = request.args.get("status", "").strip()
    query = EmailLog.query
    if status in {"sent", "failed", "pending"}:
        query = query.filter_by(delivery_status=status)
    logs = query.order_by(EmailLog.created_at.desc()).limit(300).all()
    counts = {
        "sent": EmailLog.query.filter_by(delivery_status="sent").count(),
        "failed": EmailLog.query.filter_by(delivery_status="failed").count(),
        "pending": EmailLog.query.filter_by(delivery_status="pending").count(),
    }
    return render_template(
        "admin/email_notifications.html", logs=logs, counts=counts, smtp=smtp_configuration_summary(), status=status,
    )


@admin_bp.route("/email-notifications/test", methods=["POST"])
@login_required
def test_email_notification():
    user = current_user()
    if not user or not (user.has_permission("*") or user.has_permission("leads.edit")):
        abort(403)
    recipient = request.form.get("recipient", "").strip() or current_app.config.get("OWNER_EMAIL")
    if send_test_notification(recipient):
        flash(f"SMTP test email sent to {recipient}.", "success")
    else:
        flash("SMTP test failed. The error is recorded below.", "error")
    return redirect(url_for("admin.email_notifications"))


@admin_bp.route("/files/<file_id>/scan", methods=["POST"])
@login_required
@permission_required("leads.edit")
def scan_file(file_id):
    from app.services import file_security

    uploaded = UploadedFile.query.get_or_404(file_id)
    if not uploaded.lead_id:
        abort(404)
    lead = Lead.query.get_or_404(uploaded.lead_id)
    if not _can_view_lead(current_user(), lead):
        abort(403)
    status = file_security.run_malware_scan(
        uploaded.storage_path,
        current_app.config.get("CLAMSCAN_PATH", ""),
        current_app.config.get("CLAMSCAN_TIMEOUT_SECONDS", 45),
    )
    uploaded.scan_status = status
    uploaded.scanned_at = datetime.now(timezone.utc)
    db.session.commit()
    log_event("file_scanned", f"{uploaded.original_filename}: {status}", user=current_user())
    if status == "clean":
        flash("File scan completed and the file is now available for download.", "success")
    elif status == "infected":
        flash("The scanner flagged this file. It remains locked.", "error")
    elif status == "pending":
        flash("No malware scanner is configured. The file remains locked.", "error")
    else:
        flash("The malware scan could not be completed. The file remains locked.", "error")
    return redirect(url_for("admin.lead_detail", lead_id=lead.id))


@admin_bp.route("/files/<file_id>/download")
@login_required
def download_file(file_id):
    user = current_user()
    uploaded = UploadedFile.query.get_or_404(file_id)
    if not uploaded.lead_id:
        abort(404)
    lead = Lead.query.get_or_404(uploaded.lead_id)
    if not _can_view_lead(user, lead):
        abort(403)
    if uploaded.scan_status != "clean":
        flash("This file is locked until malware scanning reports it as clean.", "error")
        return redirect(url_for("admin.lead_detail", lead_id=uploaded.lead_id))

    upload_root = os.path.realpath(current_app.config["UPLOAD_FOLDER"])
    storage_path = os.path.realpath(uploaded.storage_path)
    try:
        inside_root = os.path.commonpath([upload_root, storage_path]) == upload_root
    except ValueError:
        inside_root = False
    if not inside_root or not os.path.isfile(storage_path):
        abort(404)

    log_event("file_downloaded", f"Downloaded {uploaded.original_filename}", user=user)
    return send_file(
        storage_path,
        as_attachment=True,
        download_name=uploaded.original_filename,
        max_age=0,
    )


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------

@admin_bp.route("/security")
@login_required
@permission_required("*")
def security_centre():
    from app.models.audit_log import AuditLog

    recent_events = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(50).all()
    failed_logins_24h = AuditLog.query.filter(
        AuditLog.event_type == "login_failed"
    ).order_by(AuditLog.created_at.desc()).limit(20).all()
    locked_accounts = User.query.filter(User.account_status == "locked").all()
    all_users = User.query.all()

    unresolved = AuditLog.query.filter_by(resolved=False).order_by(AuditLog.created_at.desc()).limit(20).all()

    return render_template(
        "admin/security_centre.html",
        recent_events=recent_events,
        failed_logins=failed_logins_24h,
        locked_accounts=locked_accounts,
        total_users=len(all_users),
        unresolved=unresolved,
    )


@admin_bp.route("/security/unlock/<user_id>", methods=["POST"])
@login_required
@permission_required("*")
def unlock_account(user_id):
    target = User.query.get_or_404(user_id)
    target.account_status = "active"
    target.locked_until = None
    target.failed_login_count = 0
    db.session.commit()
    log_event("account_unlocked", f"Unlocked by {current_user().email}", user=target)
    flash(f"{target.email} has been unlocked.", "success")
    return redirect(url_for("admin.security_centre"))


@admin_bp.route("/security/resolve/<event_id>", methods=["POST"])
@login_required
@permission_required("*")
def resolve_event(event_id):
    from app.models.audit_log import AuditLog
    event = AuditLog.query.get_or_404(event_id)
    event.resolved = True
    db.session.commit()
    return redirect(url_for("admin.security_centre"))



@admin_bp.route("/account-settings", methods=["GET", "POST"])
@login_required
def account_settings():
    user = current_user()

    if request.method == "GET":
        return render_template("admin/account_settings.html", user=user)

    action = request.form.get("action", "").strip()
    current_password = request.form.get("current_password", "")
    if not security.verify_password(current_password, user.password_hash):
        flash("Your current password is incorrect.", "error")
        return redirect(url_for("admin.account_settings"))


    if action == "change_email":
        new_email = request.form.get("new_email", "").strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", new_email):
            flash("Enter a valid email address.", "error")
            return redirect(url_for("admin.account_settings"))
        duplicate = User.query.filter(User.email == new_email, User.id != user.id).first()
        if duplicate:
            flash("That email address is already assigned to another administrator.", "error")
            return redirect(url_for("admin.account_settings"))
        old_email = user.email
        user.email = new_email
        db.session.commit()
        log_event("admin_email_changed", f"Changed from {old_email} to {new_email}", user=user)
        flash("Administrator email updated successfully.", "success")
        return redirect(url_for("admin.account_settings"))

    if action == "change_password":
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")
        if new_password != confirm_password:
            flash("The new passwords do not match.", "error")
            return redirect(url_for("admin.account_settings"))
        valid, message = security.validate_password_policy(new_password)
        if not valid:
            flash(message, "error")
            return redirect(url_for("admin.account_settings"))
        if security.verify_password(new_password, user.password_hash):
            flash("Choose a new password that is different from the current password.", "error")
            return redirect(url_for("admin.account_settings"))
        user.password_hash = security.hash_password(new_password)
        user.failed_login_count = 0
        user.locked_until = None
        db.session.commit()
        log_event("admin_password_changed", "Password changed from Account Settings", user=user)
        session.clear()
        flash("Password updated successfully. Sign in again with your new password.", "success")
        return redirect(url_for("admin.login"))

    flash("Select an account setting to update.", "error")
    return redirect(url_for("admin.account_settings"))


@admin_bp.route("/users")
@login_required
@permission_required("*")
def users_list():
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin/users_list.html", users=users)


# ---------------------------------------------------------------------------
# Content and service-area management
# ---------------------------------------------------------------------------


def _slugify(value: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", (value or "").strip().lower()).strip("-")
    return value[:220]


def _nonnegative_int(value, default=0):
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


@admin_bp.route("/conversations")
@login_required
@permission_required("conversations.view")
def conversations_list():
    conversations = Conversation.query.order_by(Conversation.updated_at.desc()).limit(200).all()
    return render_template("admin/conversations_list.html", conversations=conversations)


@admin_bp.route("/faqs")
@login_required
@permission_required("faq.manage")
def faqs_list():
    category = request.args.get("category", "").strip()
    query = FaqItem.query
    if category in FAQ_CATEGORIES:
        query = query.filter_by(category=category)
    faqs = query.order_by(FaqItem.category.asc(), FaqItem.display_order.asc(), FaqItem.question.asc()).all()
    return render_template("admin/faqs_list.html", faqs=faqs, categories=FAQ_CATEGORIES, selected_category=category)


@admin_bp.route("/faqs/new", methods=["GET", "POST"])
@login_required
@permission_required("faq.manage")
def faq_create():
    if request.method == "GET":
        return render_template("admin/faq_form.html", faq=None, categories=FAQ_CATEGORIES)
    category = request.form.get("category", "").strip()
    question = request.form.get("question", "").strip()
    answer = request.form.get("answer", "").strip()
    if category not in FAQ_CATEGORIES or len(question) < 8 or len(answer) < 12:
        flash("Choose a category and enter a complete question and approved answer.", "error")
        return redirect(url_for("admin.faq_create"))
    faq = FaqItem(
        category=category,
        question=question[:255],
        answer=answer,
        service_context=request.form.get("service_context", "").strip()[:100] or None,
        keywords=[item.strip() for item in request.form.get("keywords", "").split(",") if item.strip()][:30],
        display_order=_nonnegative_int(request.form.get("display_order")),
        is_active=bool(request.form.get("is_active")),
    )
    db.session.add(faq)
    db.session.commit()
    log_event("faq_created", f"Created FAQ: {faq.question}", user=current_user())
    flash("FAQ created.", "success")
    return redirect(url_for("admin.faqs_list", category=category))


@admin_bp.route("/faqs/<faq_id>/edit", methods=["GET", "POST"])
@login_required
@permission_required("faq.manage")
def faq_edit(faq_id):
    faq = FaqItem.query.get_or_404(faq_id)
    if request.method == "GET":
        return render_template("admin/faq_form.html", faq=faq, categories=FAQ_CATEGORIES)
    category = request.form.get("category", "").strip()
    question = request.form.get("question", "").strip()
    answer = request.form.get("answer", "").strip()
    if category not in FAQ_CATEGORIES or len(question) < 8 or len(answer) < 12:
        flash("Choose a category and enter a complete question and approved answer.", "error")
        return redirect(url_for("admin.faq_edit", faq_id=faq.id))
    faq.category = category
    faq.question = question[:255]
    faq.answer = answer
    faq.service_context = request.form.get("service_context", "").strip()[:100] or None
    faq.keywords = [item.strip() for item in request.form.get("keywords", "").split(",") if item.strip()][:30]
    faq.display_order = _nonnegative_int(request.form.get("display_order"))
    faq.is_active = bool(request.form.get("is_active"))
    db.session.commit()
    log_event("faq_updated", f"Updated FAQ: {faq.question}", user=current_user())
    flash("FAQ updated.", "success")
    return redirect(url_for("admin.faqs_list", category=category))


@admin_bp.route("/faqs/<faq_id>/toggle", methods=["POST"])
@login_required
@permission_required("faq.manage")
def faq_toggle(faq_id):
    faq = FaqItem.query.get_or_404(faq_id)
    faq.is_active = not faq.is_active
    db.session.commit()
    log_event("faq_status_changed", f"FAQ active={faq.is_active}: {faq.question}", user=current_user())
    flash("FAQ status updated.", "success")
    return redirect(url_for("admin.faqs_list"))


@admin_bp.route("/unanswered-questions")
@login_required
@permission_required("faq.manage")
def unanswered_questions_list():
    questions = UnansweredQuestion.query.order_by(UnansweredQuestion.created_at.desc()).limit(300).all()
    return render_template("admin/unanswered_questions.html", questions=questions, categories=FAQ_CATEGORIES)


@admin_bp.route("/unanswered-questions/<question_id>/resolve", methods=["POST"])
@login_required
@permission_required("faq.manage")
def unanswered_question_resolve(question_id):
    item = UnansweredQuestion.query.get_or_404(question_id)
    answer = request.form.get("approved_answer", "").strip()
    if len(answer) < 12:
        flash("Enter a useful approved answer before resolving the question.", "error")
        return redirect(url_for("admin.unanswered_questions_list"))
    item.approved_answer = answer
    item.review_status = "Resolved"
    if request.form.get("create_faq"):
        category = request.form.get("category", "").strip()
        if category not in FAQ_CATEGORIES:
            flash("Choose an FAQ category before publishing this answer.", "error")
            return redirect(url_for("admin.unanswered_questions_list"))
        existing = FaqItem.query.filter_by(question=item.question).first()
        if not existing:
            db.session.add(FaqItem(category=category, question=item.question[:255], answer=answer, is_active=True))
    db.session.commit()
    log_event("unanswered_question_resolved", f"Resolved question {item.id}", user=current_user())
    flash("Question resolved and saved.", "success")
    return redirect(url_for("admin.unanswered_questions_list"))


@admin_bp.route("/service-areas")
@login_required
@permission_required("locations.manage")
def service_areas_list():
    areas = ServiceArea.query.order_by(ServiceArea.display_order.asc(), ServiceArea.city.asc()).all()
    return render_template("admin/service_areas_list.html", areas=areas)


@admin_bp.route("/service-areas/new", methods=["GET", "POST"])
@login_required
@permission_required("locations.manage")
def service_area_create():
    if request.method == "GET":
        return render_template("admin/service_area_form.html", area=None)
    city = request.form.get("city", "").strip()
    state = request.form.get("state", "GA").strip().upper()
    if len(city) < 2 or not re.fullmatch(r"[A-Za-z .'-]+", city) or not re.fullmatch(r"[A-Z]{2}", state):
        flash("Enter a valid city and two-letter state code.", "error")
        return redirect(url_for("admin.service_area_create"))
    if ServiceArea.query.filter_by(city=city, state=state).first():
        flash("That service area already exists.", "error")
        return redirect(url_for("admin.service_areas_list"))
    area = ServiceArea(city=city, state=state)
    _update_service_area_from_form(area)
    db.session.add(area)
    db.session.commit()
    log_event("service_area_created", f"Created {city}, {state}", user=current_user())
    flash("Service area created.", "success")
    return redirect(url_for("admin.service_areas_list"))


def _update_service_area_from_form(area):
    area.city = request.form.get("city", area.city or "").strip().title()
    area.state = request.form.get("state", area.state or "GA").strip().upper()
    area.county = request.form.get("county", "").strip()[:100] or None
    area.service_tier = request.form.get("service_tier", "Primary").strip()
    if area.service_tier not in {"Primary", "Extended", "Review Required", "Outside"}:
        area.service_tier = "Review Required"
    area.zip_codes = [item.strip() for item in request.form.get("zip_codes", "").split(",") if re.fullmatch(r"\d{5}", item.strip())][:100]
    area.supported_services = [item.strip() for item in request.form.get("supported_services", "").split(",") if item.strip()][:30]
    area.description = request.form.get("description", "").strip() or None
    area.display_order = _nonnegative_int(request.form.get("display_order"))
    area.is_active = bool(request.form.get("is_active"))


@admin_bp.route("/service-areas/<area_id>/edit", methods=["GET", "POST"])
@login_required
@permission_required("locations.manage")
def service_area_edit(area_id):
    area = ServiceArea.query.get_or_404(area_id)
    if request.method == "GET":
        return render_template("admin/service_area_form.html", area=area)
    city = request.form.get("city", "").strip()
    state = request.form.get("state", "GA").strip().upper()
    if len(city) < 2 or not re.fullmatch(r"[A-Za-z .'-]+", city) or not re.fullmatch(r"[A-Z]{2}", state):
        flash("Enter a valid city and two-letter state code.", "error")
        return redirect(url_for("admin.service_area_edit", area_id=area.id))
    duplicate = ServiceArea.query.filter(
        db.func.lower(ServiceArea.city) == city.lower(),
        ServiceArea.state == state,
        ServiceArea.id != area.id,
    ).first()
    if duplicate:
        flash("That service area already exists.", "error")
        return redirect(url_for("admin.service_area_edit", area_id=area.id))
    _update_service_area_from_form(area)
    db.session.commit()
    log_event("service_area_updated", f"Updated {area.city}, {area.state}", user=current_user())
    flash("Service area updated.", "success")
    return redirect(url_for("admin.service_areas_list"))


@admin_bp.route("/service-areas/<area_id>/toggle", methods=["POST"])
@login_required
@permission_required("locations.manage")
def service_area_toggle(area_id):
    area = ServiceArea.query.get_or_404(area_id)
    area.is_active = not area.is_active
    db.session.commit()
    flash("Service area status updated.", "success")
    return redirect(url_for("admin.service_areas_list"))


@admin_bp.route("/projects")
@login_required
@permission_required("projects.manage")
def projects_list():
    projects = Project.query.order_by(Project.featured.desc(), Project.updated_at.desc()).all()
    return render_template("admin/projects_list.html", projects=projects)


@admin_bp.route("/projects/new", methods=["GET", "POST"])
@login_required
@permission_required("projects.manage")
def project_create():
    if request.method == "GET":
        return render_template("admin/project_form.html", project=None)
    title = request.form.get("title", "").strip()
    slug = _slugify(request.form.get("slug") or title)
    if len(title) < 4 or not slug:
        flash("Enter a project title.", "error")
        return redirect(url_for("admin.project_create"))
    if Project.query.filter_by(slug=slug).first():
        flash("That project slug is already in use.", "error")
        return redirect(url_for("admin.project_create"))
    project = Project(title=title[:200], slug=slug)
    _update_project_from_form(project)
    db.session.add(project)
    db.session.commit()
    log_event("project_created", f"Created project: {project.title}", user=current_user())
    flash("Recent project created.", "success")
    return redirect(url_for("admin.projects_list"))


def _update_project_from_form(project):
    project.title = request.form.get("title", project.title or "").strip()[:200]
    requested_slug = _slugify(request.form.get("slug") or project.title)
    if requested_slug:
        project.slug = requested_slug
    project.project_category = request.form.get("project_category", "").strip()[:60] or None
    project.property_type = request.form.get("property_type", "").strip()[:50] or None
    project.public_location = request.form.get("public_location", "").strip()[:150] or None
    project.state = request.form.get("state", "GA").strip().upper()[:2] or "GA"
    project.description = request.form.get("description", "").strip() or None
    project.status = request.form.get("status", "Draft").strip()
    if project.status not in {"Draft", "Published", "Completed", "Archived"}:
        project.status = "Draft"
    project.featured = bool(request.form.get("featured"))
    project.image_paths = [item.strip() for item in request.form.get("image_paths", "").splitlines() if item.strip()][:12]


@admin_bp.route("/projects/<project_id>/edit", methods=["GET", "POST"])
@login_required
@permission_required("projects.manage")
def project_edit(project_id):
    project = Project.query.get_or_404(project_id)
    if request.method == "GET":
        return render_template("admin/project_form.html", project=project)
    old_slug = project.slug
    _update_project_from_form(project)
    duplicate = Project.query.filter(Project.slug == project.slug, Project.id != project.id).first()
    if duplicate:
        project.slug = old_slug
        flash("That project slug is already in use.", "error")
        return redirect(url_for("admin.project_edit", project_id=project.id))
    db.session.commit()
    log_event("project_updated", f"Updated project: {project.title}", user=current_user())
    flash("Recent project updated.", "success")
    return redirect(url_for("admin.projects_list"))


@admin_bp.route("/projects/<project_id>/toggle", methods=["POST"])
@login_required
@permission_required("projects.manage")
def project_toggle(project_id):
    project = Project.query.get_or_404(project_id)
    project.status = "Draft" if project.status in {"Published", "Completed"} else "Published"
    db.session.commit()
    flash("Project publication status updated.", "success")
    return redirect(url_for("admin.projects_list"))
