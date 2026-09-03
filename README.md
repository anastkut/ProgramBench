# romanize

Roman numerals, both ways, from the command line. A whole number from 1 to 3999 becomes a
numeral; with `-r` a numeral becomes a number again.

## Usage

```
usage: romanize [-l] NUMBER...
       romanize -r [-l] NUMERAL...
       romanize [-r] [-l]            (one value per line on stdin)

  -r          reverse: read numerals, print numbers
  -l          print numerals in lowercase (input is accepted in either case)
  -h, --help  show this help and exit
```

Flags may be combined (`-rl`). A `--` ends the flags, so a negative number can follow it (and be
refused, see below). With no values on the command line, one value per line is read from
standard input; blank lines are skipped. Every value produces one line of output, in order, and
the first bad value stops the run with the exit status below.

## Examples

```
$ romanize 1987
MCMLXXXVII
$ romanize 4 9 14 40 90 400 900
IV
IX
XIV
XL
XC
CD
CM
$ romanize -l 2024
mmxxiv
$ romanize -r XLII
42
$ romanize -r mcmxcix
1999
$ printf '3\n\n1999\n' | romanize
III
MCMXCIX
$ printf 'xiv\nMMXXIV\n' | romanize -r
14
2024
```

Numerals are accepted in either case, and `-r` prints plain decimal numbers, so `-rl` is the
same as `-r`.

## Exit status and errors

| status | when | message on stderr |
| --- | --- | --- |
| 0 | every value converted | |
| 1 | an unknown flag, or a value that is not a whole number | `romanize: unknown flag -z` followed by the usage text; `romanize: 'abc' is not a whole number` |
| 2 | a number outside 1..3999 | `romanize: 4000 is beyond the reach of Rome (1..3999)` |
| 3 | with `-r`, a string that is not a well-formed numeral | `romanize: 'IIII' is not a numeral Caesar would know` |

Only the canonical form of a numeral is accepted: at most three of the same symbol in a row,
subtraction only in the pairs `IV`, `IX`, `XL`, `XC`, `CD`, `CM`, and no more than three `M`.
So `IIII`, `VX`, `IM` and an empty string are all refused with status 3.

## How it works

Numbers are converted by greedy subtraction over the thirteen symbol values (`M` 1000, `CM` 900,
`D` 500, `CD` 400, `C` 100, `XC` 90, `L` 50, `XL` 40, `X` 10, `IX` 9, `V` 5, `IV` 4, `I` 1),
appending each symbol as many times as its value fits. Numerals are parsed by a hand-written
matcher for the grammar `M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})`, working
through thousands, hundreds, tens and ones in turn; anything left over after the ones position
makes the numeral invalid, and so does an empty match.

## Building

```
make
./romanize 12
```

A C99 compiler and `make` are all it needs. `make clean` removes the binary.
