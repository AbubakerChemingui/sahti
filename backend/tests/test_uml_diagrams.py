"""The UML diagrams and the code say the same (docs/diagrams/README.md)."""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import uml_from_code  # noqa: E402

DIAGRAMS = ROOT / "docs" / "diagrams"
PAGE = (DIAGRAMS / "README.md").read_text(encoding="utf-8")


def test_the_diagrams_as_built_are_drawn_from_the_code_of_today():
    for name, text in uml_from_code.drawn().items():
        assert (DIAGRAMS / "src" / name).read_text(encoding="utf-8") == text, (
            f"{name}: run `python scripts/uml_from_code.py`, then `scripts/render_diagrams.sh`")


def test_the_domain_core_and_the_ai_do_not_know_each_other():
    """SDD §2.1, §8: danger signs, rules and doses work without the AI, and the AI cannot reach the rules engine."""
    used, groups = uml_from_code.imports(uml_from_code.modules()), uml_from_code.GROUPS

    def reached(modules: list) -> set:
        seen, todo = set(), list(modules)
        while todo:
            module = todo.pop()
            if module not in seen:
                seen.add(module)
                todo += used[module]
        return seen

    assert "engine.rules" in groups["Domain core: no AI"] and "engine.classifier" in groups["AI"]
    assert not reached(groups["Domain core: no AI"]) & set(groups["AI"])
    assert not reached(groups["AI"]) & {"engine.rules", "engine.consultation"}


def test_every_diagram_has_its_source_and_its_picture_and_is_listed():
    sources = {p.stem: p.name for p in (DIAGRAMS / "src").glob("*.*")}
    pictures = {p.stem for p in DIAGRAMS.glob("*.png")}
    assert set(sources) == pictures
    assert all(f"({name}.png)" in PAGE and f"(src/{file})" in PAGE for name, file in sources.items())


def test_what_the_design_and_code_table_names_exists():
    rows = [line.split("|")[2] for line in PAGE.split("## Design and code")[1].splitlines() if line.startswith("| ")][1:]
    named = [(file, re.findall(r"`(\w+)`", names or "")) for row in rows
             for file, names in re.findall(r"`([\w/]+\.(?:py|js))`(?: \(([^)]*)\))?", row)]
    assert len(rows) >= 20 and sum(len(names) for _, names in named) >= 50
    for file, names in named:
        path = ROOT / file if file.startswith(("ml/", "backend/")) else ROOT / "backend" / "app" / file
        assert path.is_file(), file
        if path.suffix == ".py":
            defined = {node.name for node in ast.parse(path.read_text(encoding="utf-8")).body
                       if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
            assert set(names) <= defined, (file, set(names) - defined)


def test_the_functions_named_for_the_defense_exist():
    page = (ROOT / "docs" / "submission" / "defense-prep.md").read_text(encoding="utf-8")
    rows = [line.split("|")[2] for line in page.split("## If they ask to see the code")[1].splitlines() if line.startswith("| ")][1:]
    assert len(rows) >= 10
    for row in rows:
        file, *names = re.findall(r"`([^`]+)`", row)
        tree = ast.parse((ROOT / "backend" / "app" / file).read_text(encoding="utf-8"))
        assert names and set(names) <= {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}, (file, names)


def test_the_sequence_diagrams_only_call_endpoints_of_the_api():
    contract = json.loads((ROOT / "docs" / "api" / "openapi.json").read_text(encoding="utf-8"))["paths"]
    known = {(method.upper(), re.sub(r"\{\w+\}", "{id}", path)) for path, item in contract.items() for method in item}
    called = set()
    for name in ("d5_seq_consult", "d6_seq_ownwords", "d7_seq_data"):
        called |= set(re.findall(r"\b(GET|POST|PUT|PATCH|DELETE) (/[\w/{}-]+)", (DIAGRAMS / "src" / f"{name}.puml").read_text(encoding="utf-8")))
    assert len(called) >= 6
    for method, path in called:   # the diagrams shorten a path: "POST /answers" is …/consultations/{id}/answers
        assert any(m == method and p.endswith(path) for m, p in known), (method, path)
