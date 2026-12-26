#!/usr/bin/env python3
"""Compare TermSplit VT and libghostty-vt with both called through their C libraries.

    python3 benchmarks/vt/compare-c.py --out DIR    every input, 11 rounds; DIR must not exist
    python3 benchmarks/vt/compare-c.py --quick      four inputs, three rounds: a smoke test

run.py calls TermSplit VT from Blood. This adds the same replay through its C library, to show what that costs. It needs
the build inputs of run.py for these two engines. The changed rows are read to the last cell here, on both sides, while
the mode `capture` of run.py leaves them in the copy that each engine makes.
"""
import argparse
import datetime
import json
import pathlib
import statistics
import sys
import tempfile

import run

vt = run.vt
ADAPTER = run.ROOT / 'scripts/benchmarks/tsvt-c-benchmark.c'
SCHEMA = 'termsplit.vt-c-comparison.v1'
# How each program is called: the engine that it reports, its key in the builds, and its options for the mode `cells`.
PROGRAMS = {
    'tsvt-blood': ('tsvt', 'tsvt', None),
    'tsvt-c': ('tsvt', 'tsvt-c', ()),
    'ghostty-c': ('ghostty', 'ghostty', ('--read-cells',)),
}
# `stream` feeds the input in pieces of 1 KiB. `cells` also reads every cell of the changed rows after each 16 KiB.
MODES = ('stream', 'cells')
RATIOS = {'stream': (('tsvt-blood', 'ghostty-c'), ('tsvt-c', 'ghostty-c'), ('tsvt-c', 'tsvt-blood')),
          'cells': (('tsvt-c', 'ghostty-c'),)}


def programs(mode):
    return [name for name, (_, _, cells) in PROGRAMS.items() if mode == 'stream' or cells is not None]


def build():
    info = vt.build(('tsvt', 'ghostty'))
    library = pathlib.Path(info['tsvt_library']['path'])
    binary = vt.TARGET / 'tsvt-c-benchmark'
    vt.checked(['cc', '-O3', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-I' + str(library.parent), ADAPTER, library,
                '-Wl,-rpath,' + str(library.parent), '-o', binary])
    info['engines']['tsvt-c'] = vt.artifact(binary)
    return info


def replay(info, name, case, mode, iterations=1, round_index=0, snapshot=None):
    """Runs one program and returns the nanoseconds of one replay."""
    engine, key, cells = PROGRAMS[name]
    args = [info['engines'][key]['path'], '--corpus=' + case['input_path'], f"--columns={case['columns']}",
            f"--rows={case['rows']}", '--history=' + case['history'], f"--chunk-bytes={case['chunk']}", f'--iterations={iterations}']
    if 'setup_path' in case:
        args.append('--prefill-file=' + case['setup_path'])
    if mode == 'cells':
        args += [f'--frame-every-bytes={vt.CAPTURE_BYTES}', *cells]
    if snapshot:
        args.append(f'--snapshot-path={snapshot}')
    value = json.loads(vt.checked(args, env=vt.measurement_environment(round_index), timeout=240).stdout)
    if value['engine'] != engine or value['processed_bytes'] != case['input']['bytes'] * iterations:
        raise ValueError(f'{name} did not replay {case["id"]}')
    return value['elapsed_ns'] / iterations


def visible(cells):
    """The cells as (first scalar, width) in one form for both snapshots: blanks and tabs are spaces, and a cell without a
    character of its own has the width 0."""
    return [(32, 0) if width == 0 else (32 if scalar in (0, 9) else scalar, width) for scalar, width in cells]


def check_screen(info, case, directory):
    """The C library has to end on the screen that the Blood engine ends on, which run.py compares with libghostty-vt."""
    path = pathlib.Path(directory) / 'snapshot.json'
    replay(info, 'tsvt-blood', case, 'stream', snapshot=path)
    blood = [(cell[0][0] if cell[0] else 0, cell[1]) for _, row in json.loads(path.read_text())['grid'] for cell in row]
    replay(info, 'tsvt-c', case, 'stream', snapshot=path)
    # tsvt.h numbers the widths 0 narrow, 1 wide, 2 and 3 without a character of their own.
    through_c = [(scalar, {0: 1, 1: 2}.get(width, 0)) for scalar, width in json.loads(path.read_text())]
    if visible(blood) != visible(through_c):
        raise ValueError(f'the C library ends on another screen for {case["id"]}')


def measure(info, case, mode, rounds, target_ms):
    names = programs(mode)
    iterations = {}
    for name in names:
        first = replay(info, name, case, mode)
        warm = replay(info, name, case, mode, max(1, min(200, int(2e6 / max(first, 1)))))
        iterations[name] = max(1, min(8192, int(target_ms * 1e6 / max(warm, 1))))
    times = {name: [] for name in names}
    for index in range(rounds):
        shift = index % len(names)
        for name in names[shift:] + names[:shift]:
            times[name].append(replay(info, name, case, mode, iterations[name], index))
    return {name: case['input']['bytes'] / 2**20 / (statistics.median(values) / 1e9) for name, values in times.items()}


def summarize(cases):
    """Per mode: the mean rate of each program, and each ratio with its range and the inputs on which the first is faster."""
    result = {}
    for mode in MODES:
        rates = [case['mib_per_s'][mode] for case in cases]
        entry = {'mib_per_s': {name: run.geometric_mean([r[name] for r in rates]) for name in programs(mode)}, 'ratios': {}}
        for first, second in RATIOS[mode]:
            values = [r[first] / r[second] for r in rates]
            entry['ratios'][f'{first}/{second}'] = {'geomean': run.geometric_mean(values), 'min': min(values), 'max': max(values),
                                                    'first_faster': sum(v > 1 for v in values), 'inputs': len(values)}
        result[mode] = entry
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--quick', action='store_true', help='four inputs, three rounds: a smoke test')
    parser.add_argument('--out', type=pathlib.Path, help='new folder for c-library.json')
    parser.add_argument('--allow-busy', action='store_true', help='run although the load is high; the result says so')
    args = parser.parse_args()
    problems = run.preflight(('tsvt', 'ghostty'))
    cpus, load = run.os.cpu_count() or 1, run.load_average()
    if run.busy(load, cpus) and not args.allow_busy:
        problems.append(f'a quieter machine (load average {load:.2f}); --allow-busy runs anyway')
    if args.out and args.out.exists():
        problems.append(f'a new output folder ({args.out} exists)')
    if problems:
        print('\n'.join('missing: ' + p for p in problems), file=sys.stderr)
        return 2
    info = build()
    rounds, target_ms = (3, 20) if args.quick else (11, 60)
    cases = []
    with tempfile.TemporaryDirectory() as directory:
        for case in vt.materialize():
            if args.quick and case['id'] not in run.QUICK_CASES:
                continue
            check_screen(info, case, directory)
            rates = {mode: measure(info, case, mode, rounds, target_ms) for mode in MODES}
            cases.append({'id': case['id'], 'group': case['group'], 'mib_per_s': rates})
            print(case['id'], {mode: {k: round(v) for k, v in r.items()} for mode, r in rates.items()}, flush=True)
    result = {'schema': SCHEMA, 'quick': args.quick, 'rounds': rounds, 'machine': vt.machine(),
              'finished': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'busy': run.busy(load, cpus) or run.busy(run.load_average(), cpus),
              'engine_tree_sha256': info['engine_tree_sha256'], 'summary': summarize(cases), 'cases': cases}
    print(json.dumps(result['summary'], indent=2))
    if args.out:
        args.out.mkdir(parents=True)
        (args.out / 'c-library.json').write_text(json.dumps(result, indent=2) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
