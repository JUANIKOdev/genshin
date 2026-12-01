CC ?= cc
CFLAGS ?= -O2 -g -Wall -Wextra
BIN := bin

TARGETS := $(BIN)/G1 $(BIN)/B1 $(BIN)/B2 $(BIN)/B3 $(BIN)/B4

all: $(TARGETS)

$(BIN):
	mkdir -p $(BIN)

$(BIN)/G1: G1_atomic.c common.h | $(BIN)
	$(CC) $(CFLAGS) -o $@ $<

$(BIN)/B1: B1_inplace.c common.h | $(BIN)
	$(CC) $(CFLAGS) -o $@ $<

$(BIN)/B2: B2_no_fsync.c common.h | $(BIN)
	$(CC) $(CFLAGS) -o $@ $<

$(BIN)/B3: B3_no_dir_fsync.c common.h | $(BIN)
	$(CC) $(CFLAGS) -o $@ $<

$(BIN)/B4: B4_no_rename.c common.h | $(BIN)
	$(CC) $(CFLAGS) -o $@ $<

clean:
	rm -rf $(BIN)

.PHONY: all clean
