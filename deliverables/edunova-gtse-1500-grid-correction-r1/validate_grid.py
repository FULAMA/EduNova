#!/usr/bin/env python3
"""Read-only, dependency-free checker for GTSE documentary grid tables."""

from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / "deliverables/edunova-gtse-1500/gtse-1500-grille-notation-produit-20-dimensions.md"
OLD_COMPLEMENT = ROOT / "deliverables/edunova-gtse-1500-customization-audit/11-grille-notation-complementaire.md"


def cells(line: str) -> list[str]:
    return [part.strip() for part in line.strip().strip("|").split("|")]


def markdown_rows(path: Path):
    for line in path.read_text(encoding="utf-8").splitlines():
        row = cells(line)
        if row and row[0].isdigit():
            yield row


def norm(value: str) -> str:
    plain = "".join(ch for ch in unicodedata.normalize("NFKD", value.casefold())
                    if not unicodedata.combining(ch))
    return " ".join(plain.split())


def parse_main():
    result = []
    for row in markdown_rows(SOURCE):
        if len(row) >= 3:
            result.append((int(row[0]), row[1], Decimal(row[2].replace(",", "."))))
    return result


def parse_a():
    result = []
    for row in markdown_rows(OUT / "03-scenario-a-proportional-normalization.md"):
        if len(row) >= 5:
            result.append((int(row[0]), row[1], Decimal(row[2]),
                           Decimal(row[3].replace(",", ".")), int(row[4])))
    return result


def parse_choice(path: Path, weight_column: int):
    result = []
    for row in markdown_rows(path):
        if len(row) > weight_column:
            result.append((int(row[0]), row[1], Decimal(row[weight_column]), int(row[weight_column])))
    return result


def main() -> int:
    errors: list[str] = []
    source = parse_main()
    source_names = [norm(r[1]) for r in source]
    source_sum = sum((r[2] for r in source), Decimal(0))
    print(f"SOURCE: count={len(source)} sum={source_sum}")
    if len(source) != 20 or len(set(source_names)) != 20 or any(r[2] <= 0 for r in source):
        errors.append("La source n'a pas 20 dimensions uniques strictement positives.")
    if source_sum != Decimal(105):
        errors.append("La somme historique n'est pas le 105 attendu par l'anomalie identifiée.")
    else:
        print("SOURCE: anomaly detected as expected (published total is 105, not 100).")

    rows_a = parse_a()
    ids_a = [r[0] for r in rows_a]
    names_a = [norm(r[1]) for r in rows_a]
    a_decimals = [r[3] for r in rows_a]
    a_integers = [r[4] for r in rows_a]
    if len(rows_a) != 20 or len(set(ids_a)) != 20 or len(set(names_a)) != 20 or any(r[2] <= 0 for r in rows_a):
        errors.append("Scenario A: count/IDs/names/positive raw weights invalid.")
    if sum(a_decimals, Decimal(0)) != Decimal("100.00"):
        errors.append(f"Scenario A: decimal total is {sum(a_decimals, Decimal(0))}, expected 100.00.")
    if sum(a_integers) != 100 or any(w <= 0 for w in a_integers):
        errors.append(f"Scenario A: integer total is {sum(a_integers)}, expected 100 positive.")
    if len(rows_a) == len(source):
        for original, candidate in zip(source, rows_a):
            exact = original[2] * Decimal(100) / Decimal(105)
            expected = exact.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if original[0] != candidate[0] or norm(original[1]) != norm(candidate[1]) or candidate[3] != expected:
                errors.append(f"Scenario A formula/rounding mismatch at dimension {original[0]}.")
        floors = [(r[2] * Decimal(100) / Decimal(105)).to_integral_value(rounding=ROUND_FLOOR)
                  for r in source]
        remaining = 100 - sum(int(v) for v in floors)
        ranked = sorted(range(20), key=lambda i: (
            -(source[i][2] * Decimal(100) / Decimal(105) - floors[i]), i
        ))
        expected_ints = [int(v) for v in floors]
        for index in ranked[:remaining]:
            expected_ints[index] += 1
        if expected_ints != a_integers:
            errors.append("Scenario A integer weights do not match largest-remainder rule.")
    if not re.search(r"100\s*/\s*105", (OUT / "03-scenario-a-proportional-normalization.md").read_text(encoding="utf-8")):
        errors.append("Scenario A formula 100/105 not documented.")
    if not errors:
        print("SCENARIO A: PASS (20 unique; formula; decimal 100.00; integer Hamilton 100).")

    for label, filename, weight_column in (("B", "04-scenario-b-minimal-redistribution.md", 3),
                                           ("C", "05-scenario-c-strategic-arbitration.md", 2)):
        rows = parse_choice(OUT / filename, weight_column)
        weights = [r[3] for r in rows]
        if len(rows) != 20 or len({r[0] for r in rows}) != 20 or len({norm(r[1]) for r in rows}) != 20 \
                or any(w <= 0 for w in weights) or sum(weights) != 100:
            errors.append(f"Scenario {label}: count, duplicate, positivity or total check failed (sum={sum(weights)}).")
        else:
            print(f"SCENARIO {label}: PASS (20 unique positive integer weights; total=100).")

    old_rows = []
    for line in OLD_COMPLEMENT.read_text(encoding="utf-8").splitlines():
        row = cells(line)
        if len(row) >= 4 and row[1].isdigit() and row[2].isdigit() and row[0].replace("*", "").casefold() != "total":
            old_rows.append((row[0], int(row[1]), int(row[2])))
    old_sum = sum(r[1] for r in old_rows)
    new_sum = sum(r[2] for r in old_rows)
    remainder = next((r[1] for r in old_rows if "autres 15" in norm(r[0])), None)
    targeted = {"vision/positionnement", "couverture fonctionnelle", "ux/ui", "architecture", "reporting"}
    expected_remainder = int(source_sum) - sum(int(r[2]) for r in source if norm(r[1]) in targeted)
    print(f"PUBLISHED COMPLEMENT: listed source={old_sum}, listed new={new_sum}, "
          f"'other 15'={remainder}, source-derived other 15={expected_remainder}.")
    if old_sum == 100 and new_sum == 100 and remainder == 77 and expected_remainder == 82:
        print("PUBLISHED COMPLEMENT: inconsistency detected as expected; not accepted as an additive grid.")
    else:
        errors.append("Expected published complementary table inconsistency was not reconstructed.")

    comp = (OUT / "07-complementary-grid-validation.md").read_text(encoding="utf-8").casefold()
    if "non additif" not in comp or "double comptage" not in comp or "personnalisation guid" not in comp:
        errors.append("New complementary indicator is not explicitly non-additive or overlap is not identified.")
    else:
        print("NEW COMPLEMENT: PASS (explicit non-additive indicator and double-counting discussion).")

    if errors:
        for error in errors:
            print("ERROR:", error)
        return 1
    print("OVERALL: PASS for corrected candidates; historical 105-point source and old complement are flagged, not silently repaired.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
