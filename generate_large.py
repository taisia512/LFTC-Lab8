from pathlib import Path


# increase the list and statement counts to give both parsers more tokens
def generate(name, values, repeats, step, operation):
    grades = ", ".join(map(str, values))
    source = f"""GRADELIST grades := [{grades}]
INT a
INT b
INT total
total := 0
""" + f"total := total + {step}\n" * repeats + f"""FOR a IN grades DO
    FOR b IN grades DO
        total := total + a {operation} b
    END
END
OUTPUT total
"""
    # write only the dsl input
    folder = Path(__file__).resolve().parent / "dsl"
    folder.mkdir(exist_ok=True)
    (folder / f"{name}.txt").write_text(source)


if __name__ == "__main__":
    generate("large", [1] * 8000, 3000, 1, "*")
    generate("large_sum", [1, 2] * 5000, 5000, 2, "+")
