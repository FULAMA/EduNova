from src.intelligence_platform.application.data_classification import classify_content
from src.intelligence_platform.domain.contracts import DataClassification


def test_ordinary_school_management_message_is_confidential():
    assert classify_content("Combien d'élèves sont inscrits cette année ?") == DataClassification.CONFIDENTIAL


def test_credentials_and_medical_content_are_restricted():
    assert classify_content("Voici mon mot de passe : abc123") == DataClassification.RESTRICTED
    assert classify_content("Résume ce dossier médical confidentiel") == DataClassification.RESTRICTED
