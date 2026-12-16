import argparse
import sys
from pathlib import Path

from ll1 import Grammar, LL1Parser


BASE_DIR = Path(__file__).resolve().parent


def main(argv=None):
    cli = argparse.ArgumentParser(description="Lab 7 predictive LL(1) parser")
    # offer separate modes for terminals, pif, and source
    commands = cli.add_subparsers(dest="mode", required=True)

    sequence = commands.add_parser("sequence", help="Parse a sequence of grammar terminals")
    sequence.add_argument("grammar", type=Path)
    sequence.add_argument("sequence", type=Path, help="File containing whitespace-separated terminals")

    pif = commands.add_parser("pif", help="Parse a Gradebook PIF and symbol table")
    pif.add_argument("pif", type=Path)
    pif.add_argument("st", type=Path)

    source = commands.add_parser("source", help="Generate the PIF and ST, then parse them")
    source.add_argument("source", type=Path)

    for command in (sequence, pif, source):
        command.add_argument("-o", "--output", type=Path, help="Write the result as UTF-8")

    args = cli.parse_args(argv)
    try:
        # read a standalone grammar and return production numbers
        if args.mode == "sequence":
            parser = LL1Parser(Grammar(args.grammar))
            symbols = args.sequence.read_text(encoding="utf-8-sig").split()
            output = parser.parse(symbols).production_string() + "\n"
        else:
            from pif import read_pif

            pif_path, st_path = BASE_DIR / "PIF.txt", BASE_DIR / "ST.txt"
            if args.mode == "source":
                from contextlib import redirect_stdout
                from lexer import scan_program

                # keep lexer messages out of the tree output
                with redirect_stdout(sys.stderr):
                    errors = scan_program(args.source)
                if errors:
                    return 1
            else:
                pif_path, st_path = args.pif, args.st
            # use the gradebook grammar for both input modes
            parser = LL1Parser(Grammar(BASE_DIR / "minidsl.grammar"))
            output = parser.parse(read_pif(pif_path, st_path)).tree_table()

        if args.output:
            args.output.write_text(output, encoding="utf-8")
        else:
            print(output, end="")
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
