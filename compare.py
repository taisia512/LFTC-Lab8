from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
import csv
import difflib
import os
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parent
os.chdir(root)
results = Path("results")
results.mkdir(exist_ok=True)
python = [sys.executable, "-B"]
gcc = os.environ.get("CC", "gcc")
flags = ["-std=c99", "-O0", "-Wall", "-Wextra", "-Werror", "-pedantic"]
shared = ["genai/main.c", "genai/lexer.c"]
engines = {"ll1": "genai/ll1.c", "yacc": "yacc/lalr.c"}
rounds = 5


def run(command, code=0, trace=False):
    env = os.environ.copy()
    env.pop("L8_TRACE", None)
    if trace:
        env["L8_TRACE"] = "1"
    start = perf_counter()
    proc = subprocess.run(command, env=env, stdout=subprocess.DEVNULL,
                          stderr=subprocess.PIPE, timeout=120)
    ms = (perf_counter() - start) * 1000
    if proc.returncode != code:
        raise RuntimeError(f"{command}: exit {proc.returncode}\n{proc.stderr[-600:]}")
    return round(ms, 3)


def save(name, header, rows):
    with (results / name).open("w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(header)
        writer.writerows(rows)


def same(a, b):
    if a.read_bytes() != b.read_bytes():
        raise AssertionError(f"Different outputs: {a} and {b}")


# reconstruct the original yacc reduction order from the ll(1) tree
def reductions(tree, output):
    sys.path.insert(0, str(root / "original_yacc"))
    from parser import TOKEN_MAP
    symbols = [""]
    children = [[]]
    with tree.open() as f:
        next(f)
        for line in f:
            _, symbol, father, _ = line.split("\t")
            children[int(father)].append(len(symbols))
            children.append([])
            symbols.append(TOKEN_MAP.get(symbol, symbol))
    stack = [1]
    step = 0
    with output.open("w") as out:
        while stack:
            i = stack.pop()
            if i > 0:
                if children[i]:
                    stack.append(-i)
                    stack.extend(reversed(children[i]))
                continue
            # lab 6 uses a separate helper production for epsilon
            rhs = " ".join(symbols[c] for c in children[-i])
            if rhs == "epsilon":
                step += 1
                print(f"{step}. empty -> epsilon", file=out)
            step += 1
            print(f"{step}. {symbols[-i]} -> {rhs}", file=out)
    return step


def main(tmp):
    # isolate the files written by the original python scanner
    ref = tmp / "reference"
    shutil.copytree("reference", ref)
    py7 = python + [ref / "main.py"]
    py6 = python + ["original_run.py", ref, tmp / "original.txt"]
    run(python + ["yacc/export.py"])
    exe = {name: tmp / (name + ".exe") for name in engines}
    print(subprocess.check_output([gcc, "--version"], text=True).splitlines()[0])
    builds, times, checks = [], [], []
    order = list(engines)
    for r in range(rounds):
        for name in order:
            ms = run([gcc, *flags, *shared, engines[name], "-o", exe[name]])
            builds.append([name, r+1, ms])
        order.reverse()
    save("compile.csv", ["parser", "round", "ms"], builds)

    # check both seminar sequences and the exact production string
    for suffix, code in [("", 0), ("_rejected", 1)]:
        args = ["sequence", "seminar_example.grammar", ref / f"seminar_example{suffix}.txt"]
        run([*py7, *args, "-o", tmp / "expected.txt"], code)
        run([exe["ll1"], *args, "-o", tmp / "actual.txt"], code)
        if not code:
            same(tmp / "expected.txt", tmp / "actual.txt")
            shutil.copy(tmp / "actual.txt", results / "sequence.txt")

    invalid = {"program_invalid": 1, "program_syntax_invalid": 1, "bad_expression": 1}
    tree = tmp / "python.tsv"
    pif = ["pif", ref / "PIF.txt", ref / "ST.txt"]
    for path in sorted(Path("dsl").glob("*.txt")):
        name = path.stem
        code = invalid.get(name, 0)
        source = ["source", path]
        run([*py7, *source, "-o", tree], code)
        lexical = name == "program_invalid"
        # yacc receives only lexically valid input
        if not lexical:
            run(py6, code)
        steps = 0
        for engine, binary in exe.items():
            output = tmp / (engine + ".tsv")
            run([binary, *source, "-o", output], code, trace=engine == "yacc" and not code)
            for part in ["PIF.txt", "ST.txt", "lexical_errors.txt"]:
                same(ref / part, results / part)
            if not code:
                same(tree, output)
                if engine == "ll1":
                    steps = reductions(output, tmp / "derived.txt")
                    same(tmp / "original.txt", tmp / "derived.txt")
                else:
                    same(tmp / "original.txt", results / "reductions.txt")
                if name == "program_valid1":
                    shutil.copy(tree, results / "python_tree.tsv")
                    shutil.copy(output, results / (engine + "_tree.tsv"))
                    shutil.copy(tmp / "original.txt", results / "original_yacc.txt")
                    shutil.copy(tmp / "derived.txt", results / "ll1_reductions.txt")
            if not lexical:
                run([binary, *pif, "-o", output], code)
                if not code:
                    same(tree, output)
        nodes = tree.read_bytes().count(b"\n")-1 if not code else 0
        verdict = "reject" if code else "accept"
        checks.append([name, verdict, "scanner" if lexical else verdict, verdict, verdict, nodes, steps])
        print(name, verdict, nodes, steps, flush=True)
        if code:
            continue
        # time the same input modes separately and alternate the order
        commands = {
            "ll1_source": [exe["ll1"], *source, "-o", tmp / "tree.tsv"],
            "yacc_source": [exe["yacc"], *source, "-o", tmp / "tree.tsv"],
            "ll1_pif": [exe["ll1"], *pif, "-o", tmp / "tree.tsv"],
            "yacc_pif": [exe["yacc"], *pif, "-o", tmp / "tree.tsv"],
            "original_pif": py6,
        }
        for r in range(rounds):
            for mode in list(commands)[::1 if r % 2 == 0 else -1]:
                ms = run(commands[mode])
                # compare files outside the timed interval
                if mode == "original_pif":
                    same(tmp / "original.txt", tmp / "derived.txt")
                else:
                    same(tree, tmp / "tree.tsv")
                times.append([name, mode, r+1, ms])
    save("checks.csv", ["program","L7","L6","LL1_C","Yacc_C","nodes","reductions"], checks)
    save("times.csv", ["program","mode","round","ms"], times)
    for engine in engines:
        print("compile", engine, median(x[-1] for x in builds if x[0] == engine))
    print("median ms:", *commands)
    for name in sorted({x[0] for x in times}):
        print(name, *[median(x[-1] for x in times if x[:2] == [name, mode]) for mode in commands])

    files = ["original_yacc/parser.py", *shared, "genai/parser.h", *engines.values(), "yacc/tables.h"]
    save("loc.csv", ["file","nonblank_lines"],
         [[f, sum(bool(s.strip()) for s in Path(f).read_text().splitlines())] for f in files])
    left, right = [Path(f).read_text().splitlines(True) for f in engines.values()]
    diff = difflib.unified_diff(left, right, *engines.values())
    (results / "parser.diff").write_text("".join(diff))
    original = Path("original_yacc/parser.py").read_text().splitlines(True)
    diff = difflib.unified_diff(original, left, "original_yacc/parser.py", "genai/ll1.c")
    (results / "original_vs_ll1.diff").write_text("".join(diff))
    print("All checks passed.")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        main(Path(folder))
