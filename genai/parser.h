#pragma once
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

enum { END = 0, EPS = 1, LIMIT = 256, WIDTH = 32 };
typedef struct { int head, len, body[WIDTH]; } Rule;
typedef struct { int symbol, child, next; } Node;
extern Rule rules[LIMIT];
extern int nr, ns, nonterminal[LIMIT], *tokens, count;
extern char names[LIMIT][100];
extern Node *nodes;

void fail(const char *message);
void *resize(void *p, size_t size);
char *read_file(const char *path);
int symbol(const char *name);
void push_token(int id);
void scan(const char *path);
void read_pif(const char *pif, const char *st);
int node(int sym);
int parse(void);
extern int *applied, applied_count, sequence_mode;
