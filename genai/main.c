#include "parser.h"

Rule rules[LIMIT];
int nr, ns = 2, nonterminal[LIMIT], *tokens, count;
char names[LIMIT][100] = {"$", "epsilon"};
Node *nodes;
static int used;
int *applied, applied_count, sequence_mode;

void fail(const char *message) {
    fprintf(stderr, "%s\n", message);
    exit(1);
}

void *resize(void *p, size_t size) {
    p = realloc(p, size);
    if (!p) fail("out of memory");
    return p;
}

char *read_file(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) fail(path);
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    if (n < 0) fail("cannot read file");
    rewind(f);
    char *s = resize(NULL, n + 1);
    if (fread(s, 1, n, f) != (size_t)n) fail("read error");
    fclose(f);
    s[n] = 0;
    if (n >= 3 && !memcmp(s, "\xef\xbb\xbf", 3)) memmove(s, s+3, n-2);
    return s;
}

// assign each grammar symbol a small integer
int symbol(const char *name) {
    for (int i = 0; i < ns; i++)
        if (!strcmp(names[i], name)) return i;
    if (ns == LIMIT || strlen(name) >= sizeof names[0]) fail("grammar too large");
    strcpy(names[ns], name);
    return ns++;
}

static void grammar(const char *path) {
    char *data = read_file(path), *line = data;
    while (line) {
        char *next = strchr(line, '\n');
        if (next) *next++ = 0;
        while (isspace((unsigned char)*line)) line++;
        if (*line && *line != '#') {
            char *rhs = strstr(line, "->");
            if (!rhs) fail("missing arrow");
            *rhs = 0;
            rhs += 2;
            char *head = strtok(line, " \t\r");
            if (!head || strtok(NULL, " \t\r") || !strcmp(head, "?")) fail("invalid head");
            int h = symbol(head);
            if (h <= EPS) fail("reserved head");
            nonterminal[h] = 1;
            // number alternatives in file order
            while (rhs) {
                char *alt = strchr(rhs, '|');
                if (alt) *alt++ = 0;
                if (++nr == LIMIT) fail("too many rules");
                Rule *r = &rules[nr];
                r->head = h;
                char *s = strtok(rhs, " \t\r");
                if (!s) fail("empty alternative");
                if (!strcmp(s, "epsilon") || !strcmp(s, "?")) {
                    if (strtok(NULL, " \t\r")) fail("invalid epsilon");
                } else {
                    for (; s; s = strtok(NULL, " \t\r")) {
                        if (r->len == WIDTH || symbol(s) <= EPS || !strcmp(s,"?"))
                            fail("invalid rule");
                        r->body[r->len++] = symbol(s);
                    }
                }
                rhs = alt;
            }
        }
        line = next;
    }
    free(data);
    if (!nr) fail("empty grammar");
}

void push_token(int id) {
    if (count % 4096 == 0) tokens = resize(tokens, (count+4096)*sizeof(int));
    tokens[count++] = id;
}

int node(int sym) {
    if (used % 4096 == 0) nodes = resize(nodes, (used+4097)*sizeof(Node));
    nodes[++used] = (Node){sym,0,0};
    return used;
}

// assign consecutive row numbers to siblings as in lab 7
static void print_tree(FILE *out, int root) {
    int *stack = resize(NULL, (used+1)*sizeof(int));
    int *rows = resize(NULL, (used+1)*sizeof(int));
    int top = 0, last = 1;
    rows[root] = 1;
    stack[top++] = root;
    fprintf(out, "Index\tSymbol\tFather\tSibling\n1\t%s\t0\t0\n", names[nodes[root].symbol]);
    while (top) {
        int parent = stack[--top], start = top;
        for (int i = nodes[parent].child; i; i = nodes[i].next) {
            rows[i] = ++last;
            fprintf(out, "%d\t%s\t%d\t%d\n", last, names[nodes[i].symbol],
                    rows[parent], nodes[i].next ? last+1 : 0);
            if (nodes[i].child) stack[top++] = i;
        }
        // visit the leftmost subtree first
        for (int i = start, j = top-1; i < j; i++,j--) {
            int tmp = stack[i]; stack[i] = stack[j]; stack[j] = tmp;
        }
    }
    free(stack);
    free(rows);
}

int main(int argc, char **argv) {
    FILE *out = stdout;
    const char *output = NULL;
    if (argc >= 4 && !strcmp(argv[argc-2], "-o")) {
        output = argv[argc-1];
        argc -= 2;
    }
    int sequence = argc == 4 && !strcmp(argv[1], "sequence");
    sequence_mode = sequence;
    grammar(sequence ? argv[2] : "minidsl.grammar");
    if (sequence) {
        char *data = read_file(argv[3]);
        for (char *s = strtok(data, " \r\n\t"); s; s = strtok(NULL, " \r\n\t")) {
            int id = symbol(s);
            if (id <= EPS || nonterminal[id]) fail("invalid terminal");
            push_token(id);
        }
        free(data);
    } else if (argc == 3 && !strcmp(argv[1],"source")) scan(argv[2]);
    else if (argc == 4 && !strcmp(argv[1],"pif")) read_pif(argv[2],argv[3]);
    else fail("use source file, pif file table or sequence grammar file");
    push_token(END);
    int root = parse();
    if (output && !(out = fopen(output,"w"))) fail("cannot open output");
    if (sequence) {
        for (int i = 0; i < applied_count; i++)
            fprintf(out,"%s%d", i ? " " : "", applied[i]);
        free(applied);
        fputc('\n',out);
    } else print_tree(out,root);
    free(tokens);
    free(nodes);
    return fclose(out) != 0;
}
