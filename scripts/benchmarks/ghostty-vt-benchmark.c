/*
 * Replays one input through libghostty-vt and prints one JSON line with the time it took and a digest of the
 * final state. Every iteration uses a fresh terminal. Creating it, its setup bytes, the digest and the
 * snapshot are outside the timed part.
 *
 * With --frame-every-bytes it also updates a render state at those points and at the end, which copies the
 * changed rows out of the terminal, as an embedder does that draws on another thread. With --read-cells it then
 * reads every cell of these rows, and the style wherever it changes within a row.
 *
 * The digest covers the same values in the same order as blood/bench/digest.blood, so that the harness can
 * compare the two engines. --snapshot-path writes the viewport in the portable form that it compares between
 * all engines.
 */
#if defined(__linux__)
#define _GNU_SOURCE
#elif defined(__APPLE__)
#define _DARWIN_C_SOURCE
#endif
#define _POSIX_C_SOURCE 200809L

#include <dlfcn.h>
#include <errno.h>
#include <ghostty/vt.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct {
  const char *corpus;
  const char *prefill;
  const char *history;
  const char *snapshot;
  size_t columns;
  size_t rows;
  size_t chunk;
  size_t frame_every;
  size_t iterations;
  bool read_cells;
} Options;

static void fail(const char *message) {
  fprintf(stderr, "ghostty VT benchmark: %s\n", message);
  exit(2);
}

static void check(GhosttyResult result, const char *what) {
  if (result != GHOSTTY_SUCCESS) {
    fprintf(stderr, "ghostty VT benchmark: %s failed with GhosttyResult %d\n", what, (int)result);
    exit(2);
  }
}

static uint64_t monotonic_nanos(void) {
  struct timespec now;
  if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) fail("clock_gettime failed");
  return (uint64_t)now.tv_sec * UINT64_C(1000000000) + (uint64_t)now.tv_nsec;
}

/* The render state of a terminal, with its iterators and the values that belong to the whole screen. */
typedef struct {
  GhosttyRenderState state;
  GhosttyRenderStateRowIterator rows;
  GhosttyRenderStateRowCells cells;
  uint16_t columns;
  uint16_t row_count;
  GhosttyRenderStateCursor cursor;
  GhosttyRenderStateColors colors;
  GhosttyTerminalScreen screen;
  uint16_t cursor_x;
  uint16_t cursor_y;
  bool pending_wrap;
  GhosttyStyle cursor_style;
  size_t scrollback;
} Screen;

typedef struct {
  GhosttyCellContentTag tag;
  uint32_t codepoint;
  GhosttyColorPaletteIndex background_index;
  GhosttyColorRgb background_rgb;
  GhosttyCellWide wide;
  bool is_protected;
  bool hyperlink;
  GhosttyCellSemanticContent semantic;
  GhosttyStyle style;
  /* All scalars of the cell when it holds more than one, otherwise NULL. */
  uint32_t *graphemes;
  uint32_t grapheme_count;
} Cell;

static void screen_open(Screen *screen, GhosttyTerminal terminal) {
  *screen = (Screen){
      .cursor = GHOSTTY_INIT_SIZED(GhosttyRenderStateCursor),
      .colors = GHOSTTY_INIT_SIZED(GhosttyRenderStateColors),
  };
  check(ghostty_terminal_get(terminal, GHOSTTY_TERMINAL_DATA_CURSOR_X, &screen->cursor_x), "cursor x");
  check(ghostty_terminal_get(terminal, GHOSTTY_TERMINAL_DATA_CURSOR_Y, &screen->cursor_y), "cursor y");
  check(ghostty_terminal_get(terminal, GHOSTTY_TERMINAL_DATA_CURSOR_PENDING_WRAP, &screen->pending_wrap),
        "pending wrap");
  check(ghostty_terminal_get(terminal, GHOSTTY_TERMINAL_DATA_ACTIVE_SCREEN, &screen->screen), "active screen");
  check(ghostty_terminal_get(terminal, GHOSTTY_TERMINAL_DATA_SCROLLBACK_ROWS, &screen->scrollback),
        "scrollback rows");
  check(ghostty_terminal_get(terminal, GHOSTTY_TERMINAL_DATA_CURSOR_SGR_STYLE, &screen->cursor_style),
        "cursor style");
  check(ghostty_render_state_new(NULL, &screen->state), "render state");
  check(ghostty_render_state_row_iterator_new(NULL, &screen->rows), "row iterator");
  check(ghostty_render_state_row_cells_new(NULL, &screen->cells), "row cells");
  check(ghostty_render_state_update(screen->state, terminal), "render state update");
  check(ghostty_render_state_get(screen->state, GHOSTTY_RENDER_STATE_DATA_COLS, &screen->columns), "columns");
  check(ghostty_render_state_get(screen->state, GHOSTTY_RENDER_STATE_DATA_ROWS, &screen->row_count), "rows");
  check(ghostty_render_state_get(screen->state, GHOSTTY_RENDER_STATE_DATA_CURSOR, &screen->cursor), "cursor");
  check(ghostty_render_state_get(screen->state, GHOSTTY_RENDER_STATE_DATA_COLORS, &screen->colors), "colors");
}

