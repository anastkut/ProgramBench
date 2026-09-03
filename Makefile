CC ?= cc
CFLAGS ?= -O2 -std=c99 -Wall -Wextra

romanize: romanize.c
	$(CC) $(CFLAGS) -o $@ $<

clean:
	rm -f romanize *.o *.gcno *.gcda *.gcov

.PHONY: clean
