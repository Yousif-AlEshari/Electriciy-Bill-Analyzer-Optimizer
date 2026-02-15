"""
Twilio WhatsApp integration for sending bill analysis results.
Uses Django settings: TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN,
TWILIO_WHATSAPP_NUMBER (from), TWILIO_WHATSAPP_TO (recipient).
"""

from __future__ import annotations

import logging
import os
import requests
import tempfile
from typing import List, Tuple, Optional
from django.conf import settings

logger = logging.getLogger(__name__)

try:
    from twilio.rest import Client
    from twilio.base.exceptions import TwilioRestException
    _TWILIO_AVAILABLE = True
except ImportError:
    Client = None
    TwilioRestException = None
    _TWILIO_AVAILABLE = False


def get_twilio_client():
    """Create Twilio client using settings."""
    sid = settings.TWILIO_ACCOUNT_SID
    token = settings.TWILIO_AUTH_TOKEN
    if not sid or not token:
        raise ValueError("TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN must be set in settings/.env")
    return Client(sid, token)


def send_whatsapp_messages(to: str, messages: List[dict]) -> List[str]:
    """
    Send WhatsApp messages via Twilio for bill analysis results.
    
    Args:
        to: Recipient phone number (WhatsApp format or plain)
        messages: List of dicts with {"text": str, "image": str | None}
        
    Returns:
        List of Twilio message SIDs
    """
    if not _TWILIO_AVAILABLE:
        raise RuntimeError("twilio not installed. Run: pip install twilio")

    client = get_twilio_client()
    from_ = settings.TWILIO_WHATSAPP_NUMBER
    if not from_:
        raise ValueError("TWILIO_WHATSAPP_NUMBER must be set in settings/.env")
    if not from_.startswith("whatsapp:"):
        from_ = f"whatsapp:{from_}"
    if not to.startswith("whatsapp:"):
        to = f"whatsapp:{to}"

    sids = []
    try:
        for msg in messages:
            body = msg.get("text") or ""
            image = msg.get("image")
            media_urls = [image] if image else None
            resp = client.messages.create(
                body=body,
                from_=from_,
                to=to,
                media_url=media_urls,
            )
            sids.append(resp.sid)
        return sids
    except TwilioRestException as e:
        if e.code == 63007:
            raise RuntimeError(
                "Twilio error 63007: Invalid WhatsApp 'From' number. "
                "Use the WhatsApp Sandbox number (e.g. +14155238886) from "
                "Twilio Console → Messaging → Try it out → Send a WhatsApp message, "
                "or an approved WhatsApp Sender. Set it as TWILIO_WHATSAPP_NUMBER."
            ) from e
        raise


def _validate_twilio_request(request):
    """Validate Twilio request signature (optional, can disable for testing)."""
    import os

    if os.getenv("DISABLE_TWILIO_VALIDATION", "false").lower() == "true":
        return True
    try:
        from twilio.request_validator import RequestValidator
        from django.conf import settings

        validator = RequestValidator(settings.TWILIO_AUTH_TOKEN)
        signature = request.META.get("HTTP_X_TWILIO_SIGNATURE", "")
        form_data = dict(request.POST.items())

        # Build full URL using request path (avoids reverse lookup issues)
        scheme = request.META.get("HTTP_X_FORWARDED_PROTO", request.scheme)
        host = request.META.get("HTTP_X_FORWARDED_HOST", request.get_host())
        url = f"{scheme}://{host}{request.path}"

        return validator.validate(url, form_data, signature)
    except Exception as e:
        logger.warning(f"Error validating Twilio signature: {e}")
        return False


def download_media_from_twilio(media_url: str) -> Optional[bytes]:
    """
    Download media from Twilio media URL.
    
    Args:
        media_url: The Twilio media URL
        
    Returns:
        Binary content of the media file
    """
    try:
        # Twilio requires authentication for media download
        sid = getattr(settings, 'TWILIO_ACCOUNT_SID', '')
        token = getattr(settings, 'TWILIO_AUTH_TOKEN', '')
        
        response = requests.get(media_url, auth=(sid, token), timeout=30)
        response.raise_for_status()
        return response.content
    except Exception as e:
        logger.error(f"Error downloading media from Twilio: {e}")
        return None


def process_incoming_bill_image(request) -> Optional[str]:
    """
    Process incoming image message from Twilio WhatsApp.
    Downloads the image and returns file path or URL.
    
    Args:
        request: Django request object from Twilio webhook
        
    Returns:
        Path/URL to the downloaded image, or None if processing failed
    """
    try:
        num_media = int(request.POST.get("NumMedia", 0))
        if num_media == 0:
            logger.warning("No media found in request")
            return None
        
        # Get the media URL
        media_url = request.POST.get("MediaUrl0")
        if not media_url:
            logger.warning("MediaUrl0 not found in request")
            return None
        
        logger.info(f"Processing image from WhatsApp: {media_url}")
        
        # For simplicity, return the media URL directly
        # In production, you might want to download and store locally
        return media_url
        
    except Exception as e:
        logger.error(f"Error processing bill image: {e}")
        return None
