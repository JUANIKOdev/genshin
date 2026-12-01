CC ?= cc
CFLAGS ?= -O2 -g -fPIC -Wall -Wextra
BUILD ?= ../build

all: $(BUILD)/libpreload.so

$(BUILD)/libpreload.so: preload.c | $(BUILD)
	$(CC) $(CFLAGS) -shared -o $@ $< -ldl

$(BUILD):
	mkdir -p $(BUILD)

clean:
	rm -f $(BUILD)/libpreload.so

.PHONY: all clean
