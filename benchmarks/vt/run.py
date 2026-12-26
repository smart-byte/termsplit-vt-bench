#!/usr/bin/env python3
"""Run the external VT benchmark with one command and write a summary.

    python3 benchmarks/vt/run.py --quick          four inputs, stream mode, three samples: a smoke test
    python3 benchmarks/vt/run.py --full           every input in three piece sizes, and with captures
    python3 benchmarks/vt/run.py --full --out DIR write the summary to DIR (must not exist)

The run needs the engines' build inputs (see README.md). It refuses to start when the
one-minute load average is above a quarter of the logical CPUs, unless --allow-busy is
given; the summary records the load before and after the run either way.
"""
import argparse
import datetime
import json
import math
import os
import pathlib
import platform
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HARNESS = ROOT / 'scripts/termsplit-vt-external-benchmark.py'
sys.path.insert(0, str(ROOT / 'scripts/benchmarks'))
import vt_external as vt  # noqa: E402  (the harness module of the same folder tree)

ENGINES = vt.DEFAULT_ENGINES
QUICK_CASES = ('alacritty_fish_cc', 'vtebench_dense_cells', 'ghostty_plain', 'kitty_csi')
QUICK_MODES = ('stream',)
FULL_MODES = vt.MODES
BUSY_FRACTION = 0.25
SCHEMA = 'termsplit.vt-bench-summary.v1'


def load_average():
    return os.getloadavg()[0]


def busy(load, cpus):
    return load > BUSY_FRACTION * cpus


def preflight(engines):
    problems = []
    if sys.version_info < (3, 9):
        problems.append('Python 3.9 or newer is required')
    if shutil.which('cc') is None:
        problems.append('cc is not on PATH')
    if 'tsvt' in engines:
        if not (os.environ.get('TS_VT_BLOOD') or shutil.which('blood')):
            problems.append('set TS_VT_BLOOD to the Blood compiler (the engine is built with it)')
        try:
            vt.engine_source()
        except ValueError as error:
            problems.append(str(error))
    if 'alacritty' in engines and shutil.which('cargo') is None:
        problems.append('cargo is required for alacritty_terminal')
    if 'ghostty' in engines and not os.environ.get('TS_VT_GHOSTTY_PREFIX'):
        problems.append('set TS_VT_GHOSTTY_PREFIX to the install prefix of libghostty-vt (see build-ghostty.sh)')
    return problems


def pinned_references():
    return json.loads((HERE / 'references.json').read_text())


def geometric_mean(values):
    values = [v for v in values if v > 0]
    return math.exp(sum(math.log(v) for v in values) / len(values)) if values else None


def diagnostic_for(engine, row):
    """True when a pair with this engine is diagnostic for the input: its rate is not compared then."""
    return any(not stats['eligible'] for pair, stats in row['pairs'].items() if engine in pair.split('/'))


def aggregates(cases, modes, engines):
    """Per mode: geometric means of the rates and of the comparable ratios, per source group and in all,
    with the smallest and largest ratio (the spread of the cases).

    An engine's rate is averaged over the inputs whose pairs with that engine are all comparable, so it
    covers the same inputs as its pair ratios. The other inputs are listed as `excluded`.
    """
    result = {}
    for mode in modes:
        rows = [c['modes'][mode] for c in cases if mode in c['modes']]
        groups = sorted({c['group'] for c in cases if mode in c['modes']})
        entry = {'cases': len(rows), 'engines': {}, 'pairs': {}}
        for engine in engines:
            present = [r for r in rows if engine in r['engines']]
            found = [(r['group'], r['engines'][engine]['mib_per_s']) for r in present if not diagnostic_for(engine, r)]
            entry['engines'][engine] = {'geomean_mib_per_s': geometric_mean([v for _, v in found]), 'inputs': len(found),
                                        'excluded': sorted(r['id'] for r in present if diagnostic_for(engine, r)),
                                        'by_group': {g: geometric_mean([v for k, v in found if k == g]) for g in groups}}
        pair_names = sorted({p for r in rows for p in r['pairs']})
        for pair in pair_names:
            found = [(r['group'], r['pairs'][pair]['median_ratio']) for r in rows
                     if pair in r['pairs'] and r['pairs'][pair]['eligible']]
            values = [v for _, v in found]
            entry['pairs'][pair] = {'comparable': len(values), 'diagnostic': sum(1 for r in rows if pair in r['pairs'] and not r['pairs'][pair]['eligible']),
                                    'geomean_ratio': geometric_mean(values),
                                    'min_ratio': min(values) if values else None, 'max_ratio': max(values) if values else None,
                                    'by_group': {g: geometric_mean([v for k, v in found if k == g]) for g in groups}}
        result[mode] = entry
    return result


