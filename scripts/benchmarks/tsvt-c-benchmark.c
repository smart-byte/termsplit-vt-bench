/* Replays one input through the C library of TermSplit VT, with the loop of ghostty-vt-benchmark.c, and prints one
 * JSON line with the time it took. Every iteration uses a fresh terminal. Creating it, its setup bytes and the
 * snapshot are outside the timed part.
 *
 * With --frame-every-bytes it also reads every cell of the rows that changed, at those points and at the end. */
#include "tsvt.h"

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct {
  const char *corpus, *prefill, *snapshot, *history;
  size_t columns, rows, chunk, frame_every, iterations;
} Options;

static void fail(const char *message) {
  fprintf(stderr, "tsvt C benchmark: %s\n", message);
  exit(2);
}

static uint64_t monotonic_nanos(void) {
  struct timespec now;
  if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) fail("clock_gettime failed");
  return (uint64_t)now.tv_sec * UINT64_C(1000000000) + (uint64_t)now.tv_nsec;
}

static uint8_t *read_file(const char *path, size_t *length) {
  FILE *file = fopen(path, "rb");
  if (file == NULL || fseek(file, 0, SEEK_END) != 0) fail("cannot open an input");
  const long end = ftell(file);
  if (end <= 0 || fseek(file, 0, SEEK_SET) != 0) fail("an input is empty");
  *length = (size_t)end;
  uint8_t *bytes = malloc(*length);
  if (bytes == NULL || fread(bytes, 1, *length, file) != *length) fail("cannot read an input");
  fclose(file);
  return bytes;
}

static Options parse_options(int argc, char **argv) {
  Options options = {.history = "bounded-10000", .columns = 120, .rows = 80, .chunk = 1024, .iterations = 1};
  for (int index = 1; index < argc; index++) {
    char *value = strchr(argv[index], '=');
    if (value == NULL) fail("an option has no value");
    *value++ = '\0';
    const char *name = argv[index];
    if (strcmp(name, "--corpus") == 0) options.corpus = value;
    else if (strcmp(name, "--prefill-file") == 0) options.prefill = value;
    else if (strcmp(name, "--snapshot-path") == 0) options.snapshot = value;
    else if (strcmp(name, "--history") == 0) options.history = value;
    else if (strcmp(name, "--columns") == 0) options.columns = strtoull(value, NULL, 10);
    else if (strcmp(name, "--rows") == 0) options.rows = strtoull(value, NULL, 10);
    else if (strcmp(name, "--chunk-bytes") == 0) options.chunk = strtoull(value, NULL, 10);
    else if (strcmp(name, "--frame-every-bytes") == 0) options.frame_every = strtoull(value, NULL, 10);
    else if (strcmp(name, "--iterations") == 0) options.iterations = strtoull(value, NULL, 10);
    else fail("unknown option");
  }
  if (options.corpus == NULL || options.chunk == 0 || options.iterations == 0) fail("missing option");
  return options;
}

static tsvt_terminal new_terminal(const Options *options) {
  tsvt_config config;
  tsvt_config_init(&config);
  config.cols = options->columns;
  config.rows = options->rows;
  if (strcmp(options->history, "zero") == 0) config.scrollback_rows = 0;
  else if (strncmp(options->history, "bounded-", 8) == 0) config.scrollback_rows = strtoull(options->history + 8, NULL, 10);
  else fail("--history must be zero or bounded-N");
  const tsvt_terminal terminal = tsvt_new(&config);
  if (terminal == 0) fail("new terminal");
  return terminal;
}

/* Takes the replies and events that made tsvt_write stop. */
static void drain(tsvt_terminal terminal) {
  static uint8_t payload[8u << 20];
  uint32_t kind = TSVT_EVENT_NONE;
  tsvt_take_replies(terminal, payload, sizeof payload);
  do {
    if (tsvt_next_event(terminal, &kind, payload, sizeof payload) > sizeof payload) fail("an event is too large");
  } while (kind != TSVT_EVENT_NONE);
}

static void feed(tsvt_terminal terminal, const uint8_t *bytes, size_t length) {
  for (size_t at = 0; at < length;) {
    const size_t used = tsvt_write(terminal, bytes + at, length - at);
    if (used == SIZE_MAX) fail("write");
    at += used;
    if (at < length) drain(terminal);
  }
}

static void read_changed(tsvt_terminal terminal, tsvt_cell *cells, const Options *options) {
  tsvt_update(terminal);
  const size_t history = tsvt_scrollback_rows(terminal);
  for (size_t y = 0; y < options->rows; y++) {
    if (!tsvt_row_changed(terminal, y)) continue;
    if (tsvt_read_row(terminal, history + y, cells + y * options->columns, options->columns) != options->columns) fail("read row");
  }
  tsvt_mark_drawn(terminal);
}

/* The first scalar and the width of every cell on the screen, as a flat list. */
static void write_snapshot(tsvt_terminal terminal, tsvt_cell *cells, const Options *options) {
  FILE *file = fopen(options->snapshot, "wb");
  if (file == NULL) fail("cannot write the snapshot");
  const size_t history = tsvt_scrollback_rows(terminal);
  for (size_t y = 0; y < options->rows; y++) {
    if (tsvt_read_row(terminal, history + y, cells, options->columns) != options->columns) fail("read row");
    for (size_t x = 0; x < options->columns; x++) {
      fprintf(file, "%s[%" PRIu32 ",%" PRIu32 "]", x == 0 && y == 0 ? "[" : ",", cells[x].codepoint, cells[x].width);
    }
  }
  fputc(']', file);
  if (fclose(file) != 0) fail("cannot write the snapshot");
}

int main(int argc, char **argv) {
  const Options options = parse_options(argc, argv);
  size_t input_bytes = 0, prefill_bytes = 0;
  const uint8_t *input = read_file(options.corpus, &input_bytes);
  const uint8_t *prefill = options.prefill == NULL ? NULL : read_file(options.prefill, &prefill_bytes);
  tsvt_cell *cells = calloc(options.columns * options.rows, sizeof *cells);
  if (cells == NULL) fail("out of memory");
  const size_t every = options.frame_every;
  tsvt_terminal terminal = 0;
  uint64_t elapsed_ns = 0;
  for (size_t iteration = 0; iteration < options.iterations; iteration++) {
    if (terminal != 0) tsvt_free(terminal);
    terminal = new_terminal(&options);
    if (prefill != NULL) feed(terminal, prefill, prefill_bytes);
    const uint64_t started = monotonic_nanos();
    for (size_t at = 0; at < input_bytes;) {
      size_t end = input_bytes - at < options.chunk ? input_bytes : at + options.chunk;
      if (every != 0 && end > (at / every + 1) * every) end = (at / every + 1) * every;
      feed(terminal, input + at, end - at);
      at = end;
      if (every != 0 && (at % every == 0 || at == input_bytes)) read_changed(terminal, cells, &options);
    }
    elapsed_ns += monotonic_nanos() - started;
  }
  if (options.snapshot != NULL) write_snapshot(terminal, cells, &options);
  printf("{\"schema\":\"termsplit.vt-adapter.v1\",\"engine\":\"tsvt\",\"columns\":%zu,\"rows\":%zu,\"chunk_bytes\":%zu,"
         "\"input_bytes\":%zu,\"processed_bytes\":%zu,\"iterations\":%zu,\"elapsed_ns\":%" PRIu64 "}\n",
         options.columns, options.rows, options.chunk, input_bytes, input_bytes * options.iterations, options.iterations,
         elapsed_ns);
  tsvt_free(terminal);
  return 0;
}
