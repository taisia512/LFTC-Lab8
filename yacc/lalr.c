#include "../genai/parser.h"
#include "tables.h"

typedef struct { int state, tree; } Item;

int parse(void) {
    if (sequence_mode) fail("the original yacc grammar only covers gradebook");
    // map gradebook symbols to the columns of the original action table
    int column[LIMIT] = {0};
    for (size_t t = 1; t < sizeof term / sizeof term[0]; t++)
        column[symbol(term[t])] = (int)t;
    int top = 0, pos = 0, capacity = 256;
    Item *stack = resize(NULL,capacity*sizeof(Item));
    stack[0] = (Item){0,0};
    FILE *trace = getenv("L8_TRACE") ? fopen("results/reductions.txt","w") : NULL;
    int step = 0;
    for (;;) {
        int token = tokens[pos];
        int move = action[stack[top].state][column[token]];
        if (move == ERROR_ACTION) fail("syntax error");
        if (move == 0) break;
        if (top+1 == capacity) {
            capacity *= 2;
            stack = resize(stack,capacity*sizeof(Item));
        }
        if (move > 0) {
            // shift the next terminal
            stack[++top] = (Item){move,node(token)};
            pos++;
        } else {
            // reduce the children and use goto for the new state
            int rule = -move, h = lhs[rule], child = 0;
            if (trace) fprintf(trace,"%d. %s\n",++step,label[rule]);
            for (int i = 0; i < length[rule]; i++) {
                int k = stack[top--].tree;
                nodes[k].next = child;
                child = k;
            }
            // collapse the helper rule empty into one epsilon leaf
            int parent = !strcmp(head[h],"empty") ? node(EPS) : node(symbol(head[h]));
            nodes[parent].child = child;
            int state = go_to[stack[top].state][h];
            if (state < 0) fail("invalid goto");
            stack[++top] = (Item){state,parent};
        }
    }
    if (trace && fclose(trace)) fail("trace write error");
    int root = stack[top].tree;
    free(stack);
    return root;
}
