import importlib.util
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

import vt_external as vt

spec = importlib.util.spec_from_file_location('vt_run', vt.ROOT / 'benchmarks/vt/run.py')
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
sys.modules['run'] = run  # compare-c.py imports it from its own folder
spec = importlib.util.spec_from_file_location('vt_compare_c', vt.ROOT / 'benchmarks/vt/compare-c.py')
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)


def record(complete=True):
    corpus = vt.manifest()['cases'][0]
    engines = {'tsvt': {'median_ns_per_replay': 2_000_000.0, 'median_peak_rss_bytes': 3 * 2**20},
               'ghostty': {'median_ns_per_replay': 4_000_000.0, 'median_peak_rss_bytes': 5 * 2**20}}
    pairs = {'tsvt/ghostty': {'median_ratio': 0.5, 'bootstrap_95': [0.4, 0.6], 'eligible': True}}
    return {
        'command': 'smoke', 'started': '20260101T000000.000000Z', 'finished': '2026-01-01T00:00:01+00:00',
        'complete': complete, 'samples': 3, 'target_sample_ms': 20, 'engines': ['tsvt', 'ghostty'],
        'machine': {'cpu_model': 'test cpu'},
        'build': {'versions': {'cc': 'clang'}, 'engines': {'tsvt': {'sha256': 'a', 'bytes': 1}, 'ghostty': {'sha256': 'b', 'bytes': 2}},
                  'tsvt_library': {'sha256': 'd', 'bytes': 1_600_000}, 'ghostty_library': {'sha256': 'c', 'bytes': 2_300_000}, 'alacritty_source': {'revision': 'r'}},
        'cases': [{'case': {'id': corpus['id'], 'group': corpus['group'], 'input': {'bytes': 2_097_152}},
                   'validation': {'checkpoints': [{}, {}], 'pair_eligibility': {'tsvt/ghostty': True}},
                   'modes': {'stream': {'summary': engines, 'pairs': pairs}}}],
    }


class LoadPolicyTests(unittest.TestCase):
    def test_a_quarter_of_the_cpus_is_the_limit(self):
        self.assertFalse(run.busy(4.0, 16))
        self.assertTrue(run.busy(4.5, 16))
        self.assertTrue(run.busy(1.1, 4))

    def test_missing_blood_compiler_is_reported_before_a_run(self):
        with patch.dict('os.environ', {}, clear=True), patch.object(run.shutil, 'which', return_value=None):
            problems = run.preflight(('tsvt',))
        self.assertTrue(any('TS_VT_BLOOD' in p for p in problems))

    def test_ghostty_needs_its_prefix(self):
        with patch.dict('os.environ', {}, clear=True), patch.object(run.shutil, 'which', return_value='/bin/x'):
            problems = run.preflight(('ghostty',))
        self.assertTrue(any('TS_VT_GHOSTTY_PREFIX' in p for p in problems))


class SummaryTests(unittest.TestCase):
    def test_throughput_follows_from_the_median_time_and_size(self):
        summary = run.summarize(record(), ['stream'], 1.0, 2.0, False, False, 16)
        row = summary['cases'][0]['modes']['stream']
        self.assertAlmostEqual(row['engines']['tsvt']['ms_per_replay'], 2.0)
        # 2 MiB in 2 ms
        self.assertAlmostEqual(row['engines']['tsvt']['mib_per_s'], 1000.0)
        self.assertAlmostEqual(row['engines']['tsvt']['peak_rss_mib'], 3.0)

    def test_warnings_say_when_the_run_is_partial_busy_or_quick(self):
        summary = run.summarize(record(complete=False), ['stream'], 20.0, 21.0, True, True, 16)
        text = ' '.join(summary['warnings'])
        self.assertIn('busy', text)
        self.assertIn('quick mode', text)
        self.assertIn('partial', text)

    def test_a_source_change_after_the_build_is_a_warning_not_a_failure(self):
        data = record()
        data['sources_moved_after_build'] = True
        summary = run.summarize(data, ['stream'], 1.0, 1.0, False, False, 16)
        self.assertTrue(summary['complete'])
        self.assertIn('changed after the engines were built', ' '.join(summary['warnings']))

    def test_markdown_lists_each_engine_and_pair(self):
        summary = run.summarize(record(), ['stream'], 1.0, 1.0, False, False, 16)
        text = run.markdown(summary)
        self.assertIn('| tsvt ms |', text)
        self.assertIn('tsvt/ghostty', text)
        self.assertIn('0.500 [0.400, 0.600]', text)
        json.dumps(summary)

    def test_markdown_lists_the_size_of_both_libraries(self):
        text = run.markdown(run.summarize(record(), ['stream'], 1.0, 1.0, False, False, 16))
        self.assertIn('| TermSplit VT | 1600000 |', text)
        self.assertIn('| libghostty-vt | 2300000 |', text)