/* Starts at the first row. Can be called again. */
static void screen_rewind(Screen *screen) {
  check(ghostty_render_state_get(screen->state, GHOSTTY_RENDER_STATE_DATA_ROW_ITERATOR, &screen->rows),
        "row iterator");
}

static bool screen_next_row(Screen *screen, bool *wraps, bool *continues) {
  if (!ghostty_render_state_row_iterator_next(screen->rows)) return false;
  GhosttyRow row = 0;
  check(ghostty_render_state_row_get(screen->rows, GHOSTTY_RENDER_STATE_ROW_DATA_RAW, &row), "row");
  check(ghostty_row_get(row, GHOSTTY_ROW_DATA_WRAP, wraps), "row wrap");
  check(ghostty_row_get(row, GHOSTTY_ROW_DATA_WRAP_CONTINUATION, continues), "row continuation");
  check(ghostty_render_state_row_get(screen->rows, GHOSTTY_RENDER_STATE_ROW_DATA_CELLS, &screen->cells),
        "row cells");
  return true;
}

/* Reads the next cell of the row. The caller frees cell->graphemes. */
static bool screen_next_cell(Screen *screen, Cell *cell) {
  GhosttyRenderStateRowCells cells = screen->cells;
  if (!ghostty_render_state_row_cells_next(cells)) return false;
  *cell = (Cell){0};
  GhosttyCell raw = 0;
  check(ghostty_render_state_row_cells_get(cells, GHOSTTY_RENDER_STATE_ROW_CELLS_DATA_RAW, &raw), "cell");
  check(ghostty_render_state_row_cells_get(cells, GHOSTTY_RENDER_STATE_ROW_CELLS_DATA_STYLE, &cell->style),
        "cell style");
  check(ghostty_render_state_row_cells_get(cells, GHOSTTY_RENDER_STATE_ROW_CELLS_DATA_GRAPHEMES_LEN,
                                           &cell->grapheme_count),
        "cell grapheme count");
  check(ghostty_cell_get(raw, GHOSTTY_CELL_DATA_CONTENT_TAG, &cell->tag), "cell content tag");
  check(ghostty_cell_get(raw, GHOSTTY_CELL_DATA_WIDE, &cell->wide), "cell width");
  check(ghostty_cell_get(raw, GHOSTTY_CELL_DATA_PROTECTED, &cell->is_protected), "cell protection");
  check(ghostty_cell_get(raw, GHOSTTY_CELL_DATA_HAS_HYPERLINK, &cell->hyperlink), "cell hyperlink");
  check(ghostty_cell_get(raw, GHOSTTY_CELL_DATA_SEMANTIC_CONTENT, &cell->semantic), "cell semantic content");
  switch (cell->tag) {
    case GHOSTTY_CELL_CONTENT_CODEPOINT:
    case GHOSTTY_CELL_CONTENT_CODEPOINT_GRAPHEME:
      check(ghostty_cell_get(raw, GHOSTTY_CELL_DATA_CODEPOINT, &cell->codepoint), "cell codepoint");
      break;
    case GHOSTTY_CELL_CONTENT_BG_COLOR_PALETTE:
      check(ghostty_cell_get(raw, GHOSTTY_CELL_DATA_COLOR_PALETTE, &cell->background_index),
            "cell palette color");
      break;
    case GHOSTTY_CELL_CONTENT_BG_COLOR_RGB:
      check(ghostty_cell_get(raw, GHOSTTY_CELL_DATA_COLOR_RGB, &cell->background_rgb), "cell RGB color");
      break;
    default:
      fail("unknown cell content tag");
  }
  if (cell->grapheme_count > 1) {
    cell->graphemes = malloc((size_t)cell->grapheme_count * sizeof(*cell->graphemes));
    if (cell->graphemes == NULL) fail("out of memory");
    GhosttyCodepointBuffer buffer = {.ptr = cell->graphemes, .cap = cell->grapheme_count};
    check(ghostty_render_state_row_cells_get(cells, GHOSTTY_RENDER_STATE_ROW_CELLS_DATA_GRAPHEMES_BUF, &buffer),
          "cell graphemes");
  }
  return true;
}

