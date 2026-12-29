"""Draw the UML diagrams of the code as it is built: components (d11), classes (d12) and database (d13).

    python scripts/uml_from_code.py          # rewrites the three sources in docs/diagrams/src/
    python scripts/uml_from_code.py --check  # exit 1 when they are out of date (used by the tests)

Then `scripts/render_diagrams.sh` makes the pictures. Nothing is drawn by hand: modules and their arrows are read from the
imports, classes and functions from the code, tables from the database that the app creates. The diagrams d0 to d10 show
the design (SDD); docs/diagrams/README.md says where each design class ended up.
"""
from __future__ import annotations

import ast
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP, OUT = ROOT / "backend" / "app", ROOT / "docs" / "diagrams" / "src"
sys.path.insert(0, str(ROOT / "backend"))

# A new module must be put in one of the groups: until then the script stops, and the test with it.
GROUPS = {
    "API": ["main", "routes.account", "routes.profiles", "routes.consultations", "routes.admin", "routes.web", "gates",
            "middleware", "errors", "schemas", "responses"],
    "Application": ["state", "store", "profiles", "clinical_service", "audit", "events"],
    "Domain core: no AI": ["engine.consultation", "engine.danger", "engine.rules", "engine.safety_suite", "clinical"],
    "AI: reads text, estimates illnesses": ["engine.reader", "engine.classifier", "engine.model_registry", "terms"],
    "Infrastructure": ["db", "vault", "security", "limits", "mailer", "config", "clock", "observability"],
}
# Used by nearly every module: named once below the picture instead of forty arrows.
EVERYWHERE = {"clock", "errors", "schemas", "responses"}
TOOL = "admin_cli"   # a separate program that calls the API; it is drawn on the side
KEPT = {("engine.consultation", "engine.danger")}   # the most important call of all: always drawn

# Classes with their fields, and modules with their functions, in the class diagram. The arrows say "has" or "uses".
CLASSES = {"state": ["Api"], "config": ["Settings"], "db": ["Database"], "vault": ["Vault"], "mailer": ["Mailer"],
           "clinical_service": ["ClinicalDataService"],
           "clinical": ["Snapshot", "Illness", "Question", "DangerSign", "Medicine", "DoseRule", "Rule", "Remedy", "Term"]}
MODULES = ["engine.consultation", "engine.danger", "engine.reader", "engine.classifier", "engine.rules", "engine.safety_suite"]
HAS = [("Api", "Settings", "1", "1"), ("Api", "Database", "1", "1"), ("Api", "Vault", "1", "1"), ("Api", "Mailer", "1", "1"),
       ("Api", "ClinicalDataService", "1", "1"), ("Snapshot", "Illness", "1", "1..*"), ("Snapshot", "Question", "1", "1..*"),
       ("Snapshot", "DangerSign", "1", "1..*"), ("Snapshot", "Medicine", "1", "1..*"), ("Snapshot", "Remedy", "1", "1..*"),
       ("Snapshot", "Term", "1", "1..*"), ("Snapshot", "DoseRule", "1", "1..*"), ("Snapshot", "Rule", "1", "1..*")]
REFERS = [("DoseRule", "Medicine", "doses"), ("Rule", "Medicine", "forbids"), ("Rule", "Remedy", "forbids"),
          ("DangerSign", "Question", "asked by"), ("ClinicalDataService", "Snapshot", "loads"), ("ClinicalDataService", "safety_suite", "must pass")]


HASHED = {"email_key", "password_hash", "token_hash", "code_hash", "account_hash", "actor_hash", "request_hash"}


def modules() -> dict:
    found = {".".join(p.relative_to(APP).with_suffix("").parts): ast.parse(p.read_text(encoding="utf-8")) for p in APP.rglob("*.py")}
    return {name: tree for name, tree in sorted(found.items()) if not name.endswith("__init__")}


def imports(trees: dict) -> dict:
    """module → the modules of the app that it imports, without the imports made only for type hints."""
    used = {name: set() for name in trees}
    for name, tree in trees.items():
        hints = {id(node) for block in ast.walk(tree) if isinstance(block, ast.If) and "TYPE_CHECKING" in ast.dump(block.test)
                 for node in ast.walk(block)}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and id(node) not in hints and (node.module or "").split(".")[0] == "app":
                package = ".".join(node.module.split(".")[1:])
                for alias in node.names:
                    whole = f"{package}.{alias.name}" if package else alias.name
                    used[name] |= {m for m in (whole, package) if m in trees and m != name} and {whole if whole in trees else package}
    return used


def shortest(used: dict) -> list:
    """The arrows, without those that another path already implies (A → C when A → B → C), except KEPT."""
    def reached(start: str, but: str) -> set:
        seen, todo = set(), [m for m in used[start] if m != but]
        while todo:
            module = todo.pop()
            if module not in seen:
                seen.add(module)
                todo += used[module]
        return seen
    return sorted((a, b) for a in used for b in used[a] if (a, b) in KEPT or b not in reached(a, b))


def node(module: str) -> str:
    return "m_" + module.replace(".", "_")


def file_of(module: str) -> str:
    return module.replace(".", "/") + ".py"


