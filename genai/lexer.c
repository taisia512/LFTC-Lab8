#include "parser.h"

// the four lab 7 automata use states q0 to q4
enum { ID, INTEGER, REAL, STRING };
static int transitions[4][8][128], final[4][8];
static const char *files[] = {"identifier","integer","real","string"};
static const char *types[] = {"IDENTIFIER","INTEGER","REAL_NUMBER","STRING"};

static void load_automata(void) {
    for (int a = 0; a < 4; a++) {
        char path[80], line[256], label[64];
        snprintf(path,sizeof path,"input/%s_fa.txt",files[a]);
        FILE *f = fopen(path,"r");
        if (!f) fail(path);
        while (fgets(line,sizeof line,f)) {
            if (!strncmp(line,"final_states:",13)) {
                for (char *q = line+13; *q; q++)
                    if (*q == 'q' && q[1] >= '0' && q[1] <= '7') final[a][q[1]-'0'] = 1;
            }
            int from,to;
            if (sscanf(line,"q%d %63s q%d",&from,label,&to) != 3) continue;
            if (from < 0 || from >= 8 || to < 0 || to >= 8) fail("bad state");
            for (int c = 0; c < 128; c++) {
                int match = c == label[0];
                if (!strcmp(label,"QUOTE")) match = c == '"';
                else if (!strcmp(label,"ASCII_EXCEPT_QUOTE_NEWLINE")) match = c != '"' && c != '\n';
                else if (label[1] == '-') match = c >= label[0] && c <= label[2];
                if (match) transitions[a][from][c] = to+1;
            }
        }
        fclose(f);
    }
}

static int accepts(int a, const char *s) {
    int state = 0;
    for (; *s; s++) {
        unsigned char c = *s;
        if (c >= 128 || !transitions[a][state][c]) return 0;
        state = transitions[a][state][c]-1;
    }
    return final[a][state];
}

static int literal(const char *s) {
    for (int i = 2; i < ns; i++) {
        if (nonterminal[i] || strcmp(names[i],s)) continue;
        for (int k = 0; k < 4; k++) if (!strcmp(types[k],s)) return 0;
        return i;
    }
    return 0;
}

typedef struct { char *value; int bucket,index; } Entry;
static Entry *entries;
static int size;

static int find(int bucket, int index) {
    for (int i = 0; i < size; i++)
        if (entries[i].bucket == bucket && entries[i].index == index) return i;
    return -1;
}

static void add(char *value, int bucket, int index) {
    if (size % 256 == 0) entries = resize(entries,(size+256)*sizeof(Entry));
    entries[size++] = (Entry){value,bucket,index};
}

// use the same hash and collision order as lab 7
static void store(char *value, FILE *pif, int id) {
    int bucket = 0, index = 0;
    for (char *c = value; *c; c++) bucket = (bucket + (unsigned char)*c) % 101;
    for (int i = 0; i < size; i++) {
        if (entries[i].bucket != bucket) continue;
        if (!strcmp(value,entries[i].value)) goto found;
        index++;
    }
    char *copy = resize(NULL,strlen(value)+1);
    add(strcpy(copy,value),bucket,index);
found:
    fprintf(pif,"%s -> (%d, %d)\n",id == ID ? "IDENTIFIER" : "CONSTANT",bucket,index);
}

static int word(unsigned char c) {
    return isalnum(c) || c == '_' || c == '.';
}

void scan(const char *path) {
    load_automata();
    char *data = read_file(path);
    FILE *pif = fopen("results/PIF.txt","w"), *st = fopen("results/ST.txt","w");
    FILE *errors = fopen("results/lexical_errors.txt","w");
    if (!pif || !st || !errors) fail("cannot open results");
    int line = 1, bad = 0;
    for (char *s = data; *s;) {
        if (isspace((unsigned char)*s)) {
            if (*s == '\n') line++;
            s++;
            continue;
        }
        // keep invalid numbers and identifiers together for validation
        char *start = s++;
        if (*start == '"') {
            while (*s && *s != '"' && *s != '\n' && *s != '\r') s++;
            if (*s == '"') s++;
        } else if (word(*start)) {
            while (word(*s)) s++;
        } else if (strchr(":!=<>",*start) && *s == '=') s++;
        char saved = *s;
        *s = 0;
        int token = literal(start);
        if (token) fprintf(pif,"%s -> (-1, -1)\n",start);
        else {
            int a = 0;
            while (a < 4 && !accepts(a,start)) a++;
            if (a == 4) {
                fprintf(errors,"Invalid token '%s' at line %d\n",start,line);
                bad = 1;
            } else {
                token = symbol(types[a]);
                store(start,pif,a);
            }
        }
        if (token) push_token(token);
        *s = saved;
    }
    for (int b = 0; b < 101; b++)
        for (int i = 0; i < size; i++)
            if (entries[i].bucket == b)
                fprintf(st,"%s -> (%d, %d)\n",entries[i].value,b,entries[i].index);
    if (!bad) fputs("No lexical errors found.\n",errors);
    if (fclose(pif) || fclose(st) || fclose(errors)) fail("write error");
    for (int i = 0; i < size; i++) free(entries[i].value);
    free(entries);
    free(data);
    if (bad) fail("lexical error");
}

// recover terminal types from the symbol table
void read_pif(const char *pif, const char *st) {
    load_automata();
    char *data[] = {read_file(st),read_file(pif)};
    for (int file = 0; file < 2; file++) {
        for (char *s = strtok(data[file],"\n\r"); s; s = strtok(NULL,"\n\r")) {
            char *arrow = NULL;
            for (char *p = s; (p = strstr(p," -> ")); p += 4) arrow = p;
            int b,i,n = 0;
            if (!arrow || arrow == s || sscanf(arrow+4,"(%d, %d) %n",&b,&i,&n)!=2 ||
                !n || arrow[4+n]) fail("invalid entry");
            *arrow = 0;
            int k = find(b,i);
            if (!file) {
                if (b < 0 || i < 0 || k >= 0) fail("invalid symbol table");
                add(s,b,i);
            } else if (!strcmp(s,"IDENTIFIER") || !strcmp(s,"CONSTANT")) {
                if (k < 0) fail("missing symbol");
                int a = 0;
                if (!strcmp(s,"CONSTANT")) {
                    for (a = 1; a < 4 && !accepts(a,entries[k].value); a++) {}
                    if (a == 4) fail("invalid constant");
                }
                push_token(symbol(types[a]));
            } else {
                if (b != -1 || i != -1 || !literal(s)) fail("invalid literal");
                push_token(literal(s));
            }
        }
    }
    free(entries);
    free(data[0]);
    free(data[1]);
}
