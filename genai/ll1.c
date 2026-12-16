#include "parser.h"

static unsigned char first[LIMIT][LIMIT], follow[LIMIT][LIMIT];
static int table[LIMIT][LIMIT];

// collect first symbols until a symbol cannot disappear
static void first_of(const Rule *r, int start, unsigned char set[]) {
    for (int i = start; i < r->len; i++) {
        int s = r->body[i];
        for (int t = 0; t < ns; t++)
            if (t != EPS && first[s][t]) set[t] = 1;
        if (!first[s][EPS]) return;
    }
    set[EPS] = 1;
}

static void build_table(void) {
    for (int s = 0; s < ns; s++)
        if (!nonterminal[s]) first[s][s] = 1;
    int changed;
    do {
        changed = 0;
        for (int j = 1; j <= nr; j++) {
            Rule *r = &rules[j];
            unsigned char set[LIMIT] = {0};
            first_of(r,0,set);
            for (int t = 0; t < ns; t++)
                if (set[t] && !first[r->head][t]) {
                    first[r->head][t] = 1;
                    changed = 1;
                }
        }
    } while (changed);

    // inherit follow from the head when the suffix is nullable
    follow[rules[1].head][END] = 1;
    do {
        changed = 0;
        for (int j = 1; j <= nr; j++) {
            Rule *r = &rules[j];
            for (int k = 0; k < r->len; k++) {
                int s = r->body[k];
                if (!nonterminal[s]) continue;
                unsigned char set[LIMIT] = {0};
                first_of(r,k+1,set);
                for (int t = 0; t < ns; t++) {
                    if (t == EPS || follow[s][t]) continue;
                    if (set[t] || (set[EPS] && follow[r->head][t])) {
                        follow[s][t] = 1;
                        changed = 1;
                    }
                }
            }
        }
    } while (changed);

    for (int j = 1; j <= nr; j++) {
        Rule *r = &rules[j];
        unsigned char set[LIMIT] = {0};
        first_of(r,0,set);
        for (int t = 0; t < ns; t++) {
            if (t == EPS || !(set[t] || (set[EPS] && follow[r->head][t]))) continue;
            if (table[r->head][t]) fail("LL(1) conflict");
            table[r->head][t] = j;
        }
    }
}

int parse(void) {
    build_table();
    int root = node(rules[1].head), top = 0, pos = 0, capacity = 128;
    int *stack = resize(NULL, capacity*sizeof(int));
    stack[top++] = root;
    while (top) {
        int parent = stack[--top], s = nodes[parent].symbol;
        int lookahead = tokens[pos];
        if (!nonterminal[s]) {
            if (s != lookahead) fail("unexpected terminal");
            pos++;
            continue;
        }
        int j = table[s][lookahead];
        if (!j) {
            fprintf(stderr, "token %d in %s: %s\n", pos+1, names[s], names[lookahead]);
            fail("syntax error");
        }
        if (sequence_mode) {
            if (applied_count % 1024 == 0)
                applied = resize(applied,(applied_count+1024)*sizeof(int));
            applied[applied_count++] = j;
        }
        Rule *r = &rules[j];
        if (top + r->len > capacity) {
            capacity *= 2;
            stack = resize(stack,capacity*sizeof(int));
        }
        // push right to left and keep epsilon leaves off the stack
        int next = 0;
        if (!r->len) next = node(EPS);
        for (int i = r->len-1; i >= 0; i--) {
            int child = node(r->body[i]);
            nodes[child].next = next;
            next = child;
            stack[top++] = child;
        }
        nodes[parent].child = next;
    }
    free(stack);
    if (pos != count-1) fail("extra input");
    return root;
}
