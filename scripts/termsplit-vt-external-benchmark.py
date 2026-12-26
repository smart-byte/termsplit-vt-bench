#!/usr/bin/env python3
"""The harness behind benchmarks/vt/run.py, for a part of the suite.

    build    builds the engines
    check    compares the states of the engines and measures nothing
    smoke    compares fewer states and measures three samples of 20 ms
    release  compares all states and measures 11 samples of 100 ms

    python3 scripts/termsplit-vt-external-benchmark.py release --cases kitty_csi,vtebench_unicode --modes stream
"""
import argparse
import datetime
import fcntl
import math
import pathlib
import random
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / 'benchmarks'))
import vt_external as vt


def bootstrap(pairs):
    rng = random.Random(42)
    samples = sorted(statistics.median(rng.choices(pairs, k=len(pairs))) for _ in range(3000))
    return [samples[74], samples[2924]]


def measure(build, engines, case, directory, validation, mode, samples, target_ms):
    adapter_mode, piece = vt.mode_request(mode)
    active = [e for e in engines if e != 'alacritty' or adapter_mode == 'stream']
    probes = {e: vt.invoke(build, e, case, directory, mode=adapter_mode, chunk=piece) for e in active}
    # The validation replays the case's own piece size. An engine whose final state depends on the piece size
    # (Alacritty with vte 0.15 on ghostty_mixed) keeps its timings here, but its pairs are diagnostic in this mode.
    reference = validation['checkpoints'][-1]['engine_hashes']
    differs = sorted(e for e, probe in probes.items() if probe['state_hash'] != reference[e])
    iterations = max(1, min(8192, math.ceil(target_ms * 1e6 / max(1, min(p['elapsed_ns'] for p in probes.values())))))
    if 'setup_path' in case:
        iterations = min(iterations, max(1, int(1.5 / max(p['wall_seconds'] for p in probes.values()))))
    raw = {e: [] for e in active}
    orders = []
    for index in range(samples + 2):
        order = vt.sample_order(active, index)
        observed = {e: vt.invoke(build, e, case, directory, iterations, adapter_mode, chunk=piece, round_index=index)
                    for e in order}
        for e, result in observed.items():
            if result['state_hash'] != probes[e]['state_hash']:
                vt.save_json(directory / (case['id'] + '-repeat-failure.json'), {'probe': probes[e], 'repeated': result, 'engine': e})
                raise ValueError(f'{case["id"]}: {e} fresh-repeat state drift')
        if index >= 2:
            orders.append(order)
            for e, result in observed.items():
                raw[e].append(result)
    summary = {e: {'median_ns_per_replay': statistics.median(x['elapsed_ns'] for x in values) / iterations,
                   'median_peak_rss_bytes': statistics.median(x['process']['peak_rss_bytes'] for x in values)} for e, values in raw.items()}
    pairs = {}
    for left, right in vt.PAIRS:
        if left not in active or right not in active:
            continue
        ratios = [l['elapsed_ns'] / r['elapsed_ns'] for l, r in zip(raw[left], raw[right])]
        key = left + '/' + right
        pairs[key] = {'median_ratio': statistics.median(ratios), 'bootstrap_95': bootstrap(ratios),
                      'eligible': validation['pair_eligibility'][key] and not {left, right} & set(differs)}
    return {'iterations': iterations, 'piece_bytes': piece or case['chunk'], 'probes': probes, 'raw': raw,
            'orders': orders, 'summary': summary, 'pairs': pairs, 'state_differs_from_case_piece': differs}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('build', 'check', 'smoke', 'release'))
    parser.add_argument('--engines', default=','.join(vt.DEFAULT_ENGINES))
    parser.add_argument('--cases', help='comma-separated exact corpus IDs')
    parser.add_argument('--modes', default='stream,capture', help='comma-separated: ' + ','.join(vt.MODES))
    parser.add_argument('--samples', type=int)
    parser.add_argument('--target-ms', type=int)
    parser.add_argument('--skip-build', action='store_true')
    parser.add_argument('--output', type=pathlib.Path, help='new result directory')
    args = parser.parse_args()
    engines = args.engines.split(',')
    modes = args.modes.split(',')
    if len(set(engines)) != len(engines) or not engines or any(e not in vt.ENGINES for e in engines):
        parser.error('invalid engine selection')
    if not modes or len(set(modes)) != len(modes) or any(m not in vt.MODES for m in modes):
        parser.error('invalid mode selection')
    samples = args.samples if args.samples is not None else (3 if args.command == 'smoke' else 11)
    target_ms = args.target_ms if args.target_ms is not None else (20 if args.command == 'smoke' else 100)
    if samples < 3 or target_ms <= 0:
        parser.error('at least three samples and a positive calibration target are required')
    vt.TARGET.mkdir(parents=True, exist_ok=True)
    with (vt.TARGET / '.measurement.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error('another external-suite invocation is active')
        cases = vt.materialize()
        if args.cases:
            wanted = set(args.cases.split(','))
            if wanted - {c['id'] for c in cases}:
                parser.error('unknown corpus IDs')
            cases = [c for c in cases if c['id'] in wanted]
        build = vt.build(engines, args.skip_build)
        if args.command == 'build':
            print(vt.TARGET / 'build.json')
            return
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
        directory = (args.output or vt.TARGET / 'results' / (stamp + '-' + args.command)).resolve()
        directory.mkdir(parents=True, exist_ok=False)
        staged, launch = vt.stage_executables({engine: build['engines'][engine] for engine in engines})
        build = {**build, 'engines': {**build['engines'], **staged}, 'launch': launch}
        harness = {str(p.relative_to(vt.ROOT)): vt.sha(p.read_bytes()) for p in (pathlib.Path(__file__).resolve(), pathlib.Path(vt.__file__).resolve())}
        harness.update({name: vt.sha((vt.ROOT / name).read_bytes()) for name in vt.HARNESS_FILES})
        record = {'schema': 'termsplit.vt-external-results.v1', 'started': stamp,
                  'command': args.command, 'samples': samples, 'warmups': 2, 'target_sample_ms': target_ms,
                  'measurement_contract': {'fresh_sessions': True, 'setup_timed': False,
                      'destruction_timed': False, 'final_checksum_timed': False,
                      'alacritty_deferred_work_flushed_inside_timing': True,
                      'periodic_capture_bytes': vt.CAPTURE_BYTES, 'final_capture_included': True,
                      'alacritty_capture': 'excluded: borrowed view is not equivalent to owned snapshots'},
                  'harness_sha256': harness,
                  'environment': {'kept': vt.KEPT_VARIABLES, 'stack_step_bytes': vt.STACK_STEP_BYTES},
                  'repository_revision': vt.repository_revision(),
                  'manifest_sha256': vt.sha((vt.CORPUS / 'manifest.json').read_bytes()),
                  'engines': engines, 'modes': modes, 'build': build,
                  'machine': vt.machine(),
                  'cases': [], 'complete': False}
        output = directory / 'results.json'
        vt.save_json(output, record)
        try:
            record['adapter_checks'] = vt.verify_adapters(build, engines, directory)
            vt.save_json(output, record)
            for case in cases:
                entry = {'case': {k: v for k, v in case.items() if not k.endswith('_path')}, 'modes': {}}
                record['cases'].append(entry)
                validation = vt.validate(build, engines, case, directory, thorough=args.command != 'smoke')
                entry['validation'] = validation
                vt.save_json(output, record)
                print(case['id'], validation['pair_eligibility'], flush=True)
                if args.command == 'check':
                    continue
                for mode in modes:
                    if engines == ['alacritty'] and mode == 'capture':
                        continue
                    entry['modes'][mode] = measure(build, engines, case, directory, validation, mode, samples, target_ms)
                    vt.save_json(output, record)
                    ratios = {p: round(s['median_ratio'], 3) for p, s in entry['modes'][mode]['pairs'].items()}
                    print(case['id'], mode, ratios, flush=True)
            record.update(complete=True, finished=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                          harness_changed_during_run=any(vt.sha((vt.ROOT / p).read_bytes()) != h for p, h in harness.items()),
                          sources_moved_after_build=build['source_fingerprint'] != vt.source_fingerprint(engines))
        except Exception as error:
            record['error'] = str(error)
            raise
        finally:
            vt.save_json(output, record)
            print('Evidence:', directory, flush=True)


if __name__ == '__main__':
    main()