def components(trees: dict) -> str:
    placed = {module for group in GROUPS.values() for module in group} | {TOOL}
    if placed != set(trees):
        raise SystemExit(f"scripts/uml_from_code.py: put these modules in GROUPS, or take them out: {sorted(placed ^ set(trees))}")
    used = imports(trees)
    lines = ["%% Component diagram of the code as built. Written by scripts/uml_from_code.py, not by hand.",
             "%% An arrow means \"imports\". Most arrows that a longer path already implies are left out.", "flowchart TB",
             '  browser["Web client<br/>backend/web: app.js · index.html · styles.css"]',
             f'  tool["Administrator\'s command line<br/>{file_of(TOOL)}"]']
    for number, (group, names) in enumerate(GROUPS.items()):
        lines.append(f'  subgraph g{number}["{group}"]')
        lines += [f'    {node(module)}["{file_of(module)}"]' for module in names]
        lines.append("  end")
    lines += ['  database[("sahti.db<br/>SQLite")]', '  data[("clinical_data/*.csv<br/>DRAFT")]', '  mail[["Email server, or the folder outbox/"]]']
    shown = {module: {m for m in used[module] if m not in EVERYWHERE} for module in used if module not in EVERYWHERE | {TOOL}}
    lines += [f"  {node(a)} --> {node(b)}" for a, b in shortest(shown)]
    lines += [f'  browser -- "JSON /api/v1" --> {node("main")}', f'  tool -- "JSON /api/v1/admin" --> {node("main")}',
              f"  {node('db')} --> database", f"  {node('clinical')} --> data", f"  {node('mailer')} --> mail"]
    note = " · ".join(file_of(m) for m in sorted(EVERYWHERE))
    lines += [f'  note["Used nearly everywhere, arrows left out:<br/>{note}"]', "  classDef quiet fill:#fff,stroke:#999,stroke-dasharray:4 3",
              "  class note quiet"]
    return "\n".join(lines) + "\n"


def signature(function) -> str:
    names = [a.arg for a in [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs] if a.arg not in ("self", "cls")]
    if len(names) > 4:   # a longer line would not fit in its box
        names = [*names[:4], "…"]
    return f"{function.name}({', '.join(names)})"


def public(body: list) -> list:
    return [f for f in body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and not f.name.startswith("_")]


def classes(trees: dict) -> str:
    lines = ["%% Class diagram of the code as built. Written by scripts/uml_from_code.py, not by hand.",
             "%% The engine is written as modules of functions, without state: they are drawn with <<module>>.", "classDiagram", "  direction LR"]
    known = set()
    for module, names in CLASSES.items():
        found = {c.name: c for c in trees[module].body if isinstance(c, ast.ClassDef)}
        for name in names:
            body = found[name].body
            known.add(name)
            lines.append(f"  class {name} {{")
            lines += [f"    +{f.target.id}" for f in body if isinstance(f, ast.AnnAssign)]
            for f in public(body):
                is_property = any(getattr(d, "id", "") == "property" for d in f.decorator_list)
                lines.append(f"    +{f.name}" if is_property else f"    +{signature(f)}")
            lines.append("  }")
    for module in MODULES:
        name = module.split(".")[-1]
        known.add(name)
        lines += [f"  class {name} {{", "    <<module>>", *(f"    +{signature(f)}" for f in public(trees[module].body)), "  }"]
    used = imports(trees)
    lines += [f'  {a} "{one}" *-- "{many}" {b}' for a, b, one, many in HAS]
    lines += [f"  {a} ..> {b} : {word}" for a, b, word in REFERS]
    inside = {m: {u for u in used[m] if u in MODULES} for m in MODULES}
    lines += [f"  {a.split('.')[-1]} ..> {b.split('.')[-1]}" for a, b in shortest(inside)]
    lines += [f"  {m.split('.')[-1]} ..> Snapshot" for m in MODULES if m in ("engine.danger", "engine.rules", "engine.classifier", "engine.reader")]
    missing = {name for a, b, *_ in [*HAS, *REFERS] for name in (a, b)} - known
    if missing:
        raise SystemExit(f"scripts/uml_from_code.py: not in the diagram: {sorted(missing)}")
    return "\n".join(lines) + "\n"


def database() -> str:
    """The tables that the app creates in an empty database."""
    from app.db import Database
    with tempfile.TemporaryDirectory() as folder:
        db = Database("sqlite:///" + os.path.join(folder, "uml.db"))
        tables = [r["name"] for r in db.all("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        lines = ["%% Database as built. Written by scripts/uml_from_code.py, not by hand.",
                 "%% A stolen copy of the file shows no \"sealed\" value and no \"hashed\" one (ADR 0014).", "erDiagram"]
        columns = {t: db.all(f"PRAGMA table_info({t})") for t in tables}
        owners = {"user_id": "users", "profile_id": "profiles", "consultation_id": "consultations"}
        for table in tables:
            lines += [f"  {owners[c['name']]} ||--o{{ {table} : has" for c in columns[table] if c["name"] in owners]
        lines.append("  clinical_versions ||--|{ clinical_files : has")
        for table in tables:
            lines.append(f"  {table} {{")
            for c in columns[table]:
                mark = " " + ", ".join(word for word, is_one in (("PK", c["pk"]), ("FK", c["name"] in owners)) if is_one)
                secret = ' "sealed"' if c["name"].endswith("_enc") else ' "hashed"' if c["name"] in HASHED else ""
                lines.append(f"    {(c['type'] or 'TEXT').lower()} {c['name']}{mark.rstrip()}{secret}")
            lines.append("  }")
    return "\n".join(lines) + "\n"


def drawn() -> dict:
    trees = modules()
    return {"d11_components_built.mmd": components(trees), "d12_classes_built.mmd": classes(trees), "d13_database_built.mmd": database()}


def main() -> int:
    old = [name for name, text in drawn().items() if not (OUT / name).exists() or (OUT / name).read_text(encoding="utf-8") != text]
    if "--check" in sys.argv:
        print(f"out of date: {', '.join(old)}: run python scripts/uml_from_code.py" if old else "the diagrams match the code")
        return 1 if old else 0
    for name, text in drawn().items():
        (OUT / name).write_text(text, encoding="utf-8")
    print("written:", ", ".join(old) or "nothing changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
