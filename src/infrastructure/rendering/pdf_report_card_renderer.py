from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from src.academic.application.interfaces.report_card_renderer import ReportCardRenderer
from src.academic.domain.entities.report_card import ReportCard
from src.infrastructure.rendering.pdf_branding import add_school_logo


class PdfReportCardRenderer(ReportCardRenderer):
    """Render a published, immutable snapshot using EduNova's configurable school layout.

    The renderer intentionally does not query repositories. All labels and values
    come from the report-card snapshot; missing assessment detail is never invented.
    """

    TEMPLATE_VERSION = "3"

    def __init__(self) -> None:
        self._font_family = "Helvetica"
        self._unicode_font = False

    def render(self, report_card: ReportCard) -> bytes:
        if report_card.status.value != "ISSUED":
            raise ValueError("Seul un bulletin emis peut etre rendu.")

        snapshot: dict[str, Any] = report_card.snapshot
        self._validate_structured_snapshot(snapshot)
        pdf = FPDF(orientation="P", unit="mm", format="A4")
        self._register_fonts(pdf)
        pdf.set_margins(8, 7, 8)
        pdf.set_auto_page_break(auto=True, margin=9)
        pdf.add_page()
        pdf.set_line_width(0.25)

        self._header(pdf, snapshot, report_card)
        self._assessment_table(pdf, snapshot)
        self._decision_and_signatures(pdf, snapshot, report_card)

        return bytes(pdf.output())

    def _register_fonts(self, pdf: FPDF) -> None:
        font_sets = (
            (
                Path(r"C:\Windows\Fonts\arial.ttf"),
                Path(r"C:\Windows\Fonts\arialbd.ttf"),
                Path(r"C:\Windows\Fonts\ariali.ttf"),
            ),
            (
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"),
            ),
        )
        for regular, bold, italic in font_sets:
            if all(path.is_file() for path in (regular, bold, italic)):
                pdf.add_font("EduNova", style="", fname=str(regular))
                pdf.add_font("EduNova", style="B", fname=str(bold))
                pdf.add_font("EduNova", style="I", fname=str(italic))
                self._font_family = "EduNova"
                self._unicode_font = True
                return

    @classmethod
    def _validate_structured_snapshot(cls, snapshot: dict[str, Any]) -> None:
        branches = snapshot.get("branches")
        if not branches:
            return
        if not isinstance(branches, list) or any(not isinstance(item, dict) for item in branches):
            raise ValueError("Le détail des branches du bulletin est invalide.")

        maxima = snapshot.get("maxima")
        if maxima is not None and (not isinstance(maxima, list) or len(maxima) != 11):
            raise ValueError("Le tableau des maxima doit contenir exactement 11 colonnes de valeurs.")

        maximum_values = [cls._optional_number(value, "maximum") for value in maxima] if maxima else None
        if maximum_values and any(value is not None and value < 0 for value in maximum_values):
            raise ValueError("Un maximum de notation ne peut pas être négatif.")

        annual_totals: list[float] = []
        all_annual_totals_present = True
        for branch_index, branch in enumerate(branches):
            if not (branch.get("subject_name") or branch.get("name") or branch.get("subject_id")):
                raise ValueError(f"La branche {branch_index + 1} ne possède pas d'identifiant lisible.")
            for semester_key, component_keys, maximum_indexes in (
                ("semester_1", ("period_1", "period_2", "exam", "total"), (0, 1, 2, 3)),
                ("semester_2", ("period_3", "period_4", "exam", "total"), (4, 5, 6, 7)),
            ):
                semester = branch.get(semester_key) or {}
                if not isinstance(semester, dict):
                    raise ValueError(f"Les résultats de {semester_key} sont invalides.")
                values = [cls._optional_number(semester.get(key), key) for key in component_keys]
                for position, value in enumerate(values):
                    if value is not None and value < 0:
                        raise ValueError("Une note ne peut pas être négative.")
                    if value is not None and maximum_values:
                        maximum = maximum_values[maximum_indexes[position]]
                        if maximum is not None and value > maximum:
                            raise ValueError(f"La note {component_keys[position]} dépasse son maximum.")
                first_three = values[:3]
                if values[3] is not None and all(value is not None for value in first_three):
                    first_three_total = sum(value for value in first_three if value is not None)
                    if not math.isclose(first_three_total, values[3], rel_tol=0, abs_tol=0.01):
                        raise ValueError(f"Le total de {semester_key} ne correspond pas à la somme des notes.")

            first_total = cls._optional_number((branch.get("semester_1") or {}).get("total"), "total semestre 1")
            second_total = cls._optional_number((branch.get("semester_2") or {}).get("total"), "total semestre 2")
            annual_total = cls._optional_number(branch.get("annual_total"), "total annuel")
            if annual_total is None:
                all_annual_totals_present = False
            else:
                annual_totals.append(annual_total)
                if annual_total < 0:
                    raise ValueError("Un total annuel ne peut pas être négatif.")
                if maximum_values and maximum_values[8] is not None and annual_total > maximum_values[8]:
                    raise ValueError("Le total annuel dépasse son maximum.")
                if first_total is not None and second_total is not None and not math.isclose(
                    first_total + second_total, annual_total, rel_tol=0, abs_tol=0.01
                ):
                    raise ValueError("Le total annuel ne correspond pas aux deux totaux semestriels.")

        declared_general_total = cls._optional_number(snapshot.get("general_total"), "total général")
        if declared_general_total is not None and all_annual_totals_present and not math.isclose(
            sum(annual_totals), declared_general_total, rel_tol=0, abs_tol=0.01
        ):
            raise ValueError("Le total général ne correspond pas à la somme des totaux annuels des branches.")

    @staticmethod
    def _optional_number(value: Any, label: str) -> float | None:
        if value in (None, ""):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"La valeur {label} doit être numérique.") from exc
        if not math.isfinite(number):
            raise ValueError(f"La valeur {label} doit être finie.")
        return number

    def _header(self, pdf: FPDF, snapshot: dict[str, Any], report_card: ReportCard) -> None:
        school = snapshot.get("school") or {}
        academic = snapshot.get("academic") or {}
        student = snapshot.get("student") or {}
        year_label = snapshot.get("academic_year_label") or academic.get("year_label") or "ANNEE SCOLAIRE"
        grade = str(student.get("grade_label") or student.get("class_name") or "CLASSE").strip()
        option = student.get("option_name") or ""
        grade_title = grade if "HUMANIT" in grade.upper() else f"{grade} HUMANITES"
        title = f"BULLETIN DE LA {grade_title}"
        if option:
            title += f" / {option}"
        title += f"    ANNEE SCOLAIRE {year_label}"

        x0 = 8
        width = 194
        pdf.set_draw_color(35, 35, 35)
        pdf.set_line_width(0.35)
        pdf.rect(x0, 7, width, 18)

        # Drapeau national : dessin vectoriel, sans image externe.
        pdf.set_fill_color(0, 115, 190)
        pdf.rect(9, 8, 25, 16, style="F")
        pdf.set_draw_color(255, 205, 0)
        pdf.set_line_width(3.0)
        pdf.line(10, 23, 33, 9)
        pdf.set_draw_color(210, 25, 45)
        pdf.set_line_width(1.7)
        pdf.line(10, 23, 33, 9)
        pdf.set_fill_color(255, 205, 0)
        pdf.ellipse(13, 10, 3, 3, style="F")

        pdf.set_xy(38, 9)
        pdf.set_font(self._font_family, "B", 8)
        pdf.cell(134, 4, self._text("REPUBLIQUE DEMOCRATIQUE DU CONGO"), align="C")
        pdf.set_xy(38, 13)
        pdf.set_font(self._font_family, "B", 8)
        pdf.cell(134, 4, self._text("MINISTERE DE L'EDUCATION NATIONALE"), align="C")
        pdf.set_xy(38, 17)
        pdf.cell(134, 4, self._text("ET NOUVELLE CITOYENNETE"), align="C")

        # Emplacement réservé au véritable emblème officiel fourni par l'établissement.
        if not add_school_logo(pdf, school.get("logo_url"), x=179, y=8, width=21):
            pdf.set_draw_color(70, 70, 70)
            pdf.ellipse(179, 8, 21, 16)
            pdf.set_xy(179, 13)
            pdf.set_font(self._font_family, "B", 5)
            pdf.cell(21, 4, self._text("EMBLEME"), align="C")

        # Identifiant administratif en cases, comme sur le bulletin de référence.
        pdf.set_xy(8, 27)
        pdf.set_font(self._font_family, "B", 7)
        pdf.cell(18, 6, self._text("ID."), border=1, align="C")
        permanent = str(student.get("permanent_number") or student.get("registration_number") or "")
        for index in range(17):
            pdf.cell(10.35, 6, self._text(permanent[index] if index < len(permanent) else ""), border=1, align="C")

        pdf.set_xy(8, 34)
        pdf.set_font(self._font_family, "B", 7)
        pdf.cell(width, 6, self._text(f"PROVINCE EDUCATIONNELLE : {school.get('province_educationnelle') or '—'}"), border=1)

        left_fields = [
            ("VILLE", school.get("city")),
            ("COMMUNE / TER.", school.get("commune")),
            ("ECOLE", school.get("display_name") or school.get("legal_name")),
            ("CODE", school.get("code")),
        ]
        full_name = student.get("full_name") or " ".join(filter(None, [student.get("first_name", ""), student.get("last_name", "")]))
        right_fields = [
            ("ELEVE", full_name),
            ("NE(E) A", student.get("birth_place")),
            ("CLASSE", " / ".join(filter(None, [student.get("class_name", ""), option]))),
            ("N° PERM. / SEXE", " / ".join(filter(None, [permanent, student.get("sex", "")]))),
        ]
        pdf.set_font(self._font_family, size=7)
        for index in range(4):
            y = 40 + index * 6
            pdf.set_xy(8, y)
            pdf.cell(97, 6, self._text(f"{left_fields[index][0]} : {left_fields[index][1] or '—'}"), border=1)
            pdf.set_xy(105, y)
            value = right_fields[index][1]
            if index == 0:
                value = f"{value or '—'}    SEXE : {student.get('sex') or '—'}"
            elif index == 1:
                value = f"{value or '—'}    LE : {student.get('birth_date') or '—'}"
            pdf.cell(97, 6, self._text(f"{right_fields[index][0]} : {value or '—'}"), border=1)

        pdf.set_xy(8, 65)
        pdf.set_font(self._font_family, "B", 7)
        pdf.cell(width, 7, self._text(title.upper()), border=1, align="C")
        pdf.set_xy(8, 72)

    def _student_identity(self, pdf: FPDF, snapshot: dict[str, Any]) -> None:
        student = snapshot.get("student") or {}
        school = snapshot.get("school") or {}
        identity = [
            ("PROVINCE EDUCATIONNELLE", school.get("province_educationnelle", "")),
            ("VILLE / COMMUNE", " / ".join(filter(None, [school.get("city", ""), school.get("commune", "")]))),
            ("ECOLE", school.get("display_name") or school.get("legal_name", "")),
            ("CODE ECOLE", school.get("code", "")),
            ("ELEVE", student.get("full_name") or " ".join(filter(None, [student.get("first_name", ""), student.get("last_name", "")]))),
            ("SEXE", student.get("sex", "")),
            ("NE(E) LE", student.get("birth_date", "")),
            ("CLASSE / OPTION", " / ".join(filter(None, [student.get("class_name", ""), student.get("option_name", "")]))),
            ("N° PERMANENT", student.get("permanent_number") or student.get("registration_number", "")),
        ]
        pdf.set_font(self._font_family, size=7)
        for index in range(0, len(identity), 2):
            left = identity[index]
            right = identity[index + 1] if index + 1 < len(identity) else ("", "")
            pdf.cell(135, 5, self._text(f"{left[0]} : {left[1] or '—'}"), border=1)
            right_text = f"{right[0]} : {right[1] or '—'}" if right[0] else ""
            pdf.cell(0, 5, self._text(right_text), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(2)

    def _assessment_table(self, pdf: FPDF, snapshot: dict[str, Any]) -> None:
        subjects = snapshot.get("branches") or []
        legacy_results: list[dict[str, Any]] = []
        if not subjects:
            legacy_results = snapshot.get("subject_results") or []
            subjects = [
                {
                    "subject_name": item.get("subject_name") or item.get("name") or item.get("subject_id", ""),
                    "semester_1": {},
                    "semester_2": {},
                }
                for item in legacy_results
            ]
        if not subjects:
            return

        widths = [50, 11, 11, 12, 12, 11, 11, 12, 12, 14, 13, 15]
        x_start = 8
        pdf.set_xy(x_start, 72)
        pdf.set_font(self._font_family, "B", 6)
        pdf.cell(widths[0], 12, self._text("BRANCHES"), border=1, align="C")
        pdf.cell(sum(widths[1:5]), 6, self._text("PREMIER SEMESTRE"), border=1, align="C")
        pdf.cell(sum(widths[5:9]), 6, self._text("SECOND SEMESTRE"), border=1, align="C")
        pdf.cell(widths[9], 12, self._text("T.G."), border=1, align="C")
        pdf.cell(sum(widths[10:]), 6, self._text("EXAMEN DE REPÊCHAGE"), border=1, align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_xy(x_start + widths[0], 78)
        subheaders = ["1re P.", "2e P.", "EXAM.", "TOT.", "3e P.", "4e P.", "EXAM.", "TOT.", "%", "SIGN. PROF."]
        for width, label in zip(widths[1:], subheaders):
            pdf.cell(width, 6, self._text(label), border=1, align="C")
        pdf.ln()

        maxima = snapshot.get("maxima")
        if maxima:
            pdf.set_font(self._font_family, "B", 6)
            pdf.cell(widths[0], 5, self._text("MAXIMA"), border=1)
            for width, value in zip(widths[1:], maxima):
                pdf.cell(width, 5, self._text(str(value if value not in (None, "") else "")), border=1, align="C")
            pdf.ln()

        pdf.set_font(self._font_family, size=6)
        for branch in subjects:
            row_type = str(branch.get("row_type") or "").upper()
            if row_type in {"MAXIMA", "GROUP_MAXIMA"} or branch.get("is_group_maximum"):
                pdf.set_font(self._font_family, "B", 6)
                pdf.cell(widths[0], 4.7, self._text(str(branch.get("subject_name") or branch.get("name") or "MAXIMA")), border=1)
                for width, value in zip(widths[1:], branch.get("values", [])):
                    pdf.cell(width, 4.7, self._text(str(value if value not in (None, "") else "")), border=1, align="C")
                for width in widths[1 + len(branch.get("values", [])):]:
                    pdf.cell(width, 4.7, "", border=1)
                pdf.ln()
                pdf.set_font(self._font_family, size=6)
                continue

            values = [
                branch.get("subject_name") or branch.get("name") or branch.get("subject_id", ""),
                self._value(branch, "semester_1", "period_1"),
                self._value(branch, "semester_1", "period_2"),
                self._value(branch, "semester_1", "exam"),
                self._value(branch, "semester_1", "total"),
                self._value(branch, "semester_2", "period_3"),
                self._value(branch, "semester_2", "period_4"),
                self._value(branch, "semester_2", "exam"),
                self._value(branch, "semester_2", "total"),
                branch.get("annual_total", ""),
                branch.get("resit_score", ""),
                branch.get("teacher_signature_label", ""),
            ]
            for index, (width, value) in enumerate(zip(widths, values)):
                pdf.cell(width, 4.7, self._text(str(value if value not in (None, "") else "")), border=1, align="L" if index == 0 else "C")
            pdf.ln()

        totals = snapshot.get("column_totals") or []
        if totals:
            pdf.set_font(self._font_family, "B", 6)
            pdf.cell(widths[0], 5, self._text("TOTAUX"), border=1)
            for width, value in zip(widths[1:], totals):
                pdf.cell(width, 5, self._text(str(value if value not in (None, "") else "")), border=1, align="C")
            for width in widths[1 + len(totals):]:
                pdf.cell(width, 5, "", border=1)
            pdf.ln()

        if legacy_results:
            available_averages = [
                f"{item.get('subject_name') or item.get('name') or item.get('subject_id', 'Branche')} : {item.get('average')}"
                for item in legacy_results
                if item.get("average") is not None
            ]
            note = "Les notes détaillées des quatre périodes et des examens ne sont pas disponibles dans ce dossier. Les cases correspondantes restent volontairement vides."
            if available_averages:
                note += " Moyennes consolidées archivées : " + " ; ".join(available_averages) + "."
            pdf.set_font(self._font_family, "I", 5)
            pdf.multi_cell(194, 3, self._text(note))

    @staticmethod
    def _value(branch: dict[str, Any], semester_key: str, value_key: str) -> Any:
        semester = branch.get(semester_key) or {}
        return semester.get(value_key, "")

    def _legacy_results_table(self, pdf: FPDF, subjects: list[dict[str, Any]], snapshot: dict[str, Any]) -> None:
        pdf.set_font(self._font_family, "B", 7)
        pdf.cell(100, 7, self._text("BRANCHE"), border=1)
        pdf.cell(48, 7, self._text("MOYENNE CONSOLIDEE"), border=1, align="C")
        pdf.cell(46, 7, self._text("COEFFICIENT"), border=1, align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font(self._font_family, size=7)
        for result in subjects:
            name = result.get("subject_name") or result.get("name") or result.get("subject_id", "")
            pdf.cell(100, 6, self._text(str(name)), border=1)
            pdf.cell(48, 6, self._text(str(result.get("average", "—"))), border=1, align="C")
            pdf.cell(46, 6, self._text(str(result.get("coefficient", "—"))), border=1, align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font(self._font_family, "I", 6)
        pdf.multi_cell(0, 4, self._text("Les notes détaillées par période et les examens ne sont pas disponibles dans ce dossier historique. La moyenne consolidée est affichée sans reconstituer de notes absentes."))

    def _decision_and_signatures(self, pdf: FPDF, snapshot: dict[str, Any], report_card: ReportCard) -> None:
        deliberation = snapshot.get("deliberation") or {}
        pdf.ln(2)
        pdf.set_font(self._font_family, "B", 7)
        pdf.cell(0, 5, self._text("SYNTHESE GENERALE"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        summary = [
            ("MAXIMA GENERAUX", snapshot.get("general_maximum", "")),
            ("TOTAUX", snapshot.get("general_total", "")),
            ("POURCENTAGE", snapshot.get("percentage", "")),
            ("PLACE / NOMBRE D'ELEVES", snapshot.get("rank_label", "")),
            ("APPLICATION", snapshot.get("application", "")),
            ("CONDUITE", snapshot.get("conduct", "")),
            ("SIGNATURE DU RESPONSABLE", snapshot.get("responsible_signature_label", "")),
        ]
        decision = snapshot.get("decision_label") or deliberation.get("decision_label") or deliberation.get("decision", "")
        pdf.set_font(self._font_family, size=6)
        for index, (label, value) in enumerate(summary):
            y = pdf.get_y()
            pdf.cell(130, 5, self._text(f"{label} : {value if value not in (None, '') else ''}"), border=1)
            if index == 0:
                pdf.rect(138, y, 64, 15)
                pdf.set_font(self._font_family, "B", 6)
                decision_lines = [f"DECISION : {decision or '—'}", "PASSE (1)", "DOUBLE (1)", "LE ........ /20"]
                for line_index, line in enumerate(decision_lines):
                    pdf.set_xy(139, y + 0.8 + line_index * 3.5)
                    pdf.cell(62, 3.5, self._text(line))
                pdf.set_font(self._font_family, size=6)
                pdf.set_xy(8, y + 5)
            else:
                pdf.ln()

        pdf.ln(2)
        pdf.set_font(self._font_family, "I", 6)
        pdf.multi_cell(194, 3.5, self._text(
            "L'élève ne pourra passer dans la classe supérieure qu'après avoir satisfait aux conditions de réussite et, le cas échéant, à l'examen de repêchage. "
            "Les mentions inutiles doivent être biffées. Le bulletin est sans valeur s'il est raturé ou surchargé."
        ))

        pdf.ln(2)
        pdf.set_font(self._font_family, size=7)
        pdf.cell(64, 7, self._text("Signature de l'élève"), align="C")
        pdf.cell(64, 7, self._text("Sceau de l'école"), align="C")
        pdf.cell(0, 7, self._text("Chef d'établissement\nNoms et signature"), align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(1)
        pdf.set_font(self._font_family, "I", 5)
        pdf.cell(0, 3, self._text(
            f"Document {report_card.id} | Etablissement {report_card.tenant_id} | "
            f"Version {report_card.report_version} | "
            f"Émis le {report_card.issued_at.isoformat() if report_card.issued_at else '—'} | "
            f"Empreinte {report_card.snapshot_hash[:16]}"
        ), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def _text(self, value: str) -> str:
        text = str(value)
        if self._unicode_font:
            return text
        return text.replace("—", "-").replace("–", "-").encode("latin-1", "replace").decode("latin-1")
