"""run the unchanged lab 6 parser on a supplied pif and symbol table"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "original_yacc"))
import parser as lab6

lab6.BASE_DIR = Path(sys.argv[1])
valid, errors, productions = lab6.parse_program()
if not valid:
    print(errors[0], file=sys.stderr)
    sys.exit(1)
with open(sys.argv[2], "w", encoding="utf-8") as out:
    for i, rule in enumerate(productions, 1):
        print(f"{i}. {rule}", file=out)