static void screen_close(Screen *screen) {
  ghostty_render_state_row_cells_free(screen->cells);
  ghostty_render_state_row_iterator_free(screen->rows);
  ghostty_render_state_free(screen->state);
}

/* The digest: FNV-1a, 64 bits. */
static const uint64_t FNV_OFFSET = UINT64_C(0xcbf29ce484222325);
static const uint64_t FNV_PRIME = UINT64_C(0x100000001b3);

static void hash_byte(uint64_t *hash, uint8_t value) { *hash = (*hash ^ value) * FNV_PRIME; }

static void hash_bool(uint64_t *hash, bool value) { hash_byte(hash, value ? 1 : 0); }

static void hash_u32(uint64_t *hash, uint32_t value) {
  for (unsigned index = 0; index < 4; index++) hash_byte(hash, (uint8_t)(value >> (index * 8)));
}

static void hash_rgb(uint64_t *hash, GhosttyColorRgb color) {
  hash_byte(hash, color.r);
  hash_byte(hash, color.g);
  hash_byte(hash, color.b);
}

static void hash_color(uint64_t *hash, GhosttyStyleColor color) {
  hash_byte(hash, (uint8_t)color.tag);
  if (color.tag == GHOSTTY_STYLE_COLOR_PALETTE) hash_byte(hash, color.value.palette);
  if (color.tag == GHOSTTY_STYLE_COLOR_RGB) hash_rgb(hash, color.value.rgb);
}

/* The digest and the snapshot read the on/off attributes as the low byte of the flags word. */
_Static_assert(GHOSTTY_STYLE_FLAG_BOLD == 1u << 0 && GHOSTTY_STYLE_FLAG_ITALIC == 1u << 1 &&
                   GHOSTTY_STYLE_FLAG_FAINT == 1u << 2 && GHOSTTY_STYLE_FLAG_BLINK == 1u << 3 &&
                   GHOSTTY_STYLE_FLAG_INVERSE == 1u << 4 && GHOSTTY_STYLE_FLAG_INVISIBLE == 1u << 5 &&
                   GHOSTTY_STYLE_FLAG_STRIKETHROUGH == 1u << 6 && GHOSTTY_STYLE_FLAG_OVERLINE == 1u << 7,
               "attribute bits moved in GhosttyStyleFlags");

static void hash_style(uint64_t *hash, const GhosttyStyle *style) {
  hash_color(hash, style->fg_color);
  hash_color(hash, style->bg_color);
  hash_color(hash, style->underline_color);
  for (unsigned index = 0; index < 8; index++) hash_bool(hash, (style->flags >> index) & 1u);
  hash_byte(hash, (uint8_t)GHOSTTY_STYLE_UNDERLINE(*style));
}

