#!/usr/bin/env python3
"""Version-scoped documentary consistency checks for EduNova GTSE-1500 R1/R1.1.

No application code or database is accessed.  Run with --root to validate an
isolated copy.  Exit 0 means structural/calculation checks passed; known
historical inconsistencies are emitted as WARN because this tool must not edit
the historical source documents.
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")


R1 = Path("deliverables/edunova-gtse-1500-grid-correction-r1")
R11 = Path("deliverables/edunova-gtse-1500-grid-audit-r1.1")
R12 = Path("deliverables/edunova-gtse-1500-grid-correction-r1.2")
MAIN = Path("deliverables/edunova-gtse-1500/gtse-1500-grille-notation-produit-20-dimensions.md")
COMPLEMENT = Path("deliverables/edunova-gtse-1500-customization-audit/11-grille-notation-complementaire.md")

R1_FILES = [
    "01-source-grid-reconstruction.md", "02-mathematical-anomalies.md",
    "03-scenario-a-proportional-normalization.md", "04-scenario-b-minimal-redistribution.md",
    "05-scenario-c-strategic-arbitration.md", "06-scoring-evidence-and-maturity-rules.md",
    "07-complementary-grid-validation.md", "08-automated-validation-results.md",
    "09-cto-recommendation.md", "10-human-ratification-decision.md",
    "11-final-integrity-report.md", "validate_grid.py",
]
R11_FILES = [f"{i:02d}-" + name for i, name in enumerate([
    "independent-review-scope.md", "source-crosscheck.md",
    "scenario-a-independent-calculation.md", "scenario-b-independent-calculation.md",
    "scenario-c-strategic-review.md", "validator-code-review.md",
    "complementary-indicator-review.md", "maturity-and-evidence-review.md",
    "governance-and-risk-register.md", "independent-cto-verdict.md",
    "ratification-readiness.md", "final-integrity-report.md",
], 1)]


class ValidationError(Exception):
    pass


@dataclass
class Table:
    headers: list[str]
    rows: list[tuple[int, list[str]]]


def norm(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def split_pipe(line: str) -> list[str]:
    """Split a Markdown row on unescaped pipes, preserving escaped pipes."""
    s = line.strip()
    if not s.startswith("|") or not s.endswith("|"):
        raise ValidationError(f"ligne de tableau sans délimiteurs externes: {line[:100]}")
    out: list[str] = []
    buf: list[str] = []
    escaped = False
    for ch in s[1:-1]:
        if ch == "|" and not escaped:
            out.append("".join(buf).strip())
            buf = []
        else:
            if ch == "|" and escaped:
                if buf and buf[-1] == "\\":
                    buf.pop()
                buf.append("|")
            else:
                buf.append(ch)
        if ch == "\\" and not escaped:
            escaped = True
        else:
            escaped = False
    out.append("".join(buf).strip())
    return out


def is_separator(line: str, width: int) -> bool:
    try:
        cells = split_pipe(line)
    except ValidationError:
        return False
    return len(cells) == width and all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in cells)


def table(path: Path, required: tuple[str, ...]) -> Table:
    if not path.is_file():
        raise ValidationError(f"source absente: {path}")
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    matches: list[int] = []
    for i, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        try:
            cells = split_pipe(line)
        except ValidationError:
            continue
        joined = " ".join(norm(c) for c in cells)
        if all(norm(token) in joined for token in required):
            matches.append(i)
    if not matches:
        raise ValidationError(f"table introuvable ou colonne requise absente {required}: {path}")
    if len(matches) != 1:
        raise ValidationError(f"table ambiguë/dupliquée ({len(matches)} en-têtes): {path}")
    i = matches[0]
    headers = split_pipe(lines[i])
    if i + 1 >= len(lines) or not is_separator(lines[i + 1], len(headers)):
        raise ValidationError(f"séparateur Markdown absent/malformé après en-tête: {path}:{i+1}")
    rows: list[tuple[int, list[str]]] = []
    j = i + 2
    while j < len(lines) and lines[j].strip().startswith("|"):
        cells = split_pipe(lines[j])
        if len(cells) != len(headers):
            raise ValidationError(f"ligne {j+1}: {len(cells)} cellules pour {len(headers)} colonnes dans {path}")
        rows.append((j + 1, cells))
        j += 1
    return Table(headers, rows)


def col(headers: list[str], *aliases: str) -> int:
    normalized = [norm(h) for h in headers]
    for alias in aliases:
        key = norm(alias)
        found = [i for i, h in enumerate(normalized) if key == h or key in h]
        if len(found) == 1:
            return found[0]
    raise ValidationError(f"colonne absente ou ambiguë {aliases}; colonnes={headers}")


def integer(value: str, where: str) -> int:
    v = re.sub(r"[*`\s]", "", value)
    if not re.fullmatch(r"-?\d+", v):
        raise ValidationError(f"entier invalide {value!r} à {where}")
    return int(v)


def decimal_value(value: str, where: str) -> Decimal:
    v = re.sub(r"[*`\s]", "", value).replace(",", ".")
    try:
        return Decimal(v)
    except Exception as exc:
        raise ValidationError(f"décimal invalide {value!r} à {where}") from exc


def dimension_rows(t: Table, id_i: int, name_i: int, weight_i: int, label: str) -> tuple[list[tuple[int, str, int]], list[tuple[int, list[str]]]]:
    result: list[tuple[int, str, int]] = []
    totals: list[tuple[int, list[str]]] = []
    seen_ids: set[int] = set()
    seen_names: set[str] = set()
    for line_no, cells in t.rows:
        first = norm(cells[id_i])
        if first in {"total", "somme", "sum"} or first.startswith("total "):
            totals.append((line_no, cells))
            continue
        ident = integer(cells[id_i], f"{label}:{line_no} ID")
        name = re.sub(r"[*`]", "", cells[name_i]).strip()
        weight = integer(cells[weight_i], f"{label}:{line_no} poids")
        if ident in seen_ids:
            raise ValidationError(f"ID dupliqué {ident} dans {label}")
        if norm(name) in seen_names:
            raise ValidationError(f"nom dupliqué {name!r} dans {label}")
        if weight <= 0:
            raise ValidationError(f"poids non positif {weight} dans {label}, ID {ident}")
        seen_ids.add(ident)
        seen_names.add(norm(name))
        result.append((ident, name, weight))
    if len(result) != 20:
        raise ValidationError(f"{label}: 20 dimensions attendues, {len(result)} trouvées")
    if [r[0] for r in result] != list(range(1, 21)):
        raise ValidationError(f"{label}: IDs attendus exactement 1..20 dans l'ordre")
    return result, totals


def main(root: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    readme = root / MAIN
    original_table = table(readme, ("dimension", "poids", "preuve objective"))
    ix = 0  # The source's first column is the dimension identifier; header is "#".
    name_ix = col(original_table.headers, "dimension")
    weight_ix = col(original_table.headers, "poids")
    source, totals = dimension_rows(original_table, ix, name_ix, weight_ix, "grille source")
    source_sum = sum(row[2] for row in source)
    if source_sum != 105:
        raise ValidationError(f"dérive de source: total historique attendu 105, calculé {source_sum}")
    if len(totals) > 1:
        raise ValidationError(f"grille source: pied Total dupliqué ({len(totals)} trouvés)")
    # This historical source has no table footer; its heading declares 100.
    source_text = readme.read_text(encoding="utf-8-sig")
    if totals:
        declared = integer(totals[0][1][weight_ix], "total déclaré source")
        if declared != source_sum:
            warnings.append(f"historique confirmé: pied source annonce {declared}, poids recalculés = {source_sum} (non modifié)")
    elif re.search(r"poids total\s+100", source_text, re.IGNORECASE):
        warnings.append(f"historique confirmé: introduction source annonce 100, poids recalculés = {source_sum} (non modifié)")
    else:
        raise ValidationError("grille source: aucun pied Total ni déclaration explicite du total")

    # Scenario A: validate all three published representations from raw source.
    at = table(root / R1 / "03-scenario-a-proportional-normalization.md", ("dimension", "poids brut", "poids decimal", "poids entier"))
    ai, an, abrut = 0, col(at.headers, "dimension"), col(at.headers, "poids brut")
    adec, aham = col(at.headers, "poids decimal"), col(at.headers, "poids entier")
    arows, atotals = dimension_rows(at, ai, an, abrut, "scénario A")
    if len(arows) != 20 or len(atotals) != 1:
        raise ValidationError("scénario A: 20 lignes de dimensions et un pied Total requis")
    a_total_cells = atotals[0][1]
    if integer(a_total_cells[abrut], "A total brut") != source_sum:
        raise ValidationError("scénario A: total brut de pied divergent de la source")
    if decimal_value(a_total_cells[adec], "A total décimal") != Decimal("100.00"):
        raise ValidationError("scénario A: total décimal de pied doit valoir 100.00")
    if integer(a_total_cells[aham], "A total Hamilton") != 100:
        raise ValidationError("scénario A: total Hamilton de pied doit valoir 100")
    floors: list[int] = []
    remainders: list[int] = []
    expected_decimals: list[Decimal] = []
    for idx, ((sid, sname, sw), (aid, aname, raw)) in enumerate(zip(source, arows)):
        cells = at.rows[idx][1]
        if (sid, norm(sname), raw) != (aid, norm(aname), sw):
            raise ValidationError(f"scénario A: ID/nom/poids brut divergent de la source à ID {sid}")
        exact_num = sw * 100
        rounded = (Decimal(exact_num) / Decimal(source_sum)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        expected_decimals.append(rounded)
        pub_decimal = decimal_value(cells[adec], f"A:{sid} centième")
        if pub_decimal != rounded:
            raise ValidationError(f"scénario A ID {sid}: publié {pub_decimal}, attendu {rounded}")
        floors.append(exact_num // source_sum)
        remainders.append(exact_num % source_sum)
    if sum(expected_decimals) != Decimal("100.00"):
        raise ValidationError(f"scénario A: arrondi au centième totalise {sum(expected_decimals)}, pas 100.00")
    seats = 100 - sum(floors)
    order = sorted(range(20), key=lambda i: (-remainders[i], source[i][0]))
    expected_integer = floors[:]
    for i in order[:seats]:
        expected_integer[i] += 1
    if sum(expected_integer) != 100:
        raise ValidationError("scénario A: Hamilton ne totalise pas 100")
    for idx, row in enumerate(arows):
        published = integer(at.rows[idx][1][aham], f"A:{row[0]} Hamilton")
        if published != expected_integer[idx]:
            raise ValidationError(f"scénario A ID {row[0]}: Hamilton publié {published}, attendu {expected_integer[idx]}")

    # Scenario B: same dimensions and exactly one change, Finance 8 -> 3 for this historical proposal.
    bt = table(root / R1 / "04-scenario-b-minimal-redistribution.md", ("dimension", "poids publie", "poids candidat"))
    bi, bn = 0, col(bt.headers, "dimension")
    bold, bnew = col(bt.headers, "poids publié"), col(bt.headers, "poids candidat")
    brows, btotals = dimension_rows(bt, bi, bn, bnew, "scénario B")
    if len(btotals) != 1:
        raise ValidationError("scénario B: un pied Total unique requis")
    if integer(btotals[0][1][bold], "B total source") != source_sum or integer(btotals[0][1][bnew], "B total candidat") != 100:
        raise ValidationError("scénario B: totaux du pied doivent être 105 source / 100 candidat")
    changes: list[tuple[int, str, int, int]] = []
    for idx, (sid, sname, sw) in enumerate(source):
        line_cells = bt.rows[idx][1]
        bid, bname, candidate = brows[idx]
        published = integer(line_cells[bold], f"B:{sid} publié")
        if (bid, norm(bname), published) != (sid, norm(sname), sw):
            raise ValidationError(f"scénario B: ID/nom/poids source divergent à ID {sid}")
        if candidate <= 0:
            raise ValidationError(f"scénario B: poids non positif ID {sid}")
        if candidate != sw:
            changes.append((sid, sname, sw, candidate))
    if sum(r[2] for r in brows) != 100:
        raise ValidationError("scénario B: candidat ne totalise pas 100")
    if len(changes) != 1 or norm(changes[0][1]) != "finance" or changes[0][2:] != (8, 3):
        raise ValidationError(f"scénario B: transformation historique attendue Finance 8→3 seule; changements={changes}")

    # Scenario C: identity against source and values against the independent R1.1 transcription.
    ct = table(root / R1 / "05-scenario-c-strategic-arbitration.md", ("dimension", "poids strategique candidat", "justification"))
    ci, cn, cw = 0, col(ct.headers, "dimension"), col(ct.headers, "poids stratégique candidat")
    crows, ctotals = dimension_rows(ct, ci, cn, cw, "scénario C")
    if len(ctotals) != 1 or integer(ctotals[0][1][cw], "C total publié") != 100:
        raise ValidationError("scénario C: pied Total unique égal à 100 requis")
    c_doc = (root / R11 / "05-scenario-c-strategic-review.md").read_text(encoding="utf-8")
    match = re.search(r"vecteur R1 est\s*:\s*`([^`]+)`", c_doc, re.IGNORECASE)
    if not match:
        raise ValidationError("référence R1.1 scénario C: vecteur de comparaison absent")
    try:
        c_reference = [int(v.strip()) for v in match.group(1).split(",")]
    except ValueError as exc:
        raise ValidationError("référence R1.1 scénario C: vecteur malformé") from exc
    if len(c_reference) != 20:
        raise ValidationError("référence R1.1 scénario C: 20 valeurs attendues")
    for idx, (src, candidate) in enumerate(zip(source, crows)):
        if (src[0], norm(src[1])) != (candidate[0], norm(candidate[1])):
            raise ValidationError(f"scénario C: ID/nom divergent de la source à ID {src[0]}")
        if candidate[2] != c_reference[idx]:
            raise ValidationError(f"scénario C ID {src[0]}: valeur {candidate[2]}, référence R1.1 {c_reference[idx]}")
    if sum(r[2] for r in crows) != 100:
        raise ValidationError("scénario C ne totalise pas 100")

    # Complementary table: calculate the 15-dimension remainder rather than trusting the displayed subtotal.
    xt = table(root / COMPLEMENT, ("dimension touchee", "poids original", "nouveau poids", "variation"))
    xlabel, xold, xnew = col(xt.headers, "dimension touchée"), col(xt.headers, "poids original"), col(xt.headers, "nouveau poids")
    selected_old = selected_new = 0
    other_rows: list[tuple[int, int, list[str]]] = []
    complement_totals: list[tuple[int, int]] = []
    custom_rows = 0
    for line_no, cells in xt.rows:
        label = norm(cells[xlabel])
        old = integer(cells[xold], f"complément:{line_no} original")
        new = integer(cells[xnew], f"complément:{line_no} nouveau")
        if label == "total" or label.startswith("total "):
            complement_totals.append((old, new))
            continue
        if "autres 15" in label:
            other_rows.append((old, new, cells))
        elif "personnalisation guidee" in label:
            custom_rows += 1
        else:
            selected_old += old
            selected_new += new
    if custom_rows != 1 or len(other_rows) != 1 or len(complement_totals) != 1:
        raise ValidationError("complément: une ligne personnalisation, une ligne Autres 15 et un unique total attendus")
    if selected_old != 23 or selected_new != 18:
        raise ValidationError(f"complément: sous-total des cinq dimensions attendu 23 original/18 nouveau, obtenu {selected_old}/{selected_new}")
    other_old, other_new, other_cells = other_rows[0]
    derived_remainder = source_sum - selected_old
    if derived_remainder != 82:
        raise ValidationError(f"complément: reste recalculé inattendu {derived_remainder}")
    if other_old != derived_remainder or other_new != derived_remainder:
        warnings.append(f"historique confirmé: ligne Autres 15 publiée {other_old}/{other_new}, reste source recalculé = {derived_remainder}")
    if selected_new + derived_remainder + 5 != 100:
        warnings.append(f"proposition additive historique: {selected_new}+{derived_remainder}+5 = {selected_new + derived_remainder + 5}, ne totalise pas 100")
    footer_old, footer_new = complement_totals[0]
    if footer_old != source_sum or footer_new != selected_new + derived_remainder + 5:
        warnings.append(f"historique confirmé: pied complémentaire affiche {footer_old}/{footer_new}; recalcul depuis la source = {source_sum}/{selected_new + derived_remainder + 5}")
    warnings.append("l’indicateur personnalisation reste non additif; ne pas incorporer son 5 au score principal")

    # Stale R1 prose remains untouched; require the append-only erratum to state the correction.
    a_text = (root / R1 / "03-scenario-a-proportional-normalization.md").read_text(encoding="utf-8")
    if re.search(r"IA\s+(?:(?:passe\s+de)|de)\s+4\s*(?:→|->|à)\s*3", a_text, re.IGNORECASE):
        warnings.append("historique confirmé: prose R1/03 dit IA 4→3; table/Hamilton donnent IA = 4")
    correction = root / R12 / "01-scenario-a-erratum.md"
    if not correction.is_file():
        raise ValidationError(f"erratum R1.2 absent: {correction}")
    correction_text = correction.read_text(encoding="utf-8")
    if "IA reste à 4" not in correction_text or "Finance 8→7" not in correction_text:
        raise ValidationError("erratum R1.2 ne confirme pas les corrections IA/Finance attendues")

    # Presence checks are deliberately explicit and version-scoped.
    for rel in [MAIN, COMPLEMENT] + [R1 / n for n in R1_FILES] + [R11 / n for n in R11_FILES]:
        if not (root / rel).is_file():
            raise ValidationError(f"source/livrable de référence absent: {rel}")
    return errors, warnings


def main_cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2], help="racine du dépôt à contrôler")
    args = parser.parse_args()
    try:
        _, warnings = main(args.root.resolve())
    except (ValidationError, OSError, UnicodeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    for warning in warnings:
        print(f"WARN: {warning}")
    print("PASS: structure, identité des dimensions, scénarios et calculs contrôlés; avertissements historiques ci-dessus.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main_cli())
