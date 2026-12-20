import base64
import binascii
from io import BytesIO

from fpdf import FPDF


def add_school_logo(pdf: FPDF, logo_url: str | None, *, x: float, y: float, width: float) -> bool:
    if not logo_url:
        return False
    mime_prefixes = {
        "data:image/png;base64,": "PNG",
        "data:image/jpeg;base64,": "JPEG",
        "data:image/webp;base64,": "WEBP",
    }
    prefix = next((value for value in mime_prefixes if logo_url.startswith(value)), None)
    if prefix is None:
        return False
    try:
        image_bytes = base64.b64decode(logo_url[len(prefix):], validate=True)
    except (ValueError, binascii.Error):
        return False
    image_type = mime_prefixes[prefix]
    if image_type == "WEBP":
        try:
            from PIL import Image

            converted = BytesIO()
            Image.open(BytesIO(image_bytes)).convert("RGB").save(converted, format="JPEG")
            image_bytes = converted.getvalue()
            image_type = "JPEG"
        except (ImportError, OSError, ValueError):
            return False
    try:
        pdf.image(BytesIO(image_bytes), x=x, y=y, w=width)
        return True
    except Exception:
        return False