class AggregateTests(unittest.TestCase):
    def cases(self):
        def case(group, rates, ratio, eligible=True):
            return {'id': group + str(rates), 'group': group, 'modes': {'stream': {
                'id': group + str(rates), 'group': group, 'engines': {'tsvt': {'mib_per_s': rates}, 'ghostty': {'mib_per_s': rates / 2}},
                'pairs': {'tsvt/ghostty': {'median_ratio': ratio, 'eligible': eligible}}}}}
        return [case('ghostty', 400.0, 0.25), case('ghostty', 100.0, 0.5), case('vtebench', 1600.0, 1.0, eligible=False)]

    def test_rates_are_geometric_means_over_the_comparable_inputs_only(self):
        value = run.aggregates(self.cases(), ['stream'], ['tsvt', 'ghostty'])['stream']
        self.assertEqual(value['cases'], 3)
        self.assertAlmostEqual(value['engines']['tsvt']['geomean_mib_per_s'], (400 * 100) ** 0.5)
        self.assertEqual(value['engines']['tsvt']['inputs'], 2)
        self.assertEqual(value['engines']['tsvt']['excluded'], ['vtebench1600.0'])
        self.assertAlmostEqual(value['engines']['tsvt']['by_group']['ghostty'], 200.0)
        self.assertIsNone(value['engines']['tsvt']['by_group']['vtebench'])
        self.assertAlmostEqual(value['engines']['ghostty']['geomean_mib_per_s'], (200 * 50) ** 0.5)

    def test_ratios_use_comparable_pairs_and_report_the_range(self):
        pair = run.aggregates(self.cases(), ['stream'], ['tsvt', 'ghostty'])['stream']['pairs']['tsvt/ghostty']
        self.assertEqual(pair['comparable'], 2)
        self.assertEqual(pair['diagnostic'], 1)
        self.assertAlmostEqual(pair['geomean_ratio'], (0.25 * 0.5) ** 0.5)
        self.assertEqual((pair['min_ratio'], pair['max_ratio']), (0.25, 0.5))
        self.assertIsNone(pair['by_group'].get('vtebench'))

    def test_the_markdown_has_the_summary_per_mode(self):
        summary = run.summarize(record(), ['stream'], 1.0, 1.0, False, False, 16)
        self.assertIn('## Summary per mode', run.markdown(summary))
        self.assertIn('Geometric mean MiB/s', run.markdown(summary))

    def test_full_mode_measures_the_piece_sizes_and_the_other_modes(self):
        self.assertEqual(run.FULL_MODES, ('stream', 'stream-4k', 'stream-64k', 'capture'))
        self.assertEqual(run.QUICK_MODES, ('stream',))

    def test_quick_mode_has_one_input_of_each_group(self):
        groups = {c['id']: c['group'] for c in vt.manifest()['cases']}
        self.assertEqual(sorted(groups[case] for case in run.QUICK_CASES),
                         ['alacritty-recording', 'ghostty-generator', 'kitty', 'vtebench'])