static void hash_cell(uint64_t *hash, const Cell *cell) {
  hash_byte(hash, (uint8_t)cell->tag);
  if (cell->tag == GHOSTTY_CELL_CONTENT_BG_COLOR_PALETTE) {
    hash_byte(hash, cell->background_index);
  } else if (cell->tag == GHOSTTY_CELL_CONTENT_BG_COLOR_RGB) {
    hash_rgb(hash, cell->background_rgb);
  } else {
    hash_u32(hash, cell->codepoint);
  }
  hash_byte(hash, (uint8_t)cell->wide);
  hash_bool(hash, cell->is_protected);
  hash_byte(hash, (uint8_t)cell->semantic);
  hash_bool(hash, cell->hyperlink);
  hash_style(hash, &cell->style);
  hash_u32(hash, cell->graphemes == NULL ? 0 : cell->grapheme_count - 1);
  if (cell->graphemes == NULL) return;
  for (uint32_t index = 1; index < cell->grapheme_count; index++) hash_u32(hash, cell->graphemes[index]);
}

static uint64_t state_digest(Screen *screen) {
  uint64_t hash = FNV_OFFSET;
  hash_u32(&hash, screen->columns);
  hash_u32(&hash, screen->row_count);
  hash_byte(&hash, (uint8_t)screen->screen);
  hash_rgb(&hash, screen->colors.background);
  hash_rgb(&hash, screen->colors.foreground);
  hash_bool(&hash, screen->colors.cursor_has_value);
  if (screen->colors.cursor_has_value) hash_rgb(&hash, screen->colors.cursor);
  for (unsigned index = 0; index < 256; index++) hash_rgb(&hash, screen->colors.palette[index]);
  hash_u32(&hash, screen->cursor_x);
  hash_u32(&hash, screen->cursor_y);
  hash_bool(&hash, screen->pending_wrap);
  hash_bool(&hash, screen->cursor.viewport_has_value);
  if (screen->cursor.viewport_has_value) {
    hash_u32(&hash, screen->cursor.viewport_x);
    hash_u32(&hash, screen->cursor.viewport_y);
    hash_bool(&hash, screen->cursor.wide_tail);
  }
  hash_bool(&hash, screen->cursor.visible);
  hash_bool(&hash, screen->cursor.blinking);
  hash_bool(&hash, screen->cursor.password_input);
  hash_byte(&hash, (uint8_t)screen->cursor.visual_style);
  hash_style(&hash, &screen->cursor_style);
  screen_rewind(screen);
  bool wraps = false, continues = false;
  while (screen_next_row(screen, &wraps, &continues)) {
    hash_bool(&hash, wraps);
    hash_bool(&hash, continues);
    Cell cell;
    while (screen_next_cell(screen, &cell)) {
      hash_cell(&hash, &cell);
      free(cell.graphemes);
    }
  }
  uint64_t digest = FNV_OFFSET;
  for (unsigned index = 0; index < 8; index++) hash_byte(&digest, (uint8_t)(hash >> (index * 8)));
  return digest;
}

/* The snapshot: the portable form of the viewport, as JSON. */
static void write_rgb(FILE *file, GhosttyColorRgb color) {
  fprintf(file, "[%u,%u,%u]", color.r, color.g, color.b);
}

static void write_color(FILE *file, GhosttyStyleColor color) {
  if (color.tag == GHOSTTY_STYLE_COLOR_PALETTE) {
    fprintf(file, "[1,%u]", color.value.palette);
  } else if (color.tag == GHOSTTY_STYLE_COLOR_RGB) {
    fprintf(file, "[2,%u,%u,%u]", color.value.rgb.r, color.value.rgb.g, color.value.rgb.b);
  } else {
    fputs("[0]", file);
  }
}

