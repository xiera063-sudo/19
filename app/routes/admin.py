from __future__ import annotations

from datetime import date
from functools import wraps

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from app.extensions import db
from app.models import Booking

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _verify_admin_password(candidate: str) -> bool:
    """Verify admin password strictly against env var hash (or plaintext in non-prod only)."""
    if not candidate:
        return False

    pw_hash = current_app.config.get("ADMIN_PASSWORD_HASH", "")
    if pw_hash:
        return check_password_hash(pw_hash, candidate)

    plain = current_app.config.get("ADMIN_PASSWORD", "")
    if plain and not current_app.config.get("IS_PRODUCTION", False):
        import hmac

        return hmac.compare_digest(plain, candidate)

    return False


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            flash("請先登入管理後台。", "error")
            return redirect(url_for("admin.login"))
        return view(*args, **kwargs)

    return wrapped


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("is_admin"):
        return redirect(url_for("admin.dashboard"))

    configured = bool(
        current_app.config.get("ADMIN_PASSWORD_HASH")
        or (
            current_app.config.get("ADMIN_PASSWORD")
            and not current_app.config.get("IS_PRODUCTION", False)
        )
    )

    if request.method == "POST":
        password = request.form.get("password", "")
        if not configured:
            flash("尚未設定 ADMIN_PASSWORD_HASH 環境變數，請先完成設定。", "error")
            return render_template("admin/login.html", configured=configured), 503

        if _verify_admin_password(password):
            session.clear()
            session["is_admin"] = True
            flash("登入成功，歡迎回到管理後台。", "success")
            return redirect(url_for("admin.dashboard"))

        flash("管理員密碼錯誤，請再試一次。", "error")
        return render_template("admin/login.html", configured=configured), 401

    return render_template("admin/login.html", configured=configured)


@admin_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("您已安全登出後台。", "success")
    return redirect(url_for("admin.login"))


@admin_bp.route("/")
@login_required
def dashboard():
    status_filter = request.args.get("status", "").strip()
    date_filter = request.args.get("date", "").strip()
    q_text = request.args.get("q", "").strip()

    query = Booking.query
    if status_filter in Booking.STATUS_LABELS:
        query = query.filter(Booking.status == status_filter)
    else:
        status_filter = ""

    if date_filter:
        try:
            target = date.fromisoformat(date_filter)
            query = query.filter(Booking.preferred_date == target)
        except ValueError:
            date_filter = ""

    if q_text:
        like_term = f"%{q_text}%"
        query = query.filter(
            (Booking.booking_code.ilike(like_term))
            | (Booking.customer_name.ilike(like_term))
            | (Booking.customer_phone.ilike(like_term))
            | (Booking.district.ilike(like_term))
            | (Booking.city.ilike(like_term))
        )

    bookings = query.order_by(Booking.created_at.desc(), Booking.id.desc()).limit(200).all()

    all_counts = {
        "total": Booking.query.count(),
        "pending": Booking.query.filter_by(status=Booking.STATUS_PENDING).count(),
        "confirmed": Booking.query.filter_by(status=Booking.STATUS_CONFIRMED).count(),
        "completed": Booking.query.filter_by(status=Booking.STATUS_COMPLETED).count(),
        "cancelled": Booking.query.filter_by(status=Booking.STATUS_CANCELLED).count(),
        "today": Booking.query.filter_by(preferred_date=date.today()).count(),
    }

    return render_template(
        "admin/dashboard.html",
        bookings=bookings,
        counts=all_counts,
        status_labels=Booking.STATUS_LABELS,
        status_filter=status_filter,
        date_filter=date_filter,
        q_text=q_text,
    )


@admin_bp.route("/bookings/<int:booking_id>", methods=["GET", "POST"])
@login_required
def booking_detail(booking_id: int):
    booking = db.session.get(Booking, booking_id)
    if not booking:
        abort(404)

    if request.method == "POST":
        new_status = request.form.get("status", "").strip()
        admin_note = request.form.get("admin_note", "").strip()

        if new_status not in Booking.STATUS_LABELS:
            flash("無效的訂單狀態。", "error")
            return redirect(url_for("admin.booking_detail", booking_id=booking.id))

        if len(admin_note) > 1000:
            flash("內部備註不可超過 1000 字。", "error")
            return redirect(url_for("admin.booking_detail", booking_id=booking.id))

        booking.status = new_status
        booking.admin_note = admin_note or None
        db.session.commit()
        flash(f"訂單 {booking.booking_code} 已更新為「{booking.status_label}」。", "success")
        return redirect(url_for("admin.booking_detail", booking_id=booking.id))

    return render_template(
        "admin/booking_detail.html",
        booking=booking,
        status_labels=Booking.STATUS_LABELS,
    )
