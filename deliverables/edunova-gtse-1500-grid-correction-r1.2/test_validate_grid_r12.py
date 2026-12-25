"""Adversarial documentary tests; every mutation is made to a temporary copy."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VALIDATOR = HERE / "validate_grid_r12.py"
R1 = Path("deliverables/edunova-gtse-1500-grid-correction-r1")
R11 = Path("deliverables/edunova-gtse-1500-grid-audit-r1.1")
R12 = Path("deliverables/edunova-gtse-1500-grid-correction-r1.2")
MAIN = Path("deliverables/edunova-gtse-1500/gtse-1500-grille-notation-produit-20-dimensions.md")
COMPLEMENT = Path("deliverables/edunova-gtse-1500-customization-audit/11-grille-notation-complementaire.md")


class ValidatorAdversarialTests(unittest.TestCase):
    def fixture(self) -> tempfile.TemporaryDirectory:
        td = tempfile.TemporaryDirectory(prefix="gtse-r12-")
        target = Path(td.name)
        for rel in [R1, R11]:
            shutil.copytree(ROOT / rel, target / rel)
        for rel in [MAIN, COMPLEMENT]:
            (target / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, target / rel)
        correction_target = target / R12 / "01-scenario-a-erratum.md"
        correction_target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / "01-scenario-a-erratum.md", correction_target)
        return td

    def run_validator(self, root: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(VALIDATOR), "--root", str(root)],
            text=True, encoding="utf-8", errors="replace", capture_output=True, check=False,
        )

    def mutate(self, rel: Path, transform) -> None:
        path = self.root / rel
        path.write_text(transform(path.read_text(encoding="utf-8")), encoding="utf-8")

    def setUp(self) -> None:
        self.temp = self.fixture()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def assert_rejected(self, expected_message: str) -> None:
        result = self.run_validator(self.root)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL:", result.stderr)
        self.assertIn(expected_message, result.stderr)

    def test_00_pristine_copy_passes_with_historical_warnings(self) -> None:
        result = self.run_validator(self.root)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS:", result.stdout)
        self.assertIn("105", result.stdout)
        self.assertIn("82", result.stdout)
        self.assertIn("IA 4", result.stdout)

    def test_01_deleted_dimension(self) -> None:
        self.mutate(MAIN, lambda s: s.replace("| 20 | IA | 4 |", "", 1))
        self.assert_rejected("19 trouvées")

    def test_02_duplicated_dimension(self) -> None:
        self.mutate(MAIN, lambda s: s.replace("| 20 | IA | 4 |", "| 20 | Reporting | 4 |", 1))
        self.assert_rejected("nom dupliqué")

    def test_03_negative_weight(self) -> None:
        self.mutate(MAIN, lambda s: s.replace("| 1 | Vision/positionnement | 3 |", "| 1 | Vision/positionnement | -3 |", 1))
        self.assert_rejected("poids non positif")

    def test_04_zero_weight(self) -> None:
        self.mutate(MAIN, lambda s: s.replace("| 1 | Vision/positionnement | 3 |", "| 1 | Vision/positionnement | 0 |", 1))
        self.assert_rejected("poids non positif")

    def test_05_incorrect_source_sum(self) -> None:
        self.mutate(MAIN, lambda s: s.replace("| 1 | Vision/positionnement | 3 |", "| 1 | Vision/positionnement | 9 |", 1))
        self.assert_rejected("dérive de source")

    def test_06_missing_column(self) -> None:
        self.mutate(MAIN, lambda s: s.replace("| # | Dimension | Poids |", "| # | Dimension | Coefficient |", 1))
        self.assert_rejected("table introuvable ou colonne requise absente")

    def test_07_malformed_markdown_separator(self) -> None:
        self.mutate(MAIN, lambda s: s.replace("|---:|---|---:|---|---|", "|---:|---|x|---|---|", 1))
        self.assert_rejected("séparateur Markdown absent/malformé")

    def test_08_changed_dimension_name(self) -> None:
        self.mutate(MAIN, lambda s: s.replace("| 1 | Vision/positionnement |", "| 1 | Vision modifiée |", 1))
        self.assert_rejected("scénario A: ID/nom/poids brut divergent")

    def test_09_scenario_value_differs(self) -> None:
        rel = R1 / "04-scenario-b-minimal-redistribution.md"
        self.mutate(rel, lambda s: s.replace("| 5 | Finance | 8 | 3 |", "| 5 | Finance | 8 | 4 |", 1))
        self.assert_rejected("scénario B: candidat ne totalise pas 100")

    def test_10_missing_source_file(self) -> None:
        (self.root / MAIN).unlink()
        self.assert_rejected("source absente")

    def test_11_unexpected_extra_dimension(self) -> None:
        self.mutate(MAIN, lambda s: s.replace("| 20 | IA | 4 | consent/tenant scope/permissioned tools/outage | AI/security/product |", "| 20 | IA | 4 | consent/tenant scope/permissioned tools/outage | AI/security/product |\n| 21 | Surprise | 1 | unexpected | test |", 1))
        self.assert_rejected("21 trouvées")

    def test_12_rounded_values_do_not_sum_to_100(self) -> None:
        rel = R1 / "03-scenario-a-proportional-normalization.md"
        self.mutate(rel, lambda s: s.replace("| 1 | Vision/positionnement | 3 | 2,86 |", "| 1 | Vision/positionnement | 3 | 2,85 |", 1))
        self.assert_rejected("scénario A ID 1: publié")


if __name__ == "__main__":
    unittest.main(verbosity=2)
