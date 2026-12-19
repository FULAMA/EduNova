import base64
import binascii
import re
from dataclasses import dataclass
from uuid import UUID


_EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_COLOR_PATTERN = re.compile(r"#[0-9a-fA-F]{6}")
_LOGO_PREFIXES = ("data:image/png;base64,", "data:image/jpeg;base64,", "data:image/webp;base64,")
MAX_LOGO_BYTES = 1024 * 1024
DEFAULT_PLATFORM_NAME = "EduNova"
DEFAULT_PRIMARY_COLOR = "#284D43"
DEFAULT_ACCENT_COLOR = "#507866"


@dataclass(frozen=True)
class SchoolProfile:
    tenant_id: UUID
    legal_name: str
    display_name: str
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    logo_url: str | None = None
    platform_name: str = DEFAULT_PLATFORM_NAME
    primary_color: str = DEFAULT_PRIMARY_COLOR
    accent_color: str = DEFAULT_ACCENT_COLOR

    def __post_init__(self) -> None:
        for field_name, limit in (("legal_name", 200), ("display_name", 160), ("platform_name", 80)):
            value = getattr(self, field_name)
            if not value or not value.strip() or len(value.strip()) > limit:
                raise ValueError(f"{field_name} doit contenir entre 1 et {limit} caractères.")
            object.__setattr__(self, field_name, value.strip())
        for field_name in ("address", "phone", "email", "website", "logo_url"):
            value = getattr(self, field_name)
            if value is not None:
                object.__setattr__(self, field_name, value.strip() or None)
        if self.email is not None and _EMAIL_PATTERN.fullmatch(self.email) is None:
            raise ValueError("Adresse e-mail invalide.")
        for field_name in ("primary_color", "accent_color"):
            value = getattr(self, field_name)
            if _COLOR_PATTERN.fullmatch(value) is None:
                raise ValueError("Choisissez une couleur au format #RRGGBB.")
            object.__setattr__(self, field_name, value.upper())
        if self.logo_url is not None:
            prefix = next((item for item in _LOGO_PREFIXES if self.logo_url.startswith(item)), None)
            if prefix is not None:
                try:
                    image = base64.b64decode(self.logo_url[len(prefix):], validate=True)
                except (ValueError, binascii.Error) as exc:
                    raise ValueError("Le logo importé est invalide.") from exc
                if not image or len(image) > MAX_LOGO_BYTES:
                    raise ValueError("Le logo doit faire au maximum 1 Mo.")
            elif len(self.logo_url) > 500:
                raise ValueError("Utilisez un logo PNG, JPEG ou WebP de 1 Mo maximum.")
