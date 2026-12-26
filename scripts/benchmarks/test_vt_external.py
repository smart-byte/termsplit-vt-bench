import copy
import gzip
import importlib.util
import itertools
import json
import os
import pathlib
import tempfile
import types
import unittest
from unittest.mock import patch

import vt_external as vt

spec = importlib.util.spec_from_file_location('vt_external_runner', vt.ROOT / 'scripts/termsplit-vt-external-benchmark.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class GhosttyHistoryTests(unittest.TestCase):
    def values(self, ghostty, other):
        return {'ghostty': {'snapshot': {'history': ghostty}}, 'tsvt': {'snapshot': {'history': other}}}

    def test_a_page_pruned_count_just_below_the_limit_is_accepted(self):
        self.assertTrue(vt.ghostty_history_ok('tsvt', 'ghostty', self.values(9634, 10000), 10000))
        self.assertTrue(vt.ghostty_history_ok('ghostty', 'tsvt', self.values(9634, 10000), 10000))

    def test_more_than_five_percent_below_the_limit_is_refused(self):
        self.assertFalse(vt.ghostty_history_ok('tsvt', 'ghostty', self.values(9499, 10000), 10000))

    def test_ghostty_keeping_more_than_the_other_engine_is_refused(self):
        self.assertFalse(vt.ghostty_history_ok('tsvt', 'ghostty', self.values(10000, 10000), 10000))
        self.assertFalse(vt.ghostty_history_ok('tsvt', 'ghostty', self.values(9800, 9700), 10000))

    def test_without_a_bounded_limit_nothing_is_tolerated(self):
        self.assertFalse(vt.ghostty_history_ok('tsvt', 'ghostty', self.values(0, 1), 0))

    def test_the_limit_comes_from_the_case(self):
        self.assertEqual(vt.history_limit({'history': 'bounded-10000'}), 10000)
        self.assertEqual(vt.history_limit({'history': 'zero'}), 0)


def engine_fixture(root):
    """An engine workspace with a compiler cache, and a bench driver in `root`."""
    engine = root / 'engine'
    for name in ('tsvt', 'capi', 'wasm'):
        (engine / name).mkdir(parents=True)
        (engine / name / 'code.blood').write_text(name)
    (engine / 'workspace.blood').write_text(
        'Workspace {\n    members: ["tsvt", "capi", "wasm"]\n    toolchain: "0.0.25"\n}\n')
    (engine / 'capi/.blood/store-main').mkdir(parents=True)
    (engine / 'capi/.blood/store-main/object').write_text('z')
    driver = root / 'driver'
    driver.mkdir()
    for name in vt.ENGINE_DRIVER_FILES:
        (driver / name).write_text(name)
    return engine, driver


class BloodStagingTests(unittest.TestCase):
    def test_the_staged_copy_is_a_workspace_of_the_engine_its_c_library_and_the_driver(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as target:
            root, target = pathlib.Path(root), pathlib.Path(target)
            engine, driver = engine_fixture(root)
            with patch.object(vt, 'ROOT', root), patch.object(vt, 'TARGET', target), \
                    patch.dict(os.environ, {'TS_VT_SOURCE': str(engine)}), \
                    patch.object(vt, 'driver_source', return_value=driver):
                staged = vt.stage_blood_sources()
            self.assertEqual(sorted(p.name for p in staged.iterdir()), ['bench', 'capi', 'tsvt', 'workspace.blood'])
            self.assertEqual([p.name for p in (staged / 'capi').iterdir()], ['code.blood'])
            self.assertEqual(sorted(p.name for p in (staged / 'bench').iterdir()), sorted(vt.ENGINE_DRIVER_FILES))
            self.assertEqual((staged / 'workspace.blood').read_text(),
                             'Workspace {\n    members: ["tsvt", "capi", "bench"]\n    toolchain: "0.0.25"\n}\n')

    def test_the_driver_replaces_any_bench_folder_of_the_engine(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as target:
            root, target = pathlib.Path(root), pathlib.Path(target)
            engine, driver = engine_fixture(root)
            (engine / 'bench').mkdir()
            (engine / 'bench/stale.blood').write_text('old')
            with patch.object(vt, 'TARGET', target), patch.dict(os.environ, {'TS_VT_SOURCE': str(engine)}), \
                    patch.object(vt, 'driver_source', return_value=driver):
                staged = vt.stage_blood_sources()
            self.assertFalse((staged / 'bench/stale.blood').exists())

    def test_without_an_engine_the_error_names_the_setting(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.object(vt, 'ROOT', pathlib.Path(root)), patch.dict(os.environ, {}, clear=True):
                with self.assertRaisesRegex(ValueError, 'TS_VT_SOURCE'):
                    vt.engine_source()

    def test_toolchain_must_be_the_one_the_engine_pins(self):
        with tempfile.TemporaryDirectory() as root:
            engine = pathlib.Path(root)
            (engine / 'workspace.blood').write_text('Workspace {\n    toolchain: "0.0.25"\n}\n')
            self.assertEqual(vt.toolchain_pin(engine), '0.0.25')
            vt.check_toolchain('0.0.25', 'blood 0.0.25 (#d1b78d0b, store vintage #ce5d0f30)')
            with self.assertRaisesRegex(ValueError, 'pins Blood 0.0.25'):
                vt.check_toolchain('0.0.25', 'blood 0.0.19 (#11111111)')

    def test_tree_hash_skips_build_caches_logs_documents_and_the_named_folders(self):
        with tempfile.TemporaryDirectory() as root:
            root = pathlib.Path(root)
            (root / 'tsvt').mkdir()
            (root / 'tsvt/a.blood').write_text('a')
            base = vt.tree_sha256(root)
            for name in ('.blood/pkgs/x', 'tmp/y', 'tsvt/build.log', '__pycache__/z.pyc', 'README.md'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('changed')
            self.assertEqual(vt.tree_sha256(root), base)
            (root / 'bench').mkdir()
            (root / 'bench/z.blood').write_text('driver')
            self.assertEqual(vt.tree_sha256(root, skipped_top=('bench',)), base)
            self.assertNotEqual(vt.tree_sha256(root), base)
            (root / 'tsvt/a.blood').write_text('b')
            self.assertNotEqual(vt.tree_sha256(root, skipped_top=('bench',)), base)

    def test_a_folder_outside_a_checkout_has_no_revision(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.object(vt, 'ROOT', pathlib.Path(root)):
                self.assertIsNone(vt.repository_revision())


class ModeTests(unittest.TestCase):
    def test_piece_modes_name_the_stream_mode_and_their_piece_size(self):
        self.assertEqual(vt.mode_request('stream'), ('stream', None))
        self.assertEqual(vt.mode_request('stream-4k'), ('stream', 4096))
        self.assertEqual(vt.mode_request('stream-64k'), ('stream', 65536))
        self.assertEqual(vt.mode_request('capture'), ('capture', None))
        self.assertEqual(set(vt.PIECE_BYTES), {'stream-4k', 'stream-64k'})
        self.assertTrue(set(vt.PIECE_BYTES) <= set(vt.MODES))


class ValidationTests(unittest.TestCase):
    def fake_invoke(self, states, calls):
        def invoke(build, engine, case, directory, iterations=1, mode='stream', chunk=None, input_path=None, snapshot=False, golden=False):
            calls.append((engine, chunk, input_path))
            data = pathlib.Path(input_path).read_bytes()
            history = 0 if engine != 'ghostty' else 0
            return {'state_hash': states[engine], 'snapshot': {**snapshot_fixture(), 'history': history}, 'processed': len(data)}
        return invoke

    def run_validate(self, states, data=b'abcd', thorough=False):
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            directory = pathlib.Path(directory)
            case = {'id': 'fixture', 'input_path': str(directory / 'input'), 'columns': 1, 'rows': 1, 'history': 'zero', 'chunk': 2}
            (directory / 'input').write_bytes(data)
            with patch.object(vt, 'invoke', side_effect=self.fake_invoke(states, calls)):
                result = vt.validate({}, ['tsvt', 'ghostty', 'alacritty'], case, directory, thorough=thorough)
        return result, calls

    def test_tsvt_and_ghostty_need_equal_state_digests(self):
        result, _ = self.run_validate({'tsvt': 'aa', 'ghostty': 'bb', 'alacritty': 'cc'})
        self.assertFalse(result['pair_eligibility']['tsvt/ghostty'])
        self.assertTrue(result['pair_eligibility']['tsvt/alacritty'])
        result, _ = self.run_validate({'tsvt': 'aa', 'ghostty': 'aa', 'alacritty': 'cc'})
        self.assertTrue(result['pair_eligibility']['tsvt/ghostty'])

    def test_every_prefix_is_replayed_in_one_piece_and_byte_by_byte(self):
        _, calls = self.run_validate({'tsvt': 'aa', 'ghostty': 'aa', 'alacritty': 'aa'}, data=b'abcd', thorough=True)
        for offset in (1, 2, 4):
            pieces = {(engine, chunk) for engine, chunk, path in calls}
            for engine in ('tsvt', 'ghostty', 'alacritty'):
                self.assertIn((engine, offset), pieces, (engine, offset))
                self.assertIn((engine, 1), pieces, (engine, 1))

    def test_the_known_digest_pairs_are_the_engine_and_ghostty(self):
        self.assertEqual(vt.DIGEST_PAIRS, (('tsvt', 'ghostty'),))


def snapshot_fixture():
    return {'schema': 'termsplit.vt-portable-viewport.v1', 'columns': 1, 'rows': 1, 'screen': 0, 'history': 0,
            'cursor': [0, 0, True, False], 'colors': {'foreground': [255, 255, 255]},
            'grid': [[False, [[[32], 1, [0], [0], [0], 0, 0, False]]]]}


class MeasurementEnvironmentTests(unittest.TestCase):
    def test_settings_of_the_shell_do_not_reach_measured_children(self):
        inherited = {'PATH': '/usr/bin', 'HOME': '/tmp/example', 'LANG': 'C', 'RUSTFLAGS': '-C opt-level=3',
                     'BLOOD_RT_GUARD': '1', 'TS_VT_GHOSTTY_PREFIX': '/tmp/ghostty'}
        self.assertEqual(vt.measurement_environment(inherited=inherited),
                         {'PATH': '/usr/bin', 'HOME': '/tmp/example', 'STACK_PADDING': ''})

    def test_every_round_places_the_stack_elsewhere_in_a_page(self):
        sizes = [len(vt.measurement_environment(i, {})['STACK_PADDING']) for i in range(2, 13)]
        self.assertEqual(len({size % 16384 for size in sizes}), 11)
        self.assertTrue(all(size % 16 == 0 for size in sizes))


class OrderingTests(unittest.TestCase):
    def test_two_engines_alternate_after_warmups(self):
        engines = ['tsvt', 'ghostty']
        self.assertEqual([vt.sample_order(engines, i) for i in range(2, 8)],
                         [engines, list(reversed(engines))] * 3)
        self.assertEqual(engines, ['tsvt', 'ghostty'])

    def test_three_engines_visit_all_permutations_after_warmups(self):
        engines = ['tsvt', 'ghostty', 'alacritty']
        orders = [tuple(vt.sample_order(engines, i)) for i in range(2, 8)]
        self.assertEqual(set(orders), set(itertools.permutations(engines)))

    def test_single_engine_has_stable_order(self):
        self.assertEqual([vt.sample_order(['alacritty'], i) for i in range(4)],
                         [['alacritty']] * 4)


class ExecutableStagingTests(unittest.TestCase):
    def test_stages_identical_bytes_at_uniform_paths_without_changing_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            one = root / 'a'
            two = root / 'different-longer-source-name'
            one.write_bytes(b'first executable')
            two.write_bytes(b'second executable')
            originals = {'baseline': vt.artifact(one), 'candidate': vt.artifact(one),
                         'reference': vt.artifact(two)}
            before = copy.deepcopy(originals)
            with patch.object(vt, 'TARGET', root / 'target'):
                staged, launch = vt.stage_executables(originals)
                repeated, second_launch = vt.stage_executables(originals)
            self.assertEqual(originals, before)
            self.assertNotEqual(launch['root'], second_launch['root'])
            lengths = {len(os.fsencode(value['path'])) for value in (*staged.values(), *repeated.values())}
            self.assertEqual(len(lengths), 1)
            self.assertEqual(len({value['path'] for value in staged.values()}), 3)
            for label, source in originals.items():
                self.assertEqual(vt.artifact(source['path']), source)
                self.assertEqual(vt.artifact(staged[label]['path']), staged[label])
                self.assertEqual(staged[label]['sha256'], source['sha256'])
                self.assertEqual(staged[label]['bytes'], source['bytes'])
                self.assertTrue(os.access(staged[label]['path'], os.X_OK))
                self.assertEqual(launch['executables'][label], {'original': source, 'staged': staged[label]})

    def test_refuses_changed_source_before_creating_staging_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            source = root / 'source'
            source.write_bytes(b'original')
            expected = vt.artifact(source)
            source.write_bytes(b'replacement')
            with patch.object(vt, 'TARGET', root / 'target'):
                with self.assertRaisesRegex(ValueError, 'changed executable before staging'):
                    vt.stage_executables({'engine': expected})
            self.assertFalse((root / 'target').exists())

    def test_requires_nonempty_bounded_engine_set(self):
        with self.assertRaises(ValueError):
            vt.stage_executables({})
        with self.assertRaises(ValueError):
            vt.stage_executables({str(index): {} for index in range(1001)})


def snapshot(text=None):
    return {'schema': 'termsplit.vt-portable-viewport.v1', 'columns': 1, 'rows': 1,
            'screen': 0, 'history': 0, 'cursor': [0, 0, True, False], 'colors': {},
            'grid': [[False, [[text or [32], 1, [0], [0], [0], 0, 0, False]]]]}


class CorpusTests(unittest.TestCase):
    def test_pinned_corpus_integrity_and_membership(self):
        manifest = vt.manifest()
        self.assertEqual(manifest['version'], 1)
        groups = [c['group'] for c in manifest['cases']]
        self.assertEqual({g: groups.count(g) for g in ('alacritty-recording', 'vtebench', 'ghostty-generator', 'kitty')},
                         {'alacritty-recording': 7, 'vtebench': 12, 'ghostty-generator': 4, 'kitty': 3})
        self.assertEqual(sum('alacritty_grid' in c for c in manifest['cases']), 7)
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            for c in manifest['cases']:
                for field in ('input', 'setup', 'alacritty_grid'):
                    if field in c:
                        data = vt.unpack(c[field], root / (c['id'] + field)).read_bytes()
                        self.assertEqual(vt.sha(data), c[field]['sha256'])
        kitty = [c['input'] for c in manifest['cases'] if c['group'] == 'kitty']
        self.assertEqual(len({c['sha256'] for c in kitty}), 3)
        self.assertTrue(all(c['bytes'] > 1024 * 1024 for c in kitty))

    def test_corruption_and_declared_size_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            packed = gzip.compress(b'known payload', mtime=0)
            (root / 'input.gz').write_bytes(packed)
            asset = {'path': 'input.gz', 'bytes': 13, 'sha256': vt.sha(b'known payload'), 'gzip_sha256': vt.sha(packed)}
            with patch.object(vt, 'CORPUS', root):
                vt.unpack(asset, root / 'out')
                with self.assertRaises(ValueError):
                    vt.unpack({**asset, 'bytes': 12}, root / 'out')
                (root / 'input.gz').write_bytes(packed + b'tamper')
                with self.assertRaises(ValueError):
                    vt.unpack(asset, root / 'out')

    def test_asset_path_escape_rejected(self):
        with self.assertRaises(ValueError):
            vt.unpack({'path': '../outside.gz'}, pathlib.Path('/unused'))


class SnapshotTests(unittest.TestCase):
    def test_empty_tab_and_space_normalization(self):
        self.assertEqual(vt.snapshot_hash(snapshot([0])), vt.snapshot_hash(snapshot([32])))
        self.assertEqual(vt.snapshot_hash(snapshot([9])), vt.snapshot_hash(snapshot([32])))

    def test_wide_spacer_has_no_independent_text(self):
        a, b = snapshot([0]), snapshot([32])
        a['grid'][0][1][0][1] = b['grid'][0][1][0][1] = 0
        self.assertEqual(vt.snapshot_hash(a), vt.snapshot_hash(b))
        self.assertNotEqual(vt.snapshot_hash(a), vt.snapshot_hash(snapshot([32])))

    def test_styles_wrap_graphemes_and_history_remain_distinct(self):
        baseline = snapshot()
        changes = []
        for index, value in [(0, [32, 0x301]), (2, [1, 7]), (3, [2, 1, 2, 3]), (4, [1, 4]), (5, 8), (6, 2), (7, True)]:
            changed = copy.deepcopy(baseline)
            changed['grid'][0][1][0][index] = value
            changes.append(changed)
        changed = copy.deepcopy(baseline)
        changed['grid'][0][0] = True
        changes.append(changed)
        changes += [{**baseline, 'colors': {'foreground':[1,2,3]}}, {**baseline, 'history': 1}, {**baseline, 'cursor': [0, 0, False, False]}]
        for changed in changes:
            self.assertNotEqual(vt.snapshot_hash(copy.deepcopy(baseline)), vt.snapshot_hash(changed))
            self.assertIsNotNone(vt.difference(baseline, changed))

    def test_snapshot_shape_validated(self):
        with self.assertRaises(ValueError):
            vt.normalize_snapshot({**snapshot(), 'columns': 2})


class InvocationTests(unittest.TestCase):
    def test_reusing_changed_metrics_binary_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            metrics = root / 'metrics'
            metrics.write_bytes(b'original executable')
            vt.save_json(root / 'build.json', {'source_fingerprint': 'fixture',
                         'environment': {}, 'metrics': vt.artifact(metrics)})
            metrics.write_bytes(b'changed executable')
            with patch.object(vt, 'TARGET', root), patch.object(vt, 'source_fingerprint', return_value='fixture'), patch.dict(os.environ, {}, clear=True):
                with self.assertRaisesRegex(ValueError, 'changed process-metrics binary'):
                    vt.build(['ghostty'], skip=True)

    def test_zero_clock_tick_is_valid_for_tiny_validation_prefix(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            payload = root / 'input'
            payload.write_bytes(b'\x1b')
            vt.save_json(root / 'process.json', {'peak_rss_bytes': 1, 'exit_code': 0})
            value = {'schema': vt.ADAPTER_SCHEMA, 'engine': 'ghostty',
                     'columns': 80, 'rows': 24, 'iterations': 1, 'chunk_bytes': 1024,
                     'elapsed_ns': 0, 'input_bytes': 1, 'processed_bytes': 1}
            case = {'id': 'prefix', 'input_path': str(payload), 'columns': 80, 'rows': 24,
                    'chunk': 1024, 'history': 'zero'}
            build = {'engines': {'ghostty': {'path': 'unused'}}, 'metrics': {'path': 'unused'}}
            with patch.object(vt, 'checked', return_value=types.SimpleNamespace(stdout=json.dumps(value))):
                self.assertEqual(vt.invoke(build, 'ghostty', case, root)['elapsed_ns'], 0)


class MeasureTests(unittest.TestCase):
    """measure() runs piece sizes the validation did not replay, so its state check must not stop the run."""

    def run_measure(self, mode, piece_states):
        runner_measure = runner.measure
        engines = ['tsvt', 'ghostty', 'alacritty']
        calls = []

        def invoke(build, engine, case, directory, iterations=1, mode='stream', chunk=None, **kwargs):
            calls.append((engine, chunk))
            state = piece_states.get((engine, chunk), piece_states.get(engine, 'aa'))
            return {'state_hash': state, 'elapsed_ns': 1000 * iterations, 'wall_seconds': 0.001,
                    'process': {'peak_rss_bytes': 1}}

        validation = {'checkpoints': [{'engine_hashes': {e: 'aa' for e in engines}}],
                      'pair_eligibility': {'tsvt/ghostty': True, 'tsvt/alacritty': True, 'alacritty/ghostty': True}}
        case = {'id': 'fixture', 'chunk': 1024}
        with tempfile.TemporaryDirectory() as directory, patch.object(vt, 'invoke', side_effect=invoke):
            result = runner_measure({}, engines, case, pathlib.Path(directory), validation, mode, 3, 1)
        return result

    def test_a_piece_size_that_changes_one_engine_is_diagnostic_not_fatal(self):
        result = self.run_measure('stream-64k', {('alacritty', 65536): 'bb'})
        self.assertFalse(result['pairs']['tsvt/alacritty']['eligible'])
        self.assertFalse(result['pairs']['alacritty/ghostty']['eligible'])
        self.assertTrue(result['pairs']['tsvt/ghostty']['eligible'])
        self.assertEqual(result['state_differs_from_case_piece'], ['alacritty'])

    def test_the_case_piece_keeps_the_validated_pairs(self):
        result = self.run_measure('stream', {('alacritty', 1024): 'aa'})
        self.assertTrue(result['pairs']['tsvt/alacritty']['eligible'])
        self.assertEqual(result['state_differs_from_case_piece'], [])

    def test_a_repeat_that_changes_state_is_still_fatal(self):
        runner_measure = runner.measure
        calls = {'n': 0}

        def invoke(build, engine, case, directory, iterations=1, mode='stream', chunk=None, **kwargs):
            calls['n'] += 1
            state = 'aa' if calls['n'] < 4 else 'cc'
            return {'state_hash': state, 'elapsed_ns': 1000, 'wall_seconds': 0.001, 'process': {'peak_rss_bytes': 1}}

        validation = {'checkpoints': [{'engine_hashes': {e: 'aa' for e in ('tsvt', 'ghostty', 'alacritty')}}],
                      'pair_eligibility': {}}
        with tempfile.TemporaryDirectory() as directory, patch.object(vt, 'invoke', side_effect=invoke):
            with self.assertRaisesRegex(ValueError, 'fresh-repeat state drift'):
                runner_measure({}, ['tsvt', 'ghostty', 'alacritty'], {'id': 'fixture', 'chunk': 1024},
                               pathlib.Path(directory), validation, 'stream', 3, 1)


class CompilerCallTests(unittest.TestCase):
    def test_the_version_call_runs_in_the_engine_folder_with_a_time_limit(self):
        calls = []

        class Stop(Exception):
            pass

        def fake_checked(command, **kwargs):
            command = [str(x) for x in command]
            calls.append((command, kwargs))
            if command[0] == 'cc':
                output = pathlib.Path(command[command.index('-o') + 1])
                output.write_bytes(b'metrics')
                return types.SimpleNamespace(stdout='', returncode=0)
            if command[1:] == ['--version']:
                raise Stop()
            raise AssertionError(command)

        with tempfile.TemporaryDirectory() as directory:
            target, engine = pathlib.Path(directory, 'target'), pathlib.Path(directory, 'blood')
            engine.mkdir()
            (engine / 'workspace.blood').write_text('Workspace { toolchain: "0.0.25" }')
            with patch.object(vt, 'TARGET', target), patch.object(vt, 'checked', side_effect=fake_checked), \
                    patch.dict(os.environ, {'TS_VT_SOURCE': str(engine), 'TS_VT_BLOOD': '/bin/blood-fake'}):
                with self.assertRaises(Stop):
                    vt.build(['tsvt'])
        version = [kwargs for command, kwargs in calls if command[1:] == ['--version']]
        self.assertEqual(len(version), 1)
        self.assertIn('timeout', version[0])
        self.assertEqual(version[0]['cwd'], engine.resolve())


class LibraryLinkTests(unittest.TestCase):
    def link_lines(self, system):
        calls = []

        def fake_command(args, **kwargs):
            calls.append([str(x) for x in args])
            return types.SimpleNamespace(stdout='', returncode=0)

        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            stage = root / 'stage'
            (stage / 'capi/c').mkdir(parents=True)
            (stage / 'capi/c/tsvt.h').write_text('int tsvt_version(void);\n')
            with patch.object(vt, 'TARGET', root / 'target'), patch.object(vt.platform, 'system', return_value=system):
                vt.tsvt_library(stage, '/bin/blood-fake', fake_command)
        return [c for c in calls if c[0] == 'cc' and '-o' in c and c[c.index('-o') + 1].endswith(('.dylib', '.so'))][0]

    def test_the_darwin_library_is_dead_stripped_like_a_release_product(self):
        self.assertIn('-Wl,-dead_strip', self.link_lines('Darwin'))


if __name__ == '__main__':
    unittest.main()
