from dataclasses import dataclass
from pathlib import Path


# markers for an empty production and the end of input
EPSILON = "epsilon"
END = "$"

# stores one grammar rule with its number, left-hand side, and right-hand side
@dataclass(frozen=True)
class Production:
    number: int
    head: str
    body: tuple[str, ...]


# read the grammar and save its rules
class Grammar:
    def __init__(self, path: Path):
        self.productions = []
        # read each line and keep its number for error messages
        for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            # remove spaces at the start and end of the line
            line = line.strip()
            # skip empty lines and comments
            if not line or line.startswith("#"):
                continue
            # split at -> to get the left and right sides
            head, arrow, alternatives = line.partition("->")
            head = head.strip()
            # check that -> exists and the left side has one valid symbol
            if not arrow or len(head.split()) != 1 or head in {EPSILON, "ε", END}:
                raise ValueError(f"{path}:{line_number}: invalid production head")
            # split "+ b a | epsilon" into two choices
            for alternative in alternatives.split("|"):
                # split the choice into separate symbols
                body = tuple(alternative.split())
                # replace epsilon with an empty tuple
                if body in {(EPSILON,), ("ε",)}:
                    body = ()
                # reject a blank choice or a reserved symbol used incorrectly
                elif not body or {EPSILON, "ε", END}.intersection(body):
                    raise ValueError(f"{path}:{line_number}: invalid production body")
                # if one rule is already saved, the next one gets number 2
                self.productions.append(Production(len(self.productions) + 1, head, body))
        # we need at least one rule to start parsing
        if not self.productions:
            raise ValueError(f"{path}: empty grammar")
        # the left side of the first rule is where parsing starts
        self.start = self.productions[0].head
        # collect the symbols on the left side of the rules, without duplicates
        self.nonterminals = {rule.head for rule in self.productions}


@dataclass(frozen=True)
class Node:
    symbol: str # the symbol stored in this node
    father: int # the parent's row number, or 0 if there is no parent
    sibling: int # the next sibling's row number, or 0 if there is none


@dataclass
class ParseResult:
    productions: list[int]
    nodes: list[Node]

    def production_string(self):
        return " ".join(map(str, self.productions))

    def tree_table(self):
        rows = ["Index\tSymbol\tFather\tSibling"]
        rows.extend(
            f"{index}\t{node.symbol}\t{node.father}\t{node.sibling}"
            for index, node in enumerate(self.nodes, 1)
        )
        return "\n".join(rows) + "\n"


class LL1Parser:
    def __init__(self, grammar: Grammar):
        self.grammar = grammar
        self.first = {symbol: set() for symbol in grammar.nonterminals}
        self.follow = {symbol: set() for symbol in grammar.nonterminals}
        self.follow[grammar.start].add(END)
        self._compute_first()
        self._compute_follow()
        self.table = self._build_table()

    # find which tokens can start a sequence
    def _first_of(self, symbols):
        result = set()
        for symbol in symbols:
            # look up a nonterminal or use the token itself
            first = self.first.get(symbol, {symbol})

            # collect tokens that can appear first
            result.update(first - {EPSILON})

            # stop if this symbol cannot disappear
            if EPSILON not in first:
                return result

        # add epsilon only if the whole sequence can be empty
        result.add(EPSILON)
        return result

    # fill the first set for each nonterminal
    def _compute_first(self):
        changed = True
        while changed:
            changed = False
            for rule in self.grammar.productions:
                # put the result under the symbol on the left of the arrow
                target = self.first[rule.head]

                # find what can start the right side and keep only new values
                additions = self._first_of(rule.body) - target
                target.update(additions)

                # go through the rules again if any set grew
                changed |= bool(additions)

    # find which tokens can come right after each nonterminal
    def _compute_follow(self):
        changed = True
        while changed:
            changed = False
            for rule in self.grammar.productions:
                for index, symbol in enumerate(rule.body):
                    # only nonterminals have follow sets
                    if symbol not in self.follow:
                        continue

                    # find what can start the part after this symbol
                    suffix_first = self._first_of(rule.body[index + 1:])
                    candidates = suffix_first - {EPSILON}

                    # if the rest can disappear, use what follows the left side
                    if EPSILON in suffix_first:
                        candidates.update(self.follow[rule.head])

                    # save the new tokens under the symbol we are checking
                    target = self.follow[symbol]
                    additions = candidates - target
                    target.update(additions)
                    changed |= bool(additions)

    # tell the parser which rule to use for a symbol and the next token
    def _build_table(self):
        table = {}
        for rule in self.grammar.productions:
            # find which tokens can start the right side of this rule
            first = self._first_of(rule.body)
            lookaheads = first - {EPSILON}

            # if the right side can disappear, use what may come after it
            if EPSILON in first:
                lookaheads.update(self.follow[rule.head])

            for lookahead in sorted(lookaheads):
                # use the left side and the next token as the key
                key = (rule.head, lookahead)

                # two rules for the same key mean the parser cannot choose
                if key in table:
                    previous = table[key].number
                    raise ValueError(f"LL(1) conflict at {key}: productions {previous} and {rule.number}")

                # save the rule to use in this situation
                table[key] = rule
        return table

    def parse(self, symbols):
        # copy the input and add the end marker once
        stream = list(symbols)
        if END in stream:
            raise ValueError(f"{END!r} is reserved for the end of input")
        stream.append(END)

        # give the root row 1, with no parent or sibling
        start = self.grammar.start
        nodes = [Node(start, 0, 0)]

        # pop the root first and match the end marker last
        stack = [(END, 0), (start, 1)]
        productions = []
        position = 0

        while stack:
            # take the next symbol to process and peek at the unread token
            symbol, node_id = stack.pop()
            lookahead = stream[position]

            # only a successful terminal match moves to the next input token
            if symbol not in self.grammar.nonterminals:
                if symbol != lookahead:
                    raise ValueError(f"Token {position + 1}: expected {symbol!r}, found {lookahead!r}")
                position += 1
                continue

            # use the nonterminal and the next token to look up the rule
            rule = self.table.get((symbol, lookahead))
            if rule is None:
                # show which tokens would have a rule for this nonterminal
                expected = sorted(token for head, token in self.table if head == symbol)
                raise ValueError(
                    f"Token {position + 1}: found {lookahead!r} in {symbol}; expected {', '.join(expected)}"
                )

            # record the rule number in the order it was applied
            productions.append(rule.number)

            # the first child gets the next free row in the tree
            first_child = len(nodes) + 1

            # add an epsilon leaf to the tree when the rule has no symbols
            children = rule.body or (EPSILON,)
            for offset, child in enumerate(children):
                # siblings are added to consecutive rows, with 0 for the last one
                sibling = first_child + offset + 1 if offset + 1 < len(children) else 0
                nodes.append(Node(child, node_id, sibling))

            # push right to left so the leftmost child is processed first
            # use the rule body so an epsilon leaf stays out of the stack
            stack.extend(
                (rule.body[offset], first_child + offset)
                for offset in range(len(rule.body) - 1, -1, -1)
            )

        return ParseResult(productions, nodes)
