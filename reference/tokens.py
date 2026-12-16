
# literal tokens recognized by the gradebook lexer
# reserved keywords
KEYWORDS = {
    "INT", "REAL", "GRADELIST",
    "INPUT", "OUTPUT",
    "IF", "THEN", "ELSE", "END",
    "FOR", "IN", "DO",
    "AND", "OR"
}

# arithmetic operators
ARITHMETIC_OPERATORS = {
    "+", "-", "*", "/", "%"
}

# comparison operators
COMPARISON_OPERATORS = {
    "==", "!=", ">", "<", ">=", "<="
}

# assignment operator
ASSIGNMENT_OPERATOR = ":="

# separators
SEPARATORS = {
    "[", "]", "(", ")", ","
}
