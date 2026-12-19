import re
import unicodedata

from src.intelligence_platform.domain.contracts import DataClassification


_RESTRICTED_PATTERNS = (
    re.compile(r"\b(mot de passe|password|secret api|api key|access token|refresh token|private key|cle privee)\b", re.I),
    re.compile(r"\b(dossier medical|donnees medicales|diagnostic medical|ordonnance|patient|antecedent medical)\b", re.I),
    re.compile(r"\b(numero de carte nationale|carte d'identite|passeport numero|numero de securite sociale)\b", re.I),
)


def classify_content(content: str) -> DataClassification:
    normalized = unicodedata.normalize("NFKD", content.casefold())
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    if any(pattern.search(normalized) for pattern in _RESTRICTED_PATTERNS):
        return DataClassification.RESTRICTED
    return DataClassification.CONFIDENTIAL
