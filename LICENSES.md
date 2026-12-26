# Licenses

The code of this repository is MIT (`LICENSE`): the harness, the adapters and the bench driver. The inputs in
`benchmarks/vt/corpus/` are not ours. They keep the licenses of the projects that they come from:

| Corpus files (prefix) | Source | License | License text in `benchmarks/vt/licenses/` |
|---|---|---|---|
| `alacritty_` (7 recordings with their golden grids) | [`alacritty_terminal/tests/ref`](https://github.com/alacritty/alacritty/tree/407c3980a89f5e938d0bc3facfa2222fe0af2a79/alacritty_terminal/tests/ref) of Alacritty, by its contributors; unchanged | Apache-2.0; the repository has an MIT text too | `alacritty-LICENSE-APACHE`, `alacritty-LICENSE-MIT` |
| `vtebench_` (12 workloads) | output of the scripts in [`benchmarks`](https://github.com/alacritty/vtebench/tree/ead80032e57dee2e75f0b51f2ea67528647d9944/benchmarks) of vtebench, by its contributors; repeated, with CR LF as a terminal gets it | MIT or Apache-2.0 | `vtebench-LICENSE-APACHE`, `vtebench-LICENSE-MIT` |
| `ghostty_` (4 generated streams) | output of [`ghostty-gen styled`](https://github.com/ghostty-org/ghostty/blob/7fd93e09ca6cbca7c4c4c0dbf2817ca49a82a2a4/src/synthetic/cli/Styled.zig) of Ghostty, copyright 2024 Mitchell Hashimoto, Ghostty contributors | MIT | `ghostty-LICENSE` |
| `kitty_` (3 trials) | output of [`kitten __benchmark__`](https://github.com/kovidgoyal/kitty/blob/v0.47.2/tools/cmd/benchmark/main.go) of kitty 0.47.2, by Kovid Goyal; it contains text and escape sequences from that file | GPL-3.0 | `kitty-LICENSE` |

The two MIT texts of Alacritty and vtebench name no copyright holder; they are copies of the originals.

The recordings of Alacritty and the editor session of vtebench (`vtebench_medium_cells`, `vtebench_sync_medium_cells`)
were made on the computers of their authors. The first contain names, login names, mail addresses and paths of these
people, the second a web address and a path, as published in the two projects. We keep the bytes as they are, so
that everyone can compare them with the originals.

The engines are not part of this repository. The harness downloads Alacritty, `build-ghostty.sh` fetches Ghostty, and you
name a checkout of TermSplit VT. Each has its own license.