static void write_cell(FILE *file, const Cell *cell) {
  fprintf(file, "[[%" PRIu32, cell->codepoint);
  for (uint32_t index = 1; cell->graphemes != NULL && index < cell->grapheme_count; index++) {
    fprintf(file, ",%" PRIu32, cell->graphemes[index]);
  }
  fprintf(file, "],%d,", cell->wide == GHOSTTY_CELL_WIDE_NARROW ? 1 : cell->wide == GHOSTTY_CELL_WIDE_WIDE ? 2 : 0);
  write_color(file, cell->style.fg_color);
  fputc(',', file);
  /* A cell that holds only a background keeps its color in the cell, not in the style. */
  GhosttyStyleColor background = cell->style.bg_color;
  if (cell->tag == GHOSTTY_CELL_CONTENT_BG_COLOR_PALETTE) {
    background.tag = GHOSTTY_STYLE_COLOR_PALETTE;
    background.value.palette = cell->background_index;
  } else if (cell->tag == GHOSTTY_CELL_CONTENT_BG_COLOR_RGB) {
    background.tag = GHOSTTY_STYLE_COLOR_RGB;
    background.value.rgb = cell->background_rgb;
  }
  write_color(file, background);
  fputc(',', file);
  write_color(file, cell->style.underline_color);
  fprintf(file, ",%u,%u,%s]", (unsigned)(cell->style.flags & 0xffu), (unsigned)GHOSTTY_STYLE_UNDERLINE(cell->style),
          cell->hyperlink ? "true" : "false");
}

static void write_snapshot(Screen *screen, const char *path) {
  FILE *file = fopen(path, "wb");
  if (file == NULL) fail("cannot write the snapshot");
  fprintf(file, "{\"schema\":\"termsplit.vt-portable-viewport.v1\",\"columns\":%u,\"rows\":%u,\"screen\":%u,",
          screen->columns, screen->row_count, (unsigned)screen->screen);
  fprintf(file, "\"history\":%zu,\"cursor\":[%u,%u,%s,%s],\"colors\":{\"foreground\":", screen->scrollback,
          screen->cursor_x, screen->cursor_y, screen->cursor.visible ? "true" : "false",
          screen->pending_wrap ? "true" : "false");
  write_rgb(file, screen->colors.foreground);
  fputs(",\"background\":", file);
  write_rgb(file, screen->colors.background);
  fputs(",\"cursor\":", file);
  if (screen->colors.cursor_has_value) {
    write_rgb(file, screen->colors.cursor);
  } else {
    fputs("null", file);
  }
  fputs(",\"palette\":[", file);
  for (unsigned index = 0; index < 256; index++) {
    if (index != 0) fputc(',', file);
    write_rgb(file, screen->colors.palette[index]);
  }
  fputs("]},\"grid\":[", file);
  screen_rewind(screen);
  bool wraps = false, continues = false;
  for (unsigned y = 0; screen_next_row(screen, &wraps, &continues); y++) {
    fprintf(file, "%s[%s,[", y == 0 ? "" : ",", wraps ? "true" : "false");
    Cell cell;
    for (unsigned x = 0; screen_next_cell(screen, &cell); x++) {
      if (x != 0) fputc(',', file);
      write_cell(file, &cell);
      free(cell.graphemes);
    }
    fputs("]]", file);
  }
  fputs("]}", file);
  if (fclose(file) != 0) fail("cannot write the snapshot");
}

static uint8_t *read_file(const char *path, size_t *length) {
  FILE *file = fopen(path, "rb");
  if (file == NULL) fail("cannot open an input");
  if (fseek(file, 0, SEEK_END) != 0) fail("cannot read an input");
  const long end = ftell(file);
  if (end <= 0) fail("an input is empty");
  if (fseek(file, 0, SEEK_SET) != 0) fail("cannot read an input");
  *length = (size_t)end;
  uint8_t *bytes = malloc(*length);
  if (bytes == NULL) fail("out of memory");
  if (fread(bytes, 1, *length, file) != *length) fail("cannot read an input");
  fclose(file);
  return bytes;
}

static size_t parse_number(const char *text, size_t least, size_t most) {
  char *end = NULL;
  errno = 0;
  const uintmax_t value = strtoumax(text, &end, 10);
  if (errno != 0 || end == text || *end != '\0' || value < least || value > most) {
    fprintf(stderr, "ghostty VT benchmark: invalid number: %s\n", text);
    exit(2);
  }
  return (size_t)value;
}

/* The value of --name=value, or NULL when the argument is another option. */
static const char *option(const char *argument, const char *name) {
  const size_t length = strlen(name);
  return strncmp(argument, name, length) == 0 && argument[length] == '=' ? argument + length + 1 : NULL;
}

