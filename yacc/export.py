"""export the tables built by the original lab 6 parser"""
from pathlib import Path
import json
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "original_yacc"))
import parser as lab6

parser = lab6.parser
literal = {v: k for k, v in lab6.TOKEN_MAP.items()}
terminals = ["$end", *lab6.tokens]
heads = list(dict.fromkeys(p.name for p in parser.productions[1:]))
rules = parser.productions[1:]


def array(name, values):
    return "static const int " + name + "[] = {" + ", ".join(map(str, values)) + "};"


def matrix(name, rows, columns, missing):
    lines = [f"static const int {name}[][{len(columns)}] = {{"]
    for i in range(len(parser.action)):
        row = rows.get(i, {})
        lines.append("    {" + ", ".join(str(row.get(c, missing)) for c in columns) + "},")
    return "\n".join(lines + ["};"])


# keep ply's rule numbers and distinguish an error from accept (zero)
text = [
    "// generated from the original ply yacc parser by export.py",
    '#define ERROR_ACTION 999999',
    'static const char *term[] = {' + ', '.join(json.dumps(literal.get(t,t)) for t in terminals) + '};',
    'static const char *head[] = {' + ', '.join(map(json.dumps,heads)) + '};',
    array('lhs', [-1] + [heads.index(p.name) for p in rules]),
    array('length', [0] + [p.len for p in rules]),
    matrix("action", parser.action, terminals, "ERROR_ACTION"),
    matrix("go_to", parser.goto, heads, -1),
]
# match the exact wording of record() in lab 6
labels = ['""']
for p in rules:
    rhs = " ".join(p.prod)
    if rhs in ("empty", ""):
        rhs = "epsilon"
    labels.append(json.dumps(f"{p.name} -> {rhs}"))
text.append('static const char *label[] = {\n    ' + ',\n    '.join(labels) + '\n};')
Path(__file__).with_name("tables.h").write_text("\n\n".join(text) + "\n")

