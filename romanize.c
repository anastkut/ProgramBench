/* romanize: Roman numerals, both ways. */
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX 3999

static const char *USAGE =
    "usage: romanize [-l] NUMBER...\n"
    "       romanize -r [-l] NUMERAL...\n"
    "       romanize [-r] [-l]            (one value per line on stdin)\n"
    "\n"
    "Convert whole numbers from 1 to 3999 into Roman numerals, or back with -r.\n"
    "\n"
    "  -r          reverse: read numerals, print numbers\n"
    "  -l          print numerals in lowercase (input is accepted in either case)\n"
    "  -h, --help  show this help and exit\n"
    "\n"
    "Flags may be combined (-rl). A -- ends the flags, so negative numbers can follow it.\n"
    "\n"
    "exit status: 0 ok, 1 bad usage, 2 number out of range, 3 not a numeral\n";

static int reverse = 0;
static int lower = 0;

static void to_roman(long n, char *out) {
    static const struct {
        int value;
        const char *sym;
    } table[] = {{1000, "M"}, {900, "CM"}, {500, "D"}, {400, "CD"}, {100, "C"}, {90, "XC"}, {50, "L"},
                 {40, "XL"},  {10, "X"},   {9, "IX"},  {5, "V"},    {4, "IV"},   {1, "I"}};
    out[0] = 0;
    for (size_t i = 0; i < sizeof table / sizeof *table; i++) {
        while (n >= table[i].value) {
            strcat(out, table[i].sym);
            n -= table[i].value;
        }
    }
    if (lower) {
        for (char *p = out; *p; p++) *p = (char)tolower((unsigned char)*p);
    }
}

/* Strict canonical form: M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3}), non-empty. */
static long from_roman(const char *s) {
    static const struct {
        char ten, five, one;
        long unit;
    } digit[] = {{'M', 'D', 'C', 100}, {'C', 'L', 'X', 10}, {'X', 'V', 'I', 1}};
    char buf[64];
    size_t n = strlen(s);
    if (n == 0 || n >= sizeof buf) return -1;
    for (size_t i = 0; i < n; i++) buf[i] = (char)toupper((unsigned char)s[i]);
    buf[n] = 0;
    const char *p = buf;
    long total = 0;
    int k = 0;
    while (*p == 'M' && k < 3) {
        total += 1000;
        p++;
        k++;
    }
    for (int d = 0; d < 3; d++) {
        long u = digit[d].unit;
        if (p[0] == digit[d].one && p[1] == digit[d].ten) {
            total += 9 * u;
            p += 2;
            continue;
        }
        if (p[0] == digit[d].one && p[1] == digit[d].five) {
            total += 4 * u;
            p += 2;
            continue;
        }
        if (*p == digit[d].five) {
            total += 5 * u;
            p++;
        }
        k = 0;
        while (*p == digit[d].one && k < 3) {
            total += u;
            p++;
            k++;
        }
    }
    return (*p == 0 && total > 0) ? total : -1;
}

static int convert(const char *arg) {
    char out[32];
    if (reverse) {
        long v = from_roman(arg);
        if (v < 0) {
            fprintf(stderr, "romanize: '%s' is not a numeral Caesar would know\n", arg);
            return 3;
        }
        printf("%ld\n", v);
        return 0;
    }
    char *end;
    long n = strtol(arg, &end, 10);
    if (*arg == 0 || *end != 0) {
        fprintf(stderr, "romanize: '%s' is not a whole number\n", arg);
        return 1;
    }
    if (n < 1 || n > MAX) {
        fprintf(stderr, "romanize: %ld is beyond the reach of Rome (1..%d)\n", n, MAX);
        return 2;
    }
    to_roman(n, out);
    printf("%s\n", out);
    return 0;
}

int main(int argc, char **argv) {
    int i = 1;
    for (; i < argc && argv[i][0] == '-' && argv[i][1]; i++) {
        if (!strcmp(argv[i], "-h") || !strcmp(argv[i], "--help")) {
            fputs(USAGE, stdout);
            return 0;
        }
        if (!strcmp(argv[i], "--")) {
            i++;
            break;
        }
        for (const char *f = argv[i] + 1; *f; f++) {
            if (*f == 'r') {
                reverse = 1;
            } else if (*f == 'l') {
                lower = 1;
            } else {
                fprintf(stderr, "romanize: unknown flag -%c\n", *f);
                fputs(USAGE, stderr);
                return 1;
            }
        }
    }
    if (i < argc) {
        for (; i < argc; i++) {
            int rc = convert(argv[i]);
            if (rc) return rc;
        }
        return 0;
    }
    char line[256];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        if (line[0] == 0) continue;
        int rc = convert(line);
        if (rc) return rc;
    }
    return 0;
}
