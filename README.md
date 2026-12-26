# VT benchmarks

How fast do terminal engines process what programs print? This suite replays the same bytes through
[TermSplit VT](https://github.com/smart-byte/termsplit-vt), [libghostty-vt](https://github.com/ghostty-org/ghostty)
and [alacritty_terminal](https://github.com/alacritty/alacritty). Before it measures anything, it checks that the
engines end up with the same screen.

We make TermSplit VT. That is why all 26 inputs come from other projects, why the other two engines are built from
pinned revisions with the release settings of their own projects, and why you can repeat every number yourself.

<!-- RESULTS -->

## Results

Apple M3 Max, macOS-27.3.1-arm64-arm-64bit-Mach-O, 2026-12-30. MiB/s of each input in the mode `stream`. A star marks an engine that ends up with another screen than TermSplit VT.

| Input | TermSplit VT | libghostty-vt | Alacritty |
|---|---:|---:|---:|
| alacritty_fish_cc | 714 | 185 | 198 |
| alacritty_tmux_git_log | 835 | 210 | 158 |
| alacritty_tmux_htop | 1249 | 305 | 202 |
| alacritty_vim_24bitcolors_bce | 1218 | 284 | 228 |
| alacritty_vim_large_window_scroll | 1119 | 291 | 222 |
| alacritty_vim_simple_edit | 922 | 166 | 217 |
| alacritty_zsh_tab_completion | 600 | 99 | 154 |
| vtebench_cursor_motion | 1314 | 386 | 270 |
| vtebench_dense_cells | 1304 | 418 | 277 * |
| vtebench_light_cells | 9193 | 2326 | 253 |
| vtebench_medium_cells | 952 | 267 | 200 * |
| vtebench_scrolling | 1457 | 117 | 65 |
| vtebench_scrolling_bottom_region | 3094 | 100 | 165 |
| vtebench_scrolling_bottom_small_region | 3934 | 112 | 38 |
| vtebench_scrolling_fullscreen | 5261 | 2365 | 246 |
| vtebench_scrolling_top_region | 2291 | 100 | 21 |
| vtebench_scrolling_top_small_region | 2999 | 111 | 39 |
| vtebench_sync_medium_cells | 903 | 270 | 182 * |
| vtebench_unicode | 2260 | 1179 | 303 * |
| ghostty_mixed | 242 | 108 | 103 * |
| ghostty_plain | 4186 | 1092 | 195 |
| ghostty_styled_ascii | 585 | 245 | 168 |
| ghostty_unicode | 472 | 224 | 112 |
| kitty_ascii | 1324 | 625 | 185 * |
| kitty_unicode | 1252 | 770 | 249 * |
| kitty_csi | 491 | 217 | 99 |

The second engine's time divided by the first engine's: the geometric mean of the inputs with equal screens, with the smallest and the largest value.

| | `stream` | `stream-4k` | `stream-64k` | `capture` |
|---|---:|---:|---:|---:|
| Alacritty and libghostty-vt | 0.5× (0.1 to 1.7, 19 inputs) | 0.5× (0.1 to 1.6, 19 inputs) | 0.5× (0.1 to 1.7, 19 inputs) | - |
| TermSplit VT and Alacritty | 11.4× (3.5 to 111.9, 19 inputs) | 13.9× (3.5 to 297.3, 19 inputs) | 10.9× (3.6 to 99.5, 19 inputs) | - |
| TermSplit VT and libghostty-vt | 4.6× (1.6 to 35.0) | 5.4× (1.7 to 73.1) | 4.5× (1.7 to 22.2) | 3.8× (1.3 to 30.1) |

Shared library: TermSplit VT 1.8 MB, libghostty-vt 2.3 MB.

`results/summary.md` has all modes with their intervals, `results/summary.json` also the hashes of the builds.

### Both through C

The table above calls TermSplit VT from Blood and libghostty-vt from C. A run of its own (2026-12-31, 11 rounds) calls both through their C libraries. MiB/s, geometric mean of the inputs, and how often TermSplit VT is faster:

| | TermSplit VT | libghostty-vt | Ratio | Faster |
|---|---:|---:|---:|---:|
| Input only, TermSplit VT from Blood | 1293 | 277 | 4.7× (1.6 to 35.1) | 26 of 26 |
| Input only, both through C | 1231 | 277 | 4.4× (1.6 to 32.0) | 26 of 26 |
| Every changed cell read, both through C | 241 | 183 | 1.3× (0.4 to 5.2) | 18 of 26 |

For the input, the way of the call matters little: it is one call per KiB. Reading the screen is different. `tsvt_read_row` writes each cell out with its colors resolved, and libghostty-vt hands out its packed cells as they are, to be decoded by the caller. On inputs of mostly plain text, libghostty-vt is then the faster one. `results/c-library.json` has every input.

<!-- /RESULTS -->

## Run it

You need macOS or Linux, git, Python 3.9 or newer and a C compiler. The engines need
[Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25) (TermSplit VT),
[Zig 0.17.0](https://ziglang.org/download/) (libghostty-vt) and Cargo (Alacritty). Their sources come from GitHub and
crates.io. Run this in the folder of this README. For TermSplit VT, it checks out the pinned commit, which has the
engine sources of the run above:

```sh
git clone https://github.com/smart-byte/termsplit-vt target/engine
git -C target/engine checkout 9fce6033a6b561e799930e1a2a2530850a471c90
export TS_VT_SOURCE=$PWD/target/engine/blood TS_VT_BLOOD=/path/to/blood
```

For libghostty-vt, this fetches the pinned revision into the first folder and installs into the second:

```sh
export TS_VT_GHOSTTY_SOURCE=$PWD/target/ghostty TS_VT_GHOSTTY_PREFIX=$PWD/target/ghostty-prefix
ZIG=/path/to/zig benchmarks/vt/build-ghostty.sh "$TS_VT_GHOSTTY_SOURCE" "$TS_VT_GHOSTTY_PREFIX"
```

First see with four inputs and three samples whether everything works. The second command is the run above, with every
input and 11 samples:

```sh
python3 benchmarks/vt/run.py --quick
python3 benchmarks/vt/run.py --full --out DIR
```

This is the comparison through both C libraries:

```sh
python3 benchmarks/vt/compare-c.py --out DIR
```

`run.py` downloads and builds Alacritty itself. Without Blood, `--engines ghostty,alacritty` runs the other two engines.
For single inputs or modes, use the harness behind it: `python3 scripts/termsplit-vt-external-benchmark.py --help`.

The result is `summary.md`, and `summary.json` with every number, the machine, its load and the hashes of all builds.
A run refuses to start on a busy machine; `--allow-busy` runs anyway and says so in the summary. Before you quote a
result, check that its summary has no warnings.

## The inputs

| Inputs | What they are | Where they come from |
|---|---|---|
| 7 `alacritty_*` | recorded sessions of fish, htop, tmux, vim and zsh | Alacritty's reference tests, unchanged |
| 12 `vtebench_*` | dense cells, cursor motion, scrolling, Unicode and more | what the scripts of vtebench write to a terminal of 120×80, repeated up to at least 1 MiB |
| 4 `ghostty_*` | 4 MiB of plain, styled, Unicode and mixed lines | Ghostty's generator, `ghostty-gen styled`, with seed 42; the manifest has its arguments |
| 3 `kitty_*` | text, Unicode text and escape sequences | `kitten __benchmark__` of kitty 0.47.2 |

`benchmarks/vt/manifest.json` has the source, the size and the SHA-256 of each input. You can check them against the
originals:

```sh
python3 benchmarks/vt/check-inputs.py
```

It downloads the pinned archives of Alacritty and vtebench, runs the scripts of vtebench in a pseudo terminal (they need
bash, ps, seq, tput and tr) and compares every byte. With `--ghostty "$TS_VT_GHOSTTY_SOURCE" --zig /path/to/zig` it also
compares the four inputs of Ghostty. They were made with an older revision, and the generator of the pinned one still
writes the same bytes. The three of kitty cannot be made again, because its benchmark draws the text at random; a run of
your own gives the same kind of text.

## What is measured

Each input gives MiB/s per engine and, for each pair of engines, the ratio of their times. A run has four modes:

- `stream`: the engine gets the input in pieces of 1 KiB.
- `stream-4k` and `stream-64k`: the same with pieces of 4 KiB and 64 KiB.
- `capture`: pieces of 1 KiB, and after every 16 KiB and at the end a copy of the rows that changed, as a renderer on
  another thread needs it. For libghostty-vt that is `ghostty_render_state_update` and `ghostty_render_state_clean`; for
  TermSplit VT it is `Terminal.update` and `read_row`, with the styles and all characters of each row. Alacritty has no
  such copy, its renderer borrows the grid, so it is not part of this mode.

The summary has the geometric mean of each mode, over the inputs on which two engines agree, and the size of the
shared libraries of TermSplit VT and libghostty-vt.

`compare-c.py` calls both engines through their C libraries, in the modes `stream` and `cells`. In `cells` the program
reads every cell of the changed rows after each 16 KiB: with `tsvt_read_row` from TermSplit VT, and from libghostty-vt with
its view of the raw cells, plus the style wherever it changes within a row. That is the fastest way that its header offers.

## How it is measured

- A sample is a new process. It loads the input, creates a terminal, and measures only the replay. Creating the
  terminal, its setup bytes (a filled scrollback, for example) and reading the final state are not timed.
- Every sample replays the input often enough that the fastest engine needs 100 ms, each time into a fresh terminal, but
  at most 8,192 times. A recording of a few hundred bytes is therefore measured for less than 100 ms. Inputs with setup
  bytes are replayed less often if a process would otherwise run longer than about 1.5 seconds.
- Engines never run at the same time. Two rounds warm up, 11 are measured, and the order of the engines changes from
  round to round.
- A ratio is the median over the rounds. Its interval is a 95 % bootstrap interval of these rounds (3,000 resamples). It
  says how steady this run was, not how the engines compare on other machines or inputs.
- All programs start from paths of the same length and with the same small environment, whose size changes from round
  to round. Both decide where the stack begins, and an unlucky place can slow down a program by more than 10 %.
- On Apple silicon all engines are built for the same processor model, `apple-m1`. libghostty-vt is built with
  `ReleaseFast`, which leaves out Zig's safety checks. TermSplit VT keeps the bounds check of every access and uses
  wrapping arithmetic in its hot functions. Alacritty is built with its own release profile and has Kitty's keyboard
  protocol switched on, as the Alacritty application does.
- During a synchronized update (mode 2026) Alacritty collects the bytes and applies them at its end. The other two apply
  them at once and leave it to the renderer to wait. The time of all three contains the whole work.

## When two engines count as equal

Before the timing, every engine replays up to ten prefixes of each input, from 1 byte to all of them. It does so in
pieces of 1 KiB, in one piece and byte by byte, and must end in the same state each time. Then the engines are compared
at each prefix: text and widths of the cells, colors and attributes, the presence of links, the cursor, wrapped rows,
the active screen, the colors that the program set and the number of scrollback rows. Alacritty is also checked against
the golden grids of its own tests, and the other two against each other with a digest of more of their state. In the
other modes each engine must end in the state that it had with pieces of 1 KiB.

All terminals begin with the default colors of Ghostty (`benchmarks/vt/default-colors.json`). TermSplit VT gets them as
its theme. The library of Alacritty has no default colors, so its adapter reports these.

A pair of engines that disagrees anywhere keeps its times in the tables, marked as "diagnostic only", and does not
count in the means. One rule is softer: libghostty-vt drops scrollback in whole pages, so it can keep fewer rows than
the limit allows. Up to 5 % fewer are accepted. That favors libghostty-vt, which then has less to keep.

Alacritty differs on seven inputs:

- `vtebench_dense_cells` uses color indexes up to 355.
  [vte](https://github.com/alacritty/vte/blob/v0.15.0/src/ansi.rs#L1937), Alacritty's parser, ignores those above 255. The
  other two [cut them to 8 bits](https://github.com/ghostty-org/ghostty/blob/44d45fd828674ec65077366c9aa725a7e4741c71/src/terminal/sgr.zig#L455).
- `vtebench_unicode` contains the soft hyphen U+00AD. It has no width in Alacritty and a width of 1 in the other two.
- `vtebench_medium_cells` and `vtebench_sync_medium_cells` are recordings of vim. Text, colors and cursor are equal at
  the end, but not which rows are marked as wrapped. When the row below a wrapped one is deleted, Ghostty and TermSplit
  VT [take the mark away](https://github.com/ghostty-org/ghostty/blob/44d45fd828674ec65077366c9aa725a7e4741c71/src/terminal/Terminal.zig#L3703),
  and Alacritty leaves it. Alacritty keeps the mark in the last cell, where the next character that is printed there
  removes it, and the other two keep it in the row.
- `kitty_ascii` and `kitty_unicode` write a line feed after the last column. In Alacritty the next character still
  [wraps](https://github.com/alacritty/alacritty/blob/407c3980a89f5e938d0bc3facfa2222fe0af2a79/alacritty_terminal/src/term/mod.rs#L1423);
  the other two engines forget the pending wrap.
- `ghostty_mixed` has multi-byte characters that are cut by the end of a piece. vte 0.15.0 then loses bytes, so the
  result depends on the size of the pieces. That is [repaired in vte](https://github.com/alacritty/vte/commit/80d98771184e0c159f47cd899e4ba15896d3bbd0),
  but not yet in a release.

## Limits

- These are 26 inputs on one machine. They are not a sample of what people do in a terminal, and they say nothing about
  drawing, fonts or the delay of a key press.
- Equal state here means equal in the parts listed above. Targets of links, the text of the scrollback, the inactive
  screen, modes and replies are not compared.
- Compare ratios of one run, not MiB/s of different runs. They depend on the machine, its load and the compilers.

## Add an engine

An engine takes part through a small program, its adapter. It gets `--corpus=FILE`, `--columns=N`, `--rows=N`,
`--history=zero` or `--history=bounded-N` (rows of scrollback), `--chunk-bytes=N` and `--iterations=N`, for some inputs
`--prefill-file=FILE`, for the check `--snapshot-path=FILE`, and for `capture` `--frame-every-bytes=N`. It prints one
JSON line. `scripts/benchmarks/ghostty-vt-benchmark.c` is a complete example in C. `invoke()` in
`scripts/benchmarks/vt_external.py` passes two more: `--theme=FILE`, the default colors, to TermSplit VT, and
`--check-grid=FILE`, a golden grid, to Alacritty.

1. Pin the engine's source in `benchmarks/vt/references.json`.
2. Write the adapter. In `scripts/benchmarks/vt_external.py` add its files to `HARNESS_FILES` and the engine to
   `ENGINES`, `PAIRS` and `build()`.
3. Run `python3 -m unittest discover -s scripts/benchmarks -p 'test_*.py'`, then `run.py --quick`.

## Versions

| Engine | Source | Built with |
|---|---|---|
| TermSplit VT | `smart-byte/termsplit-vt`, commit `9fce6033a6b561e799930e1a2a2530850a471c90` | Blood 0.0.25 |
| libghostty-vt | `ghostty-org/ghostty`, commit `44d45fd828674ec65077366c9aa725a7e4741c71` | Zig 0.17.0, `ReleaseFast` |
| alacritty_terminal | `alacritty/alacritty`, commit `407c3980a89f5e938d0bc3facfa2222fe0af2a79` | Cargo, `--locked --release` |

The results here were measured before the repository of TermSplit VT had this commit. The engine itself, the folder
`blood/tsvt`, is the same in it. Other files of `blood/` have changed, so the hash in `results/summary.json`
(`engine_tree_sha256`) is not that of the commit.

## Credits and licenses

This suite exists because others published theirs. Thank you to the contributors of
[Alacritty](https://github.com/alacritty/alacritty) and [vtebench](https://github.com/alacritty/vtebench), to Mitchell
Hashimoto and the contributors of [Ghostty](https://github.com/ghostty-org/ghostty), and to Kovid Goyal and the
contributors of [kitty](https://github.com/kovidgoyal/kitty).

The code of this repository is MIT (`LICENSE`). The inputs keep the licenses of the projects that they come from; the
three of kitty are GPL-3.0. `LICENSES.md` lists them. The recordings contain names, mail addresses and paths of the
people who made them, as Alacritty and vtebench publish them.
