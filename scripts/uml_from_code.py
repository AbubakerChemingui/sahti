"""Draw the UML diagrams of the code as it is built: components (d11), classes (d12), database (d13) and engine (d14).

    python scripts/uml_from_code.py          # rewrites the four sources in docs/diagrams/src/
    python scripts/uml_from_code.py --check  # exit 1 when they are out of date (used by the tests)

Then `scripts/render_diagrams.sh` makes the pictures. Nothing is drawn by hand: modules and their arrows are read from the
imports, classes and functions from the code, tables from the database that the app creates. The diagrams d0 to d10 show
the design (SDD); docs/diagrams/README.md says where each design class ended up.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP, OUT = ROOT / "backend" / "app", ROOT / "docs" / "diagrams" / "src"
sys.path.insert(0, str(ROOT / "backend"))

# A new module must be put in one of the groups: until then the script stops, and the test with it.
GROUPS = {
    "API": ["main", "routes.account", "routes.profiles", "routes.consultations", "routes.admin", "routes.web", "gates",
            "middleware", "errors", "schemas", "responses"],
    "Application": ["state", "store", "profiles", "clinical_service", "audit", "events", "engine.consultation", "engine.safety_suite"],
    "Domain core: no AI": ["engine.danger", "engine.rules", "clinical", "terms"],
    "AI": ["engine.reader", "engine.classifier", "engine.model_registry"],
    "Infrastructure": ["db", "vault", "security", "limits", "mailer", "config", "clock", "observability"],
}
# Used by nearly every module: drawn without their forty arrows.
EVERYWHERE = {"clock", "errors", "schemas", "responses"}
TOOL = "admin_cli"   # a separate program that calls the API; it is drawn on the side
KEPT = {("engine.consultation", "engine.danger")}   # the most important call of all: always drawn
# An empty label on the left of these modules (group → module, spaces) keeps the arrows away from the name of the package.
ROOM = {"Domain core: no AI": ("engine.rules", 18), "Infrastructure": ("observability", 12)}

# Classes with their fields (d12), and modules with their functions (d14). The arrows say "has" or "uses".
CLASSES = {"state": ["Api"], "config": ["Settings"], "db": ["Database"], "vault": ["Vault"], "mailer": ["Mailer"],
           "clinical_service": ["ClinicalDataService"],
           "clinical": ["Snapshot", "Illness", "Question", "DangerSign", "Medicine", "DoseRule", "Rule", "Remedy", "Term"]}
MODULES = ["engine.consultation", "engine.danger", "engine.reader", "engine.classifier", "engine.rules", "engine.safety_suite"]
HAS = [("Api", "Settings", "1"), ("Api", "Database", "1"), ("Api", "Vault", "1"), ("Api", "Mailer", "1"),
       ("Api", "ClinicalDataService", "1"), ("Snapshot", "Illness", "1..*"), ("Snapshot", "Question", "1..*"),
       ("Snapshot", "DangerSign", "1..*"), ("Snapshot", "Medicine", "1..*"), ("Snapshot", "Remedy", "1..*"),
       ("Snapshot", "Term", "1..*"), ("Snapshot", "DoseRule", "1..*"), ("Snapshot", "Rule", "1..*")]
REFERS = [("DoseRule", "Medicine", "doses"), ("Rule", "Medicine", "forbids"), ("Rule", "Remedy", "forbids"),
          ("DangerSign", "Question", "asked by"), ("ClinicalDataService", "Snapshot", "loads")]
FAR = {"Illness", "Term"}   # drawn one column further, where there is room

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


STYLE = """skinparam shadowing false
skinparam defaultFontName Arial
skinparam defaultFontSize 14
skinparam ArrowColor #0F1F1A
skinparam package {
  BackgroundColor #F6F8F6
  BorderColor #0F1F1A
}
skinparam component {
  BackgroundColor #FFFFFF
  BorderColor #007A3C
}
skinparam database {
  BackgroundColor #E6F2EB
  BorderColor #007A3C
}
skinparam class {
  BackgroundColor #FFFFFF
  HeaderBackgroundColor #E6F2EB
  BorderColor #007A3C
}
skinparam classAttributeIconSize 0
hide circle
hide empty members"""


def drawing(name: str, about: list, lines: list) -> str:
    """The PlantUML text of one diagram, in the style of the others."""
    comment = [f"' {line}" for line in [f"{about[0]} Written by scripts/uml_from_code.py, not by hand.", *about[1:]]]
    return "\n".join([f"@startuml {name}", *comment, STYLE, *lines, "@enduml"]) + "\n"


def node(module: str) -> str:
    return "m_" + module.replace(".", "_")


def file_of(module: str) -> str:
    return module.replace(".", "/") + ".py"


def components(trees: dict) -> str:
    placed = {module for group in GROUPS.values() for module in group} | {TOOL}
    if placed != set(trees):
        raise SystemExit(f"scripts/uml_from_code.py: put these modules in GROUPS, or take them out: {sorted(placed ^ set(trees))}")
    used = imports(trees)
    lines = ["skinparam nodesep 10", "skinparam ranksep 18", 'component "Web client\\nbackend/web/app.js" as browser',
             f'component "Command line\\n{file_of(TOOL)}" as tool']
    for number, (group, names) in enumerate(GROUPS.items()):
        room = [f'  label "{" " * ROOM[group][1]}" as room{number}'] if group in ROOM else []
        lines += [f'package "{group}" as g{number} {{', *room, *(f'  component "{file_of(module)}" as {node(module)}' for module in names), "}"]
    lines += ['database "sahti.db" as database', 'database "clinical_data\\n(CSV, DRAFT)" as data',
              'component "Email server, or\\nthe folder outbox" as mail <<external>>']
    shown = {module: {m for m in used[module] if m not in EVERYWHERE} for module in used if module not in EVERYWHERE | {TOOL}}
    lines += [f"room{number} -[hidden]right- {node(ROOM[group][0])}" for number, group in enumerate(GROUPS) if group in ROOM]
    alone = [m for m in GROUPS["API"] if m in EVERYWHERE]   # on one row with main.py: the picture is narrower
    lines += [f"{node(a)} -[hidden]right- {node(b)}" for a, b in zip(["main", *alone], alone, strict=False)]
    lines += [f"{node(a)} --> {node(b)}" for a, b in shortest(shown)]
    lines += [f'browser --> {node("main")} : /api/v1', f'tool --> {node("main")} : /api/v1/admin',
              f"{node('db')} --> database", f"{node('clinical')} --> data", f"{node('mailer')} --> mail"]
    return drawing("d11_components_built", [
        "Component diagram of the code as built.", 'An arrow means "imports". Most arrows that a longer path already implies are left out,',
        f"and so are the arrows to the modules used nearly everywhere: {', '.join(file_of(m) for m in sorted(EVERYWHERE))}."], lines)


def signature(function) -> str:
    names = [a.arg for a in [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs] if a.arg not in ("self", "cls")]
    if len(names) > 4:   # a longer line would not fit in its box
        names = [*names[:4], "…"]
    return f"{function.name}({', '.join(names)})"


def public(body: list) -> list:
    return [f for f in body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and not f.name.startswith("_")]


def classes(trees: dict) -> str:
    lines, known = ["left to right direction", "skinparam nodesep 8", "skinparam ranksep 40"], set()
    for module, names in CLASSES.items():
        found = {c.name: c for c in trees[module].body if isinstance(c, ast.ClassDef)}
        for name in names:
            body = found[name].body
            known.add(name)
            lines.append(f"class {name} {{")
            lines += [f"  +{f.target.id}" for f in body if isinstance(f, ast.AnnAssign)]
            for f in public(body):
                is_property = any(getattr(d, "id", "") == "property" for d in f.decorator_list)
                lines.append(f"  +{f.name}" if is_property else f"  +{signature(f)}")
            lines.append("}")
    lines += [f'{a} *{"---" if b in FAR else "--"} "{many}" {b}' for a, b, many in HAS]
    lines += [f"{a} ..> {b} : {word}" for a, b, word in REFERS]
    lines += [f"{name} -[hidden]-> Snapshot" for name in ("Settings", "Database", "Vault", "Mailer")]   # keeps the two halves level
    missing = {name for a, b, *_ in [*HAS, *REFERS] for name in (a, b)} - known
    if missing:
        raise SystemExit(f"scripts/uml_from_code.py: not in the diagram: {sorted(missing)}")
    return drawing("d12_classes_built", ["Class diagram of the code as built."], lines)


def engine(trees: dict) -> str:
    lines = ["skinparam nodesep 20", "skinparam ranksep 30", "class ClinicalDataService", "class Snapshot"]
    for module in MODULES:
        lines += [f"class {module.split('.')[-1]} <<module>> {{", *(f"  +{signature(f)}" for f in public(trees[module].body)), "}"]
    used = imports(trees)
    inside = {m: {u for u in used[m] if u in MODULES} for m in MODULES}
    lines.append("ClinicalDataService .right.> safety_suite : must pass")
    names = [(a.split(".")[-1], b.split(".")[-1]) for a, b in shortest(inside)]
    lines += [f"{a} {'.right.>' if a == 'safety_suite' else '.[norank].>' if a == 'reader' else '..>'} {b}" for a, b in names]
    lines += [f"{m.split('.')[-1]} ..> Snapshot" for m in MODULES if m in ("engine.danger", "engine.rules", "engine.classifier", "engine.reader")]
    return drawing("d14_engine_built", ["The engine as built.", "It is written as modules of functions, without state: each one is drawn as a class with <<module>>."], lines)


def database() -> str:
    """The tables that the app creates in an empty database."""
    from app.db import Database
    db = Database("sqlite:///:memory:")
    tables = [r["name"] for r in db.all("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    lines = ["left to right direction", "skinparam nodesep 14", "skinparam ranksep 50"]
    columns = {t: db.all(f"PRAGMA table_info({t})") for t in tables}
    owners = {"user_id": "users", "profile_id": "profiles", "consultation_id": "consultations"}
    foreign = {(t, c["name"]) for t in tables for c in columns[t] if c["name"] in owners} | {("clinical_files", "version")}
    for table in tables:
        lines.append(f"entity {table} {{")
        for c in columns[table]:
            marks = [f" <<{word}>>" for word, is_one in (("PK", c["pk"]), ("FK", (table, c["name"]) in foreign), ("sealed", c["name"].endswith("_enc")),
                                                         ("hashed", c["name"] in HASHED)) if is_one]
            lines.append(f"  {c['name']} : {(c['type'] or 'TEXT').lower()}{''.join(marks)}")
        lines.append("}")
    for table in tables:
        lines += [f"{owners[c['name']]} ||--o{{ {table}" for c in columns[table] if c["name"] in owners]
    lines.append("clinical_versions ||--|{ clinical_files")
    return drawing("d13_database_built", ["The database as built.", 'A stolen copy of the file shows no "sealed" value and no "hashed" one (ADR 0014).'], lines)


def drawn() -> dict:
    trees = modules()
    return {"d11_components_built.puml": components(trees), "d12_classes_built.puml": classes(trees), "d13_database_built.puml": database(),
            "d14_engine_built.puml": engine(trees)}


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
