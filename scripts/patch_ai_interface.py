import pathlib

p = pathlib.Path("src/academic/application/interfaces/ai_pedagogical_service.py")
content = p.read_text(encoding="utf-8")
addition = """
    @abstractmethod
    def generate_certificate_text(
        self,
        student_name: str,
        certificate_type: str,
        academic_year: str,
        tenant_id: str,
    ) -> str:
        \"\"\"Genere le texte formel d'un certificat administratif officiel.\"\"\"
        ...
"""
content = content.rstrip() + "\n" + addition
p.write_text(content, encoding="utf-8")
print("OK")