static Options parse_options(int argc, char **argv) {
  Options options = {.history = "bounded-10000", .columns = 120, .rows = 80, .chunk = 1024, .iterations = 1};
  for (int index = 1; index < argc; index++) {
    const char *value = NULL;
    if ((value = option(argv[index], "--corpus")) != NULL) {
      options.corpus = value;
    } else if ((value = option(argv[index], "--prefill-file")) != NULL) {
      options.prefill = value;
    } else if ((value = option(argv[index], "--history")) != NULL) {
      options.history = value;
    } else if ((value = option(argv[index], "--snapshot-path")) != NULL) {
      options.snapshot = value;
    } else if ((value = option(argv[index], "--columns")) != NULL) {
      options.columns = parse_number(value, 1, UINT16_MAX);
    } else if ((value = option(argv[index], "--rows")) != NULL) {
      options.rows = parse_number(value, 1, UINT16_MAX);
    } else if ((value = option(argv[index], "--chunk-bytes")) != NULL) {
      options.chunk = parse_number(value, 1, SIZE_MAX);
    } else if ((value = option(argv[index], "--frame-every-bytes")) != NULL) {
      options.frame_every = parse_number(value, 1, SIZE_MAX / 2);
    } else if ((value = option(argv[index], "--iterations")) != NULL) {
      options.iterations = parse_number(value, 1, SIZE_MAX);
    } else if (strcmp(argv[index], "--read-cells") == 0) {
      options.read_cells = true;
    } else {
      fprintf(stderr, "ghostty VT benchmark: unknown option: %s\n", argv[index]);
      exit(2);
    }
  }
  if (options.corpus == NULL) fail("missing --corpus=FILE");
  return options;
}

/* A terminal with the scrollback limit of --history: zero, or bounded-N with N rows. */
static GhosttyTerminal new_terminal(const Options *options) {
  GhosttyTerminal terminal = NULL;
  check(ghostty_terminal_new(NULL, &terminal, (uint16_t)options->columns, (uint16_t)options->rows), "new terminal");
  size_t lines = 0;
  /* Without a byte limit the row limit alone decides. A NULL byte limit would restore the default of one page. */
  size_t bytes = SIZE_MAX;
  if (strncmp(options->history, "bounded-", 8) == 0) {
    lines = parse_number(options->history + 8, 1, SIZE_MAX);
  } else if (strcmp(options->history, "zero") == 0) {
    bytes = 0;
  } else {
    fail("--history must be zero or bounded-N");
  }
  check(ghostty_terminal_set(terminal, GHOSTTY_TERMINAL_OPT_SCROLLBACK_MAX_BYTES, &bytes), "scrollback byte limit");
  check(ghostty_terminal_set(terminal, GHOSTTY_TERMINAL_OPT_SCROLLBACK_MAX_LINES, lines == 0 ? NULL : &lines),
        "scrollback row limit");
  return terminal;
}

/* Prints the file of the libghostty-vt that this program loaded, so that the harness can check it. */
static void print_library_path(void) {
  Dl_info image = {0};
  if (dladdr((const void *)(uintptr_t)&ghostty_terminal_new, &image) == 0 || image.dli_fname == NULL) {
    fail("cannot find the loaded libghostty-vt");
  }
  puts(image.dli_fname);
}

typedef struct {
  GhosttyRenderStateRowIterator rows;
  GhosttyRenderStateRowCells cells;
  /* Takes what was read, so that the compiler keeps the reads. */
  volatile uint64_t sum;
} Reader;

/* The raw cells come as one view of a row. That is the fastest way through this API; its functions that go from
 * cell to cell are slower. */
