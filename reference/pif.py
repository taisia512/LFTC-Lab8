import re
from pathlib import Path

from lexer import integer_fa, real_fa, string_fa
from tokens import (
    ARITHMETIC_OPERATORS, ASSIGNMENT_OPERATOR, COMPARISON_OPERATORS, KEYWORDS, SEPARATORS,
)


LITERALS = KEYWORDS | ARITHMETIC_OPERATORS | COMPARISON_OPERATORS | SEPARATORS | {ASSIGNMENT_OPERATOR}
CONSTANT_TYPES = (("STRING", string_fa), ("INTEGER", integer_fa), ("REAL_NUMBER", real_fa))


def read_entries(path: Path):
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        # split at the last arrow so values can contain arrows
        value, _, location = line.rpartition(" -> ")
        match = re.fullmatch(r"\((-?\d+),\s*(-?\d+)\)", location.strip())
        if not value or not match:
            raise ValueError(f"{path}:{line_number}: expected value -> (bucket, index)")
        yield line_number, value, (int(match[1]), int(match[2]))


def read_pif(pif_path: Path, st_path: Path):
    # index symbol values by their bucket and position
    symbol_table = {}
    for line, value, location in read_entries(st_path):
        if min(location) < 0 or location in symbol_table:
            raise ValueError(f"{st_path}:{line}: invalid or duplicate position {location}")
        symbol_table[location] = value

    # keep the original token order
    for line, token, location in read_entries(pif_path):
        if token in {"IDENTIFIER", "CONSTANT"}:
            if location not in symbol_table:
                raise ValueError(f"{pif_path}:{line}: missing ST position {location}")
            if token == "IDENTIFIER":
                yield token
                continue
            # recover the constant type from its stored value
            value = symbol_table[location]
            for terminal, automaton in CONSTANT_TYPES:
                if automaton.accepts(value):
                    yield terminal
                    break
            else:
                raise ValueError(f"{pif_path}:{line}: invalid constant {value!r} in ST")
        # keywords and punctuation have no symbol table entry
        elif token in LITERALS and location == (-1, -1):
            yield token
        else:
            raise ValueError(f"{pif_path}:{line}: invalid PIF token or position for {token!r}")
