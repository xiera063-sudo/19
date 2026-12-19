from __future__ import annotations

import logging
from flask import current_app

from app.models import Booking

logger = logging.getLogger(__name__)


def _format_booking_summary(booking: Booking) -> str:
    return (
        f"[新預約通知] {booking.booking_code}\n"
        f"方案：{booking.plan_name_snapshot}（{booking.size_label_snapshot}）\n"
        f"預約時間：{booking.preferred_date.isoformat()} {booking.time_slot_label}\n"
        f"地區：{booking.city}{booking.district}\n"
        f"預估金額：NT${booking.estimated_price:,}（約 {float(booking.estimated_hours):.1f} 小時）\n"
        f"聯絡人：{booking.customer_name} / {booking.customer_phone}"
    )


def send_email_notification(booking: Booking) -> None:
    """Placeholder hook for Resend / SMTP integration."""
    provider = current_app.config.get("EMAIL_PROVIDER", "noop")
    api_key = current_app.config.get("RESEND_API_KEY", "")
    notify_to = current_app.config.get("NOTIFY_EMAIL_TO", "")

    if provider == "noop" or not notify_to:
        logger.info("Email notifier disabled (provider=%s) for %s", provider, booking.booking_code)
        return

    if provider == "resend" and api_key:
        # TODO: Wire Resend HTTPS API call once RESEND_API_KEY & verified domain are ready.
        logger.info(
            "Email notification queued (Resend placeholder) to=%s booking=%s",
            notify_to,
            booking.booking_code,
        )
        return

    logger.info("Email notification skipped due to incomplete config for %s", booking.booking_code)


def send_line_notification(booking: Booking) -> None:
    """Placeholder hook for LINE Messaging API push notification."""
    token = current_app.config.get("LINE_CHANNEL_ACCESS_TOKEN", "")
    user_id = current_app.config.get("LINE_ADMIN_USER_ID", "")

    if not token or not user_id:
        logger.info("LINE notifier disabled for %s", booking.booking_code)
        return

    # TODO: POST https://api.line.me/v2/bot/message/push with Bearer token when activated.
    logger.info("LINE notification queued (placeholder) for %s", booking.booking_code)


def notify_new_booking(booking: Booking) -> None:
    """Non-blocking dispatcher: notification failures never fail booking persistence."""
    summary = _format_booking_summary(booking)
    logger.info("Booking created:\n%s", summary)

    for notifier in (send_email_notification, send_line_notification):
        try:
            notifier(booking)
        except Exception:  # pragma: no cover - defensive guard for external API hooks
            logger.exception("Notification hook failed for booking %s", booking.booking_code)