def case_row(entry, mode, engines):
    """Flatten one case and mode of the harness record into plain numbers."""
    case = entry['case']
    value = entry['modes'][mode]
    row = {'id': case['id'], 'group': case['group'], 'bytes': case['input']['bytes'], 'engines': {}, 'pairs': {}}
    for engine in engines:
        stats = value['summary'].get(engine)
        if stats is None:
            continue
        ms = stats['median_ns_per_replay'] / 1e6
        row['engines'][engine] = {
            'ms_per_replay': ms,
            'mib_per_s': case['input']['bytes'] / 2**20 / (ms / 1000),
            'peak_rss_mib': stats['median_peak_rss_bytes'] / 2**20,
        }
    for pair, stats in value['pairs'].items():
        row['pairs'][pair] = {'median_ratio': stats['median_ratio'], 'bootstrap_95': stats['bootstrap_95'],
                              'eligible': stats['eligible']}
    return row


def summarize(record, mode_list, load_before, load_after, busy_start, quick, cpus):
    summary = {
        'schema': SCHEMA,
        'quick': quick,
        'harness_command': record['command'],
        'started': record['started'],
        'finished': record.get('finished'),
        'complete': record.get('complete', False),
        'samples': record['samples'],
        'target_sample_ms': record['target_sample_ms'],
        'modes': mode_list,
        'engines': record['engines'],
        'load_average_before': load_before,
        'load_average_after': load_after,
        'logical_cpus': cpus,
        'busy_at_start': busy_start,
        'machine': record['machine'],
        'platform': platform.platform(),
        'references': pinned_references(),
        'repository_revision': record.get('repository_revision'),
        'builds': {
            'blood_version': record['build'].get('blood_version'),
            'toolchain_pin': record['build'].get('toolchain_pin'),
            'engine_tree_sha256': record['build'].get('engine_tree_sha256'),
            'engine_revision': record['build'].get('engine_revision'),
            'driver_sha256': record['build'].get('driver_sha256'),
            'tsvt_library': {'sha256': record['build']['tsvt_library']['sha256'], 'bytes': record['build']['tsvt_library']['bytes']}
            if 'tsvt_library' in record['build'] else None,
            'versions': record['build'].get('versions'),
            'engines': {name: {'sha256': value['sha256'], 'bytes': value['bytes']}
                        for name, value in record['build']['engines'].items()},
            'ghostty_source': record['build'].get('ghostty_source'),
            'ghostty_library': {'sha256': record['build']['ghostty_library']['sha256'], 'bytes': record['build']['ghostty_library']['bytes']}
            if 'ghostty_library' in record['build'] else None,
            'alacritty_source': {'revision': record['build']['alacritty_source']['revision']}
            if 'alacritty_source' in record['build'] else None,
        },
        'warnings': [],
        'cases': [],
    }
    if busy_start:
        summary['warnings'].append('started on a busy machine (load above a quarter of the logical CPUs)')
    if load_after > BUSY_FRACTION * cpus:
        summary['warnings'].append('the machine was busy during the run as well')
    if quick:
        summary['warnings'].append('quick mode: four inputs, stream mode, three samples; a smoke test, not a result')
    pinned, engine = summary['references']['tsvt']['commit'], summary['builds']['engine_revision']
    if engine and pinned not in ('pending', engine):
        summary['warnings'].append(f'TermSplit VT is at {engine}, and references.json names {pinned}')
    ghostty = record['build'].get('ghostty_source')
    if ghostty is not None and not ghostty.get('verified'):
        summary['warnings'].append('the Ghostty source was not verified (TS_VT_GHOSTTY_SOURCE is not set)')
    if not record.get('complete'):
        summary['warnings'].append('the run is partial: ' + str(record.get('error', 'not finished')))
    if record.get('sources_moved_after_build'):
        summary['warnings'].append('the benchmark sources in the checkout changed after the engines were built; '
                                   'the numbers belong to the built sources')
    if record.get('harness_changed_during_run'):
        summary['warnings'].append('the benchmark harness file changed during the run')
    for entry in record['cases']:
        rows = {}
        for mode in mode_list:
            if mode in entry['modes']:
                rows[mode] = case_row(entry, mode, record['engines'])
        if rows:
            summary['cases'].append({'id': entry['case']['id'], 'group': entry['case']['group'],
                                     'bytes': entry['case']['input']['bytes'], 'checks': len(entry['validation']['checkpoints']),
                                     'pair_eligibility': entry['validation']['pair_eligibility'], 'modes': rows})
    summary['aggregates'] = aggregates(summary['cases'], mode_list, record['engines'])
    return summary


