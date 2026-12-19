from fpdf import FPDF
from fpdf.enums import XPos, YPos


class OfficialSchoolDocumentRenderer:
    TEMPLATE_VERSION = "1"

    @staticmethod
    def _text(value: str) -> str:
        return value.encode("latin-1", "replace").decode("latin-1")

    def render(self, snapshot: dict[str, str], document_type: str, number: str, issued_at: str) -> bytes:
        titles = {
            "ENROLLMENT_CERTIFICATE": "ATTESTATION D'INSCRIPTION",
            "SCHOOLING_CERTIFICATE": "CERTIFICAT DE SCOLARITE",
        }
        pdf = FPDF()
        pdf.set_margins(22, 20, 22)
        pdf.set_auto_page_break(auto=True, margin=20)
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 15)
        pdf.multi_cell(0, 9, self._text(snapshot["school_legal_name"]), align="C")
        pdf.set_font("Helvetica", size=9)
        for line in (snapshot.get("school_address", ""), snapshot.get("school_phone", "")):
            if line:
                pdf.cell(0, 6, self._text(line), new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
        pdf.ln(18)
        pdf.set_font("Helvetica", "B", 16)
        pdf.cell(0, 12, self._text(titles[document_type]), new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
        pdf.ln(12)
        pdf.set_font("Helvetica", size=12)
        full_name = f'{snapshot["student_first_name"]} {snapshot["student_last_name"]}'
        paragraphs = [
            f"Le chef d'etablissement certifie que {full_name} est inscrit(e) dans notre etablissement.",
            f"Matricule : {snapshot.get('registration_number') or 'Non renseigne'}",
            f"Classe : {snapshot['class_name']}",
            f"Annee scolaire : {snapshot['academic_year_label']}",
            f"Date d'inscription : {snapshot['enrollment_date']}",
        ]
        if document_type == "SCHOOLING_CERTIFICATE":
            paragraphs[0] = f"Le chef d'etablissement certifie que {full_name} est inscrit(e) dans notre etablissement."
        for paragraph in paragraphs:
            pdf.multi_cell(0, 9, self._text(paragraph))
            pdf.ln(3)
        pdf.ln(18)
        pdf.set_font("Helvetica", size=10)
        pdf.cell(0, 7, self._text(f"Numero : {number}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.cell(0, 7, self._text(f"Delivre le : {issued_at[:10]}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(20)
        pdf.cell(0, 7, self._text("Le chef d'etablissement"), align="R")
        return bytes(pdf.output())