static void read_changed(Reader *reader, GhosttyRenderState state) {
  check(ghostty_render_state_get(state, GHOSTTY_RENDER_STATE_DATA_ROW_ITERATOR, &reader->rows), "row iterator");
  uint64_t sum = 0;
  uint16_t y = 0;
  while (ghostty_render_state_row_iterator_next_dirty(reader->rows, &y)) {
    GhosttyCellsView row;
    check(ghostty_render_state_row_get(reader->rows, GHOSTTY_RENDER_STATE_ROW_DATA_CELLS_RAW, &row), "raw cells");
    uint16_t last = 0;
    bool selectable = false;
    for (size_t x = 0; x < row.len; x++) {
      uint16_t id = 0;
      ghostty_cell_get(row.ptr[x], GHOSTTY_CELL_DATA_STYLE_ID, &id);
      sum += row.ptr[x];
      if (id != 0 && id != last) {
        if (!selectable) {
          check(ghostty_render_state_row_get(reader->rows, GHOSTTY_RENDER_STATE_ROW_DATA_CELLS, &reader->cells), "cells");
          selectable = true;
        }
        GhosttyStyle style;
        check(ghostty_render_state_row_cells_select(reader->cells, (uint16_t)x), "select cell");
        check(ghostty_render_state_row_cells_get(reader->cells, GHOSTTY_RENDER_STATE_ROW_CELLS_DATA_STYLE, &style), "style");
        sum += style.flags;
      }
      last = id;
    }
  }
  reader->sum += sum;
}

int main(int argc, char **argv) {
  if (argc == 2 && strcmp(argv[1], "--library-path") == 0) {
    print_library_path();
    return 0;
  }
  const Options options = parse_options(argc, argv);
  size_t input_bytes = 0, prefill_bytes = 0;
  uint8_t *input = read_file(options.corpus, &input_bytes);
  uint8_t *prefill = options.prefill == NULL ? NULL : read_file(options.prefill, &prefill_bytes);
  const size_t every = options.frame_every;
  Reader reader = {0};
  if (options.read_cells) {
    check(ghostty_render_state_row_iterator_new(NULL, &reader.rows), "row iterator");
    check(ghostty_render_state_row_cells_new(NULL, &reader.cells), "row cells");
  }
  GhosttyTerminal terminal = NULL;
  uint64_t elapsed_ns = 0;
  for (size_t iteration = 0; iteration < options.iterations; iteration++) {
    if (terminal != NULL) ghostty_terminal_free(terminal);
    terminal = new_terminal(&options);
    if (prefill != NULL) ghostty_terminal_vt_write(terminal, prefill, prefill_bytes);
    GhosttyRenderState state = NULL;
    if (every != 0) check(ghostty_render_state_new(NULL, &state), "render state");
    const uint64_t started = monotonic_nanos();
    for (size_t at = 0; at < input_bytes;) {
      size_t end = input_bytes - at < options.chunk ? input_bytes : at + options.chunk;
      if (every != 0 && end > (at / every + 1) * every) end = (at / every + 1) * every;
      ghostty_terminal_vt_write(terminal, input + at, end - at);
      at = end;
      if (every != 0 && (at % every == 0 || at == input_bytes)) {
        check(ghostty_render_state_update(state, terminal), "render state update");
        if (options.read_cells) read_changed(&reader, state);
        check(ghostty_render_state_clean(state), "render state clean");
      }
    }
    elapsed_ns += monotonic_nanos() - started;
    if (every != 0) ghostty_render_state_free(state);
  }

  Screen screen;
  screen_open(&screen, terminal);
  if (options.snapshot != NULL) write_snapshot(&screen, options.snapshot);
  printf("{\"schema\":\"termsplit.vt-adapter.v1\",\"engine\":\"ghostty\",\"columns\":%zu,\"rows\":%zu,"
         "\"chunk_bytes\":%zu,\"input_bytes\":%zu,\"processed_bytes\":%" PRIuMAX ",\"iterations\":%zu,"
         "\"elapsed_ns\":%" PRIu64 ",\"state_hash\":\"%016" PRIx64 "\"}\n",
         options.columns, options.rows, options.chunk, input_bytes, (uintmax_t)input_bytes * options.iterations,
         options.iterations, elapsed_ns, state_digest(&screen));
  screen_close(&screen);
  ghostty_terminal_free(terminal);
  ghostty_render_state_row_cells_free(reader.cells);
  ghostty_render_state_row_iterator_free(reader.rows);
  free(prefill);
  free(input);
  return 0;
}