def markdown(summary):
    lines = ['# VT benchmark run', '']
    lines.append(f"Command `{summary['harness_command']}`, modes {', '.join(summary['modes'])}, "
                 f"{summary['samples']} samples, {summary['target_sample_ms']} ms per sample target.")
    lines.append(f"Load average (1 min) before {summary['load_average_before']:.2f}, after {summary['load_average_after']:.2f}; "
                 f"{summary['logical_cpus']} logical CPUs.")
    builds = summary['builds']
    if builds.get('engine_tree_sha256'):
        lines.append(f"Engine: {builds['blood_version']}; engine tree SHA-256 {builds['engine_tree_sha256'][:16]}, "
                     f"bench driver SHA-256 {builds['driver_sha256'][:16]}.")
    lines.append(f"Checkout: {summary['repository_revision'] or 'not a git checkout'}.")
    for warning in summary['warnings']:
        lines.append(f'Warning: {warning}.')
    lines.append('')
    engines = summary['engines']
    for mode in summary['modes']:
        lines.append(f'## Mode `{mode}`')
        lines.append('')
        header = '| Input | Bytes | ' + ' | '.join(f'{e} ms' for e in engines) + ' | ' + ' | '.join(f'{e} MiB/s' for e in engines) + ' |'
        lines += [header, '|---|---:|' + '---:|' * (2 * len(engines))]
        for case in summary['cases']:
            row = case['modes'].get(mode)
            if row is None:
                continue
            ms = [f"{row['engines'][e]['ms_per_replay']:.4f}" if e in row['engines'] else '-' for e in engines]
            rate = [f"{row['engines'][e]['mib_per_s']:.1f}" if e in row['engines'] else '-' for e in engines]
            lines.append(f"| {case['id']} | {case['bytes']} | " + ' | '.join(ms) + ' | ' + ' | '.join(rate) + ' |')
        lines += ['', 'Ratios are medians of paired runtimes (left over right; below 1 means the left engine is faster), '
                  'with 95 % bootstrap intervals of the retained pairs.', '']
        lines += ['| Input | Pair | Ratio [95 % interval] | State agrees |', '|---|---|---:|---|']
        for case in summary['cases']:
            row = case['modes'].get(mode)
            if row is None:
                continue
            for pair, stats in row['pairs'].items():
                lo, hi = stats['bootstrap_95']
                agree = 'yes' if stats['eligible'] else 'no (diagnostic only)'
                lines.append(f"| {case['id']} | {pair} | {stats['median_ratio']:.3f} [{lo:.3f}, {hi:.3f}] | {agree} |")
        lines.append('')
    lines += ['## Summary per mode', '',
              'Geometric means over the cases of each mode. Rates of an engine and ratios are over the comparable '
              'inputs only: an input whose pair with that engine is diagnostic is listed as excluded in the JSON summary. '
              'The range is the smallest and the largest ratio of the cases.', '']
    for mode, entry in summary.get('aggregates', {}).items():
        lines += [f"### Mode `{mode}` ({entry['cases']} cases)", '', '| Engine | Inputs | Geometric mean MiB/s | Excluded |', '|---|---:|---:|---|']
        for engine, value in entry['engines'].items():
            excluded = ', '.join(value['excluded']) or '-'
            lines.append(f"| {engine} | {value['inputs']} | {fmt(value['geomean_mib_per_s'], '.1f')} | {excluded} |")
        lines += ['', '| Pair | Comparable | Diagnostic | Geometric mean ratio | Range |', '|---|---:|---:|---:|---|']
        for pair, value in entry['pairs'].items():
            lines.append(f"| {pair} | {value['comparable']} | {value['diagnostic']} | {fmt(value['geomean_ratio'], '.3f')} | "
                         f"{fmt(value['min_ratio'], '.3f')} to {fmt(value['max_ratio'], '.3f')} |")
        lines.append('')
    libraries = [(name, builds.get(key)) for name, key in (('TermSplit VT', 'tsvt_library'), ('libghostty-vt', 'ghostty_library'))]
    if any(library for _, library in libraries):
        lines += ['## Shared libraries', '', '| Library | Bytes |', '|---|---:|']
        lines += [f"| {name} | {library['bytes']} |" for name, library in libraries if library]
    return '\n'.join(lines) + '\n'


