from datetime import datetime, timezone
from uuid import uuid4

import pytest

from src.academic.domain.entities.report_card import ReportCard, ReportCardStatus
from src.infrastructure.rendering.pdf_report_card_renderer import PdfReportCardRenderer


def make_report_card(status=ReportCardStatus.ISSUED, snapshot=None):
    tenant_id, student_id, period_id, deliberation_id = (uuid4() for _ in range(4))
    return ReportCard(
        tenant_id=tenant_id,
        student_id=student_id,
        academic_period_id=period_id,
        deliberation_id=deliberation_id,
        deliberation_version=2,
        record_version=3,
        report_version=1,
        snapshot=snapshot or {
            "school": {
                "legal_name": "Ecole de démonstration",
                "province_educationnelle": "Kinshasa",
                "city": "Kinshasa",
                "commune": "Gombe",
                "code": "EDU-001",
            },
            "student": {
                "full_name": "Mwana Test",
                "sex": "M",
                "birth_date": "2010-02-03",
                "class_name": "1re Humanités",
                "option_name": "Secrétariat et Administration",
                "permanent_number": "KIN-2026-001",
            },
            "academic": {"year_label": "2026-2027", "period_label": "Premier semestre"},
            "branches": [{
                "subject_name": "Français",
                "semester_1": {"period_1": 8, "period_2": 9, "exam": 15, "total": 32},
                "semester_2": {"period_3": 10, "period_4": 11, "exam": 14, "total": 35},
                "annual_total": 67,
                "resit_score": None,
            }],
            "maxima": [20, 20, 40, 80, 20, 20, 40, 80, 160, "", ""],
            "general_total": 67,
            "percentage": "41.88 %",
            "rank_label": "3 / 35",
            "application": "Bonne",
            "conduct": "Très bonne",
            "deliberation": {"average": 12.5, "decision": "ADMITTED"},
        },
        snapshot_hash="a" * 64,
        status=status,
        id=uuid4(),
        created_at=datetime.now(timezone.utc),
        issued_at=datetime.now(timezone.utc) if status is ReportCardStatus.ISSUED else None,
        issued_by=uuid4() if status is ReportCardStatus.ISSUED else None,
    )


def test_renderer_generates_official_style_pdf_from_structured_snapshot():
    pdf = PdfReportCardRenderer().render(make_report_card())
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1500


def test_renderer_uses_portrait_a4_page_for_congolese_bulletin_layout():
    pdf = PdfReportCardRenderer().render(make_report_card())
    assert b"/MediaBox [0 0 595.28 841.89]" in pdf
    assert PdfReportCardRenderer.TEMPLATE_VERSION == "3"


def test_renderer_supports_legacy_snapshots_without_fabricating_period_scores():
    report = make_report_card(snapshot={
        "academic_period_id": str(uuid4()),
        "general_average": 14,
        "failed_subjects": 0,
        "subject_results": [{"subject_id": "MAT-01", "average": 14, "coefficient": 2}],
        "deliberation": {"average": 14, "decision": "ADMITTED"},
    })
    pdf = PdfReportCardRenderer().render(report)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


def test_renderer_rejects_unpublished_report_cards():
    with pytest.raises(ValueError, match="Seul un bulletin emis"):
        PdfReportCardRenderer().render(make_report_card(ReportCardStatus.DRAFT))


def test_renderer_rejects_inconsistent_semester_total():
    report = make_report_card()
    report.snapshot["branches"][0]["semester_1"]["total"] = 31
    with pytest.raises(ValueError, match="total de semester_1"):
        PdfReportCardRenderer().render(report)


def test_renderer_rejects_score_above_configured_maximum():
    report = make_report_card()
    report.snapshot["branches"][0]["semester_1"]["exam"] = 41
    with pytest.raises(ValueError, match="dépasse son maximum"):
        PdfReportCardRenderer().render(report)


def test_renderer_rejects_general_total_not_equal_to_branch_totals():
    report = make_report_card()
    report.snapshot["general_total"] = 68
    with pytest.raises(ValueError, match="total général"):
        PdfReportCardRenderer().render(report)
