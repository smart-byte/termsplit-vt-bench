#!/usr/bin/env bash
# Builds the libghostty-vt revision pinned in references.json and prints the variables that run.py needs.
#
#   benchmarks/vt/build-ghostty.sh SOURCE_DIR PREFIX_DIR
#
# SOURCE_DIR is created (or reused when it is a clean checkout of the pinned revision). PREFIX_DIR receives the
# installed library. Zig must be the version named in references.json; set ZIG to its path if it is not on PATH.
set -euo pipefail

here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source_dir="${1:?usage: build-ghostty.sh SOURCE_DIR PREFIX_DIR}"
prefix="${2:?usage: build-ghostty.sh SOURCE_DIR PREFIX_DIR}"
zig="${ZIG:-zig}"

revision="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["ghostty"]["revision"])' "$here/references.json")"
zig_version="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["ghostty"]["zig"])' "$here/references.json")"
# The CPU model is the one that the Blood engine targets on Apple silicon (apple-m1, as the Blood defaults name it);
# rustc's target for aarch64-apple-darwin uses the same model for Alacritty. Other platforms have no matching entry.
cpu="$(python3 -c 'import json,sys; c=json.load(open(sys.argv[1]))["ghostty"]["cpu"]; print(c.get(sys.argv[2], c["default"]))' "$here/references.json" "$(uname -s)-$(uname -m)")"

actual_zig="$("$zig" version)"
if [ "$actual_zig" != "$zig_version" ]; then
    echo "need Zig $zig_version, found $actual_zig (set ZIG to the right binary)" >&2
    exit 2
fi

case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) target=aarch64-macos ;;
    Darwin-x86_64) target=x86_64-macos ;;
    Linux-x86_64) target=x86_64-linux-gnu ;;
    Linux-aarch64) target=aarch64-linux-gnu ;;
    *) echo "no build target configured for $(uname -s)-$(uname -m)" >&2; exit 2 ;;
esac

mkdir -p "$source_dir"
if [ ! -d "$source_dir/.git" ]; then
    git -C "$source_dir" init -q
    git -C "$source_dir" remote add origin https://github.com/ghostty-org/ghostty
fi
git -C "$source_dir" fetch -q --depth 1 origin "$revision"
git -C "$source_dir" checkout -q --detach "$revision"
if [ -n "$(git -C "$source_dir" status --porcelain)" ]; then
    echo "$source_dir has local changes; use a clean checkout" >&2
    exit 2
fi

(cd "$source_dir" && "$zig" build -Demit-lib-vt=true -Demit-xcframework=false \
    -Doptimize=ReleaseFast "-Dtarget=$target" "-Dcpu=$cpu" --prefix "$prefix")

echo "export TS_VT_GHOSTTY_PREFIX=$prefix"
echo "export TS_VT_GHOSTTY_SOURCE=$source_dir"
echo "# zig $actual_zig, revision $revision, target $target, cpu $cpu"