class WarningTests(unittest.TestCase):
    def test_an_unverified_ghostty_source_is_a_warning(self):
        data = record()
        data['build']['ghostty_source'] = {'verified': False, 'reason': 'not supplied'}
        summary = run.summarize(data, ['stream'], 1.0, 1.0, False, False, 16)
        self.assertIn('Ghostty source was not verified', ' '.join(summary['warnings']))

    def test_another_commit_of_the_engine_is_a_warning(self):
        data = record()
        for revision, count in (('a' * 40, 0), ('a' * 40 + '+changes', 1), ('b' * 40, 1), (None, 0)):
            data['build']['engine_revision'] = revision
            with patch.object(run, 'pinned_references', lambda: {'tsvt': {'commit': 'a' * 40}}):
                summary = run.summarize(data, ['stream'], 1.0, 1.0, False, False, 16)
            self.assertEqual(sum('references.json' in warning for warning in summary['warnings']), count)

    def test_the_engine_identity_is_in_the_summary(self):
        data = record()
        data['build'].update(blood_version='blood 0.0.25', engine_tree_sha256='ab' * 32, driver_sha256='cd' * 32,
                             toolchain_pin='0.0.25')
        data['repository_revision'] = None
        summary = run.summarize(data, ['stream'], 1.0, 1.0, False, False, 16)
        self.assertEqual(summary['builds']['engine_tree_sha256'], 'ab' * 32)
        text = run.markdown(summary)
        self.assertIn('Engine: blood 0.0.25', text)
        self.assertIn('Checkout: not a git checkout', text)


class ReferenceTests(unittest.TestCase):
    def test_pinned_references_are_read_from_the_corpus_folder(self):
        pinned = run.pinned_references()
        self.assertEqual(len(pinned['ghostty']['revision']), 40)
        self.assertEqual(len(pinned['alacritty']['revision']), 40)


class LibraryComparisonTests(unittest.TestCase):
    def test_the_summary_has_the_mean_the_range_and_who_is_faster(self):
        rates = [{'stream': {'tsvt-blood': 400, 'tsvt-c': 400, 'ghostty-c': 100}, 'cells': {'tsvt-c': 100, 'ghostty-c': 400}},
                 {'stream': {'tsvt-blood': 100, 'tsvt-c': 25, 'ghostty-c': 25}, 'cells': {'tsvt-c': 100, 'ghostty-c': 25}}]
        value = compare.summarize([{'mib_per_s': r} for r in rates])
        self.assertAlmostEqual(value['stream']['mib_per_s']['tsvt-c'], 100)
        ratio = value['stream']['ratios']['tsvt-c/ghostty-c']
        self.assertAlmostEqual(ratio['geomean'], 2)
        self.assertEqual((ratio['min'], ratio['max'], ratio['first_faster'], ratio['inputs']), (1, 4, 1, 2))
        self.assertAlmostEqual(value['cells']['ratios']['tsvt-c/ghostty-c']['geomean'], 1)

    def test_another_character_or_width_is_another_screen(self):
        self.assertEqual(compare.visible([(0, 1), (0x4E16, 2), (0, 0)]), compare.visible([(32, 1), (0x4E16, 2), (9, 0)]))
        self.assertNotEqual(compare.visible([(65, 1)]), compare.visible([(66, 1)]))
        self.assertNotEqual(compare.visible([(65, 1)]), compare.visible([(65, 2)]))


class BloodEngineTests(unittest.TestCase):
    def test_the_blood_engine_is_a_default_engine_with_its_pairs(self):
        self.assertEqual(vt.DEFAULT_ENGINES, ('tsvt', 'ghostty', 'alacritty'))
        self.assertTrue(set(vt.DEFAULT_ENGINES) <= set(vt.ENGINES))
        self.assertIn(('tsvt', 'ghostty'), vt.PAIRS)
        self.assertIn(('tsvt', 'alacritty'), vt.PAIRS)

    def test_theme_file_lists_the_palette_then_fore_back_and_cursor(self):
        theme = json.loads((vt.CORPUS / 'default-colors.json').read_text())
        with tempfile.TemporaryDirectory() as directory, patch.object(vt, 'TARGET', pathlib.Path(directory)):
            path = vt.theme_file()
            lines = path.read_text().splitlines()
        self.assertEqual(len(lines), 259)
        self.assertEqual(int(lines[0]), (theme['palette'][0][0] << 16) | (theme['palette'][0][1] << 8) | theme['palette'][0][2])
        self.assertEqual(theme['cursor'], None)
        self.assertEqual(lines[-1], '-')


if __name__ == '__main__':
    unittest.main()