def fmt(value, spec):
    return '-' if value is None else format(value, spec)


def run(args):
    engines = tuple(args.engines.split(','))
    problems = preflight(engines)
    cpus = os.cpu_count() or 1
    load_before = load_average()
    is_busy = busy(load_before, cpus)
    if problems:
        print('\n'.join('missing: ' + p for p in problems), file=sys.stderr)
        return 2
    if is_busy and not args.allow_busy:
        print(f'refusing: load average {load_before:.2f} is above {BUSY_FRACTION * cpus:.1f} '
              f'(a quarter of {cpus} CPUs); stop other work or pass --allow-busy', file=sys.stderr)
        return 3
    out = pathlib.Path(args.out) if args.out else vt.TARGET / 'runs' / datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    if out.exists():
        print(f'refusing to overwrite {out}', file=sys.stderr)
        return 2
    out.mkdir(parents=True)
    raw = out / 'raw'
    if args.full:
        command, modes, samples, target_ms, cases = 'release', list(FULL_MODES), 11, 100, None
    else:
        command, modes, samples, target_ms, cases = 'smoke', list(QUICK_MODES), 3, 20, QUICK_CASES
    harness = [sys.executable, str(HARNESS), command, '--engines', ','.join(engines), '--modes', ','.join(modes),
               '--samples', str(samples), '--target-ms', str(target_ms), '--output', str(raw)]
    if cases:
        harness += ['--cases', ','.join(cases)]
    print('running:', ' '.join(harness), flush=True)
    status = subprocess.run(harness, cwd=ROOT).returncode
    load_after = load_average()
    results_path = raw / 'results.json'
    if not results_path.exists():
        print('the harness wrote no results', file=sys.stderr)
        return status or 1
    record = json.loads(results_path.read_text())
    summary = summarize(record, modes, load_before, load_after, is_busy, args.quick, cpus)
    if status:
        summary['warnings'].append(f'the harness exited with status {status}')
    (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    (out / 'summary.md').write_text(markdown(summary))
    print('summary:', out / 'summary.md', flush=True)
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--quick', action='store_true', help='four inputs, stream mode, three samples: a smoke test')
    mode.add_argument('--full', action='store_true', help='every input in three piece sizes, and with captures')
    parser.add_argument('--engines', default=','.join(ENGINES), help='comma-separated engines (default: %(default)s)')
    parser.add_argument('--out', help='new output directory (default: under the harness target folder)')
    parser.add_argument('--allow-busy', action='store_true', help='run although the load is high; the summary says so')
    return run(parser.parse_args())


if __name__ == '__main__':
    sys.exit(main())
