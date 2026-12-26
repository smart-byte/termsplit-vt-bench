"""Versioned external VT corpus, reference builds and replay validation.

Only the Python standard library is required. Timed engines always run serially.
"""
import gzip
import hashlib
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import tarfile
import time
import urllib.request
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[2]
CORPUS = ROOT / 'benchmarks/vt'
TARGET = (ROOT / 'target/termsplit-vt/external').resolve()
ENGINES = ('tsvt', 'ghostty', 'alacritty')
DEFAULT_ENGINES = ENGINES
PAIRS = (('tsvt', 'ghostty'), ('tsvt', 'alacritty'), ('alacritty', 'ghostty'))
# Pairs whose two engines also report a state digest that has to be equal. Only Ghostty and the Blood
# engine compute the same digest; Alacritty's checksum is its own.
DIGEST_PAIRS = (('tsvt', 'ghostty'),)
# Replay modes of the harness. `stream-4k` and `stream-64k` feed the input in pieces of that size; the
# other modes use the piece size of the corpus case (1 KiB for every case). `capture` also reads the changed
# rows every CAPTURE_BYTES and at the end.
MODES = ('stream', 'stream-4k', 'stream-64k', 'capture')
PIECE_BYTES = {'stream-4k': 4096, 'stream-64k': 65536}
CAPTURE_BYTES = 16384
# Every adapter prints one JSON line of this form.
ADAPTER_SCHEMA = 'termsplit.vt-adapter.v1'
# What a measured process keeps of the caller's environment.
KEPT_VARIABLES = ('HOME', 'PATH', 'TMPDIR')
# The 11 rounds of a full run spread over 16 KiB, the largest page size of the supported systems.
STACK_STEP_BYTES = 1488


def measurement_environment(round_index=0, inherited=None):
    """The environment of a measured process: the same in every shell, except for a padding that grows with the round.

    The size of the environment decides where the stack begins. A program whose hot stack slot then lies across a page
    boundary can run more than 10 % slower. Such positions are rare, so with another one in every round they do not
    reach the median."""
    inherited = os.environ if inherited is None else inherited
    kept = {key: inherited[key] for key in KEPT_VARIABLES if key in inherited}
    return {**kept, 'STACK_PADDING': 'x' * (STACK_STEP_BYTES * round_index)}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def mode_request(mode):
    """The adapter mode and the piece size (None for the corpus case's own size) that a harness mode names."""
    if mode in PIECE_BYTES:
        return 'stream', PIECE_BYTES[mode]
    return mode, None


def sample_order(engines, index):
    """Engine order of one sample: two engines alternate, three or more rotate and reverse.

    With three engines the six orders come up once each in six consecutive samples. Eleven samples
    therefore use some orders twice and others once.
    """
    if len(engines) <= 2:
        return list(reversed(engines)) if index % 2 else list(engines)
    offset = index % len(engines)
    order = engines[offset:] + engines[:offset]
    return list(reversed(order)) if index % 2 else order


def read_json(path):
    return json.loads(path.read_text())


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    temporary.replace(path)


def repository_revision():
    """The commit of the checkout that holds this harness, or None when this folder is not one."""
    top = subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=ROOT, text=True, capture_output=True)
    if top.returncode or pathlib.Path(top.stdout.strip()).resolve() != ROOT.resolve():
        return None
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True, capture_output=True)
    return head.stdout.strip() if head.returncode == 0 else None


def machine():
    """The computer of a run: processor, memory and system. The processor is None where the system does not name it."""
    if platform.system() == 'Darwin':
        cpu = checked(['sysctl', '-n', 'machdep.cpu.brand_string']).stdout.strip()
    else:
        cpu = re.search(r'^model name\s*:\s*(.*)', pathlib.Path('/proc/cpuinfo').read_text(), re.M)
        cpu = cpu.group(1) if cpu else None
    return {'cpu_model': cpu, 'total_memory_bytes': os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES'),
            'platform': platform.platform(), 'architecture': platform.machine(), 'logical_cpus': os.cpu_count(),
            'python': platform.python_version()}


def checked(command, **kwargs):
    kwargs.setdefault('cwd', ROOT)
    result = subprocess.run([str(x) for x in command], text=True, capture_output=True, **kwargs)
    if result.returncode:
        raise RuntimeError(f'{command[0]} failed ({result.returncode}):\n{result.stdout[-3000:]}\n{result.stderr[-5000:]}')
    return result


def manifest():
    value = read_json(CORPUS / 'manifest.json')
    if value['schema'] != 'termsplit.vt-external-corpus.v1':
        raise ValueError('unsupported external corpus schema')
    ids = [c['id'] for c in value['cases']]
    if len(set(ids)) != len(ids) or any(not re.fullmatch(r'[a-z0-9_]+', x) for x in ids):
        raise ValueError('invalid or duplicate corpus IDs')
    return value


def unpack(asset, destination):
    source = (CORPUS / asset['path']).resolve()
    if CORPUS.resolve() not in source.parents:
        raise ValueError('corpus path escapes versioned directory')
    compressed = source.read_bytes()
    if sha(compressed) != asset['gzip_sha256']:
        raise ValueError(f'compressed payload hash mismatch: {source}')
    # Bound decompression using the manifest, including one byte to detect a
    # larger-than-declared stream without expanding it without limit.
    import io
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
        data = stream.read(asset['bytes'] + 1)
    if len(data) != asset['bytes'] or sha(data) != asset['sha256']:
        raise ValueError(f'payload hash/size mismatch: {source}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return destination


def materialize():
    result = []
    for c in manifest()['cases']:
        c = dict(c)
        for field in ('input', 'setup', 'alacritty_grid'):
            if field in c:
                c[field + '_path'] = str(unpack(c[field], TARGET / 'inputs' / (c['id'] + '.' + field)))
        if c['columns'] <= 0 or c['rows'] <= 0 or c['chunk'] <= 0 or c['input']['bytes'] <= 0:
            raise ValueError('invalid replay dimensions or length')
        result.append(c)
    return result


def prepare_source(name):
    """Downloads and unpacks the archive that references.json pins for `name` and returns its entry. The files are in
    `sources/NAME` of the target folder; symbolic links of the archive are left out."""
    reference = read_json(CORPUS / 'references.json')[name]
    archive = TARGET / f'sources/{name}.tar.gz'
    archive.parent.mkdir(parents=True, exist_ok=True)
    if not archive.exists():
        print(f'Downloading the pinned source of {name}', flush=True)
        with urllib.request.urlopen(reference['url'], timeout=120) as response:
            data = response.read(64 * 1024 * 1024 + 1)
        if sha(data) != reference['archive_sha256']:
            raise ValueError(f'{name}: archive hash mismatch')
        archive.write_bytes(data)
    if sha(archive.read_bytes()) != reference['archive_sha256']:
        raise ValueError(f'{name}: cached archive hash mismatch')
    directory = TARGET / 'sources' / name
    expected = {}
    with tarfile.open(archive) as stream:
        for member in stream.getmembers():
            parts = pathlib.PurePosixPath(member.name).parts[1:]
            if not member.isfile() or not parts:
                continue
            if '..' in parts or member.name.startswith('/'):
                raise ValueError('unsafe archive path')
            path = directory.joinpath(*parts)
            if directory.resolve() not in path.resolve().parents:
                raise ValueError('reference source path escapes extraction directory')
            data = stream.extractfile(member).read()
            expected[str(path.relative_to(directory))] = sha(data)
            if path.exists():
                if sha(path.read_bytes()) != sha(data):
                    raise ValueError(f'reference source modified: {path}')
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
    actual = {str(p.relative_to(directory)) for p in directory.rglob('*') if p.is_file()}
    if actual != set(expected):
        raise ValueError(f'unexpected files in the pinned source of {name}')
    return reference


ENGINE_DRIVER_FILES = ('package.blood', 'main.blood', 'snapshot.blood', 'digest.blood')
HARNESS_FILES = ('scripts/benchmarks/ghostty-vt-benchmark.c', 'scripts/benchmarks/termsplit-vt-exec-metrics.c',
                 'scripts/benchmarks/alacritty-vt/Cargo.toml', 'scripts/benchmarks/alacritty-vt/Cargo.lock',
                 'benchmarks/vt/default-colors.json', 'benchmarks/vt/references.json')
TREE_SKIPPED = {'.blood', 'tmp', '__pycache__'}


def engine_source():
    """The Blood workspace of the engine: TS_VT_SOURCE, or `blood/` of a checkout that holds the engine."""
    value = os.environ.get('TS_VT_SOURCE')
    path = pathlib.Path(value).expanduser() if value else ROOT / 'blood'
    if not (path / 'workspace.blood').is_file():
        raise ValueError('no engine found: set TS_VT_SOURCE to the Blood workspace of the engine '
                         '(the folder that holds workspace.blood)')
    return path.resolve()


def engine_revision(engine):
    """The commit of the engine's checkout with `+changes` behind it if files differ, or None without Git."""
    def git(*args):
        result = subprocess.run(['git', '-C', str(engine), *args], capture_output=True, text=True)
        return result.stdout.strip() if result.returncode == 0 else None
    commit = git('rev-parse', 'HEAD')
    return commit and commit + ('+changes' if git('status', '--porcelain', '--', '.') else '')


def driver_source():
    """The bench driver: its package and sources, which are built inside the engine workspace."""
    path = ROOT / 'blood/bench'
    missing = [name for name in ENGINE_DRIVER_FILES if not (path / name).is_file()]
    if missing:
        raise ValueError('the Blood bench driver is incomplete: ' + ', '.join(missing))
    return path


def tree_files(root, skipped_top=()):
    """Files of a tree in a stable order, without build caches, logs, documents and the top-level folders in
    `skipped_top`. The documents quote the results of a run, so they may change after it."""
    result = []
    for path in sorted(root.rglob('*')):
        if not path.is_file() or path.suffix in ('.log', '.md'):
            continue
        parts = path.relative_to(root).parts
        if set(parts) & TREE_SKIPPED or parts[0] in skipped_top:
            continue
        result.append(path)
    return result


def tree_sha256(root, skipped_top=()):
    files = {str(p.relative_to(root)): sha(p.read_bytes()) for p in tree_files(root, skipped_top)}
    return sha(json.dumps(files, sort_keys=True).encode())


def toolchain_pin(engine):
    """The Blood toolchain that the engine workspace pins."""
    match = re.search(r'toolchain:\s*"([0-9][0-9.]*)"', (engine / 'workspace.blood').read_text())
    if not match:
        raise ValueError('workspace.blood names no toolchain')
    return match.group(1)


def check_toolchain(pinned, version_line):
    if pinned not in version_line.split():
        raise ValueError(f'the engine pins Blood {pinned}; the compiler reports: {version_line}')


def source_fingerprint(engines=DEFAULT_ENGINES):
    """Hash of every input of the build: the harness files and, for the engine, its tree and the driver."""
    files = {name: sha((ROOT / name).read_bytes()) for name in HARNESS_FILES}
    files.update({str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in sorted((ROOT / 'scripts/benchmarks/alacritty-vt/src').rglob('*.rs'))})
    if 'tsvt' in engines:
        files['engine'] = tree_sha256(engine_source(), skipped_top=('bench',))
        files['driver'] = tree_sha256(driver_source())
    return sha(json.dumps(files, sort_keys=True).encode())


def stage_blood_sources():
    """Copies the engine, its C library and the bench driver into the target folder. The compiler works on that copy
    only, a workspace of these three packages, which depend on no others."""
    engine = engine_source()
    destination = TARGET / 'tsvt-src'
    if destination.exists():
        shutil.rmtree(destination)
    ignore = shutil.ignore_patterns('.blood', 'tmp', '*.log', '__pycache__')
    for name, source in (('tsvt', engine / 'tsvt'), ('capi', engine / 'capi'), ('bench', driver_source())):
        shutil.copytree(source, destination / name, ignore=ignore)
    (destination / 'workspace.blood').write_text(
        f'Workspace {{\n    members: ["tsvt", "capi", "bench"]\n    toolchain: "{toolchain_pin(engine)}"\n}}\n')
    return destination


def theme_file():
    """The common theme as the bench driver reads it: 256 palette values, foreground, background, cursor."""
    theme = read_json(CORPUS / 'default-colors.json')
    packed = lambda rgb: (rgb[0] << 16) | (rgb[1] << 8) | rgb[2]
    lines = [str(packed(c)) for c in theme['palette']]
    lines += [str(packed(theme['foreground'])), str(packed(theme['background']))]
    lines.append('-' if theme['cursor'] is None else str(packed(theme['cursor'])))
    path = TARGET / 'theme-colors.txt'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines) + '\n')
    return path


def artifact(path):
    path = pathlib.Path(path).resolve()
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path.read_bytes())}


def stage_executables(executables):
    """Copy verified engines to uniform launch paths before any measurement.

    Caller owns the suite measurement lock. Keep the unique staging directory
    for provenance/replay; source artifacts and build metadata are untouched.
    Identical binaries at archived versus Cargo paths can otherwise measure
    differently on macOS, even with balanced order and narrow paired intervals.
    """
    if not executables or len(executables) > 1000:
        raise ValueError('executable staging requires between one and 1000 engines')
    for original in executables.values():
        if artifact(original['path']) != original:
            raise ValueError('changed executable before staging: ' + original['path'])
    root = TARGET / 'launch' / uuid.uuid4().hex
    root.mkdir(parents=True, exist_ok=False)
    staged, origins = {}, {}
    for index, (label, original) in enumerate(executables.items()):
        destination = root / f'{index:03d}' / 'benchmark'
        destination.parent.mkdir(exist_ok=False)
        shutil.copyfile(original['path'], destination)
        destination.chmod(0o755)
        copied = artifact(destination)
        if any(copied[key] != original[key] for key in ('bytes', 'sha256')):
            raise ValueError('changed executable while staging: ' + original['path'])
        staged[label] = copied
        origins[label] = {'original': dict(original), 'staged': copied}
    assert len({len(os.fsencode(value['path'])) for value in staged.values()}) == 1
    return staged, {'schema': 'termsplit.vt-launch-layout.v1', 'root': str(root),
                    'path_bytes': len(os.fsencode(next(iter(staged.values()))['path'])),
                    'executables': origins}


def tsvt_library(stage, blood, command):
    """Builds the C library of the engine as a shared library, with the same exports as its release build."""
    capi = stage / 'capi'
    out = TARGET / 'tsvt-library'
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    command([blood, 'build', '--emit', 'staticlib', '--emit-header', out / 'blood_gen.h', '-o', out / 'libtsvt_blood.a'], cwd=capi)
    header = capi / 'c/tsvt.h'
    shutil.copyfile(header, out / 'tsvt.h')
    command(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-fPIC', '-I', capi / 'c', '-I', out,
             '-c', capi / 'c/shim.c', '-o', out / 'shim.o'])
    declared = sorted(set(re.findall(r'tsvt_[a-z0-9_]*(?=\()', header.read_text())))
    if platform.system() == 'Darwin':
        exports = out / 'exports.list'
        exports.write_text(''.join('_' + name + '\n' for name in declared))
        shared = out / 'libtsvt.dylib'
        # Dead stripping drops the code that no exported symbol reaches; the exports list keeps every symbol of the header.
        command(['cc', '-dynamiclib', '-Wl,-install_name,@rpath/libtsvt.dylib', '-Wl,-exported_symbols_list,' + str(exports),
                 '-o', shared, out / 'shim.o', '-Wl,-force_load,' + str(out / 'libtsvt_blood.a'), '-Wl,-dead_strip', '-lpthread'])
    else:
        version = out / 'exports.map'
        version.write_text('{ global:\n' + ''.join(f'  {name};\n' for name in declared) + '  local: *; };\n')
        shared = out / 'libtsvt.so'
        command(['cc', '-shared', '-fPIC', '-Wl,-soname,libtsvt.so', '-Wl,--version-script=' + str(version),
                 '-o', shared, out / 'shim.o', '-Wl,--whole-archive', out / 'libtsvt_blood.a',
                 '-Wl,--no-whole-archive', '-lpthread', '-ldl', '-lm'])
    return shared


def build(engines, skip=False):
    output = TARGET / 'build.json'
    allowed = {'RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER',
               'CARGO_BUILD_TARGET','CARGO_BUILD_RUSTFLAGS','CC','CFLAGS','LDFLAGS',
               'TS_VT_GHOSTTY_PREFIX', 'TS_VT_GHOSTTY_SOURCE'}
    build_env = {k: v for k, v in os.environ.items() if k in allowed or k.startswith('CARGO_PROFILE_RELEASE_')}
    if skip:
        value = read_json(output)
        if value['source_fingerprint'] != source_fingerprint(engines) or value['environment'] != build_env:
            raise ValueError('sources/build environment changed; rebuild instead of --skip-build')
        if artifact(value['metrics']['path']) != value['metrics']:
            raise ValueError('changed process-metrics binary; rebuild')
        for e in engines:
            if artifact(value['engines'][e]['path']) != value['engines'][e]:
                raise ValueError(f'changed {e} binary; rebuild')
        if 'ghostty' in engines and artifact(value['ghostty_library']['path']) != value['ghostty_library']:
            raise ValueError('changed Ghostty library; rebuild')
        if 'tsvt' in engines and artifact(value['tsvt_library']['path']) != value['tsvt_library']:
            raise ValueError('changed Blood library; rebuild')
        if 'alacritty' in engines:
            prepare_source('alacritty')
        return value
    TARGET.mkdir(parents=True, exist_ok=True)
    paths = {}
    fingerprint_before = source_fingerprint(engines)
    value = {'schema': 'termsplit.vt-external-build.v1', 'environment': build_env, 'engines': {}, 'commands': [],
             'repository_revision': repository_revision()}

    def command(args, **kwargs):
        value['commands'].append([str(x) for x in args])
        return checked(args, **kwargs)

    metrics = TARGET / 'exec-metrics'
    command(['cc', '-O2', ROOT / 'scripts/benchmarks/termsplit-vt-exec-metrics.c', '-o', metrics])
    value['metrics'] = artifact(metrics)
    if 'tsvt' in engines:
        blood = os.environ.get('TS_VT_BLOOD') or shutil.which('blood')
        if not blood:
            raise ValueError('set TS_VT_BLOOD to the Blood compiler binary')
        engine = engine_source()
        # The launcher of Blood runs the version that the workspace of the current folder pins.
        version = command([blood, '--version'], cwd=engine, timeout=60).stdout.strip()
        check_toolchain(toolchain_pin(engine), version)
        value['blood_version'] = version
        value['toolchain_pin'] = toolchain_pin(engine)
        value['engine_tree_sha256'] = tree_sha256(engine, skipped_top=('bench',))
        value['engine_revision'] = engine_revision(engine)
        value['driver_sha256'] = tree_sha256(driver_source())
        print('Building the Blood engine bench driver', flush=True)
        stage = stage_blood_sources()
        staged_before = tree_sha256(stage)
        command([blood, 'build', '-o', TARGET / 'tsvt-bench'], cwd=stage / 'bench')
        print('Building the Blood engine C library', flush=True)
        library = tsvt_library(stage, blood, command)
        if tree_sha256(stage) != staged_before:
            raise ValueError('the staged copy of the engine changed while it was built; run again')
        paths['tsvt'] = TARGET / 'tsvt-bench'
        value['tsvt_library'] = artifact(library)
        theme_file()
    if 'ghostty' in engines:
        prefix = os.environ.get('TS_VT_GHOSTTY_PREFIX')
        if not prefix:
            raise ValueError('set TS_VT_GHOSTTY_PREFIX to the pinned installed libghostty-vt build')
        prefix = pathlib.Path(prefix).resolve()
        binary = TARGET / 'ghostty-vt-benchmark'
        command(['cc', '-O3', '-std=c11', '-Wall', '-Wextra', '-Werror', '-I' + str(prefix / 'include'),
                 ROOT / 'scripts/benchmarks/ghostty-vt-benchmark.c', '-L' + str(prefix / 'lib'),
                 '-lghostty-vt', *(['-ldl'] if platform.system() == 'Linux' else []),
                 '-Wl,-rpath,' + str(prefix / 'lib'), '-o', binary])
        library = pathlib.Path(command([binary, '--library-path']).stdout.strip()).resolve()
        if library.parent != (prefix / 'lib').resolve():
            raise ValueError('Ghostty adapter loaded a library outside the requested prefix')
        value['ghostty_library'] = artifact(library)
        source = os.environ.get('TS_VT_GHOSTTY_SOURCE')
        if source:
            revision = checked(['git', '-C', source, 'rev-parse', 'HEAD']).stdout.strip()
            clean = not checked(['git', '-C', source, 'status', '--porcelain']).stdout.strip()
            if revision != read_json(CORPUS / 'references.json')['ghostty']['revision'] or not clean:
                raise ValueError('Ghostty source must match the clean pinned revision')
            value['ghostty_source'] = {'revision': revision, 'clean': clean, 'verified': True}
        else:
            value['ghostty_source'] = {'verified': False, 'reason': 'TS_VT_GHOSTTY_SOURCE not supplied'}
        paths['ghostty'] = binary
    if 'alacritty' in engines:
        value['alacritty_source'] = prepare_source('alacritty')
        print('Building pinned Alacritty terminal consumer', flush=True)
        command(['cargo', 'build', '--locked', '--release', '--manifest-path',
                 ROOT / 'scripts/benchmarks/alacritty-vt/Cargo.toml', '--target-dir', TARGET / 'alacritty-target'])
        paths['alacritty'] = TARGET / 'alacritty-target/release/alacritty-vt-benchmark'
        value['alacritty_lock_sha256'] = sha((ROOT / 'scripts/benchmarks/alacritty-vt/Cargo.lock').read_bytes())
    value['engines'] = {e: artifact(p) for e, p in paths.items()}
    value['source_fingerprint'] = source_fingerprint(engines)
    value['sources_moved_during_build'] = value['source_fingerprint'] != fingerprint_before
    tools = ('cc', 'rustc', 'cargo') if 'alacritty' in engines else ('cc',)
    value['versions'] = {tool: command([tool, '--version']).stdout.strip() for tool in tools}
    save_json(output, value)
    return value


def normalize_snapshot(snapshot):
    if snapshot['schema'] != 'termsplit.vt-portable-viewport.v1':
        raise ValueError('unknown portable snapshot schema')
    if len(snapshot['grid']) != snapshot['rows']:
        raise ValueError('wrong snapshot row count')
    for wrap, cells in snapshot['grid']:
        if not isinstance(wrap, bool) or len(cells) != snapshot['columns']:
            raise ValueError('wrong snapshot cell count or row flag')
        for cell in cells:
            if len(cell) != 8 or cell[1] not in (0, 1, 2):
                raise ValueError('malformed snapshot cell')
            # Empty cells and tabs render as spaces. A wide spacer has no
            # independent glyph. Retain all styles and the distinct row flag.
            if cell[1] == 0:
                cell[0] = []
            elif cell[0] in ([0], [9]):
                cell[0] = [32]
    return snapshot


def snapshot_hash(value):
    return sha(json.dumps(normalize_snapshot(value), sort_keys=True, separators=(',', ':')).encode())


def difference(left, right):
    for key in ('columns', 'rows', 'screen', 'history', 'cursor', 'colors'):
        if left[key] != right[key]:
            return {'field': key, 'left': left[key], 'right': right[key]}
    for y, (lr, rr) in enumerate(zip(left['grid'], right['grid'])):
        if lr[0] != rr[0]:
            return {'field': 'wrap', 'row': y, 'left': lr[0], 'right': rr[0]}
        for x, (lc, rc) in enumerate(zip(lr[1], rr[1])):
            if lc != rc:
                return {'field': 'cell', 'row': y, 'column': x, 'left': lc, 'right': rc}
    return None


def invoke(build_info, engine, case, directory, iterations=1, mode='stream', chunk=None,
           input_path=None, snapshot=False, golden=False, round_index=0):
    """Runs one adapter over a corpus case (or a prefix of it). `mode` is an adapter mode: stream or capture."""
    if engine == 'alacritty' and mode != 'stream':
        raise ValueError('Alacritty borrowed render content is not an owned-capture comparison')
    args = [build_info['engines'][engine]['path'], '--corpus=' + (input_path or case['input_path']),
            f'--columns={case["columns"]}', f'--rows={case["rows"]}', '--history=' + case['history'],
            f'--chunk-bytes={chunk or case["chunk"]}', f'--iterations={iterations}']
    if mode == 'capture':
        args.append(f'--frame-every-bytes={CAPTURE_BYTES}')
    if 'setup_path' in case:
        args.append('--prefill-file=' + case['setup_path'])
    if engine == 'tsvt':
        args.append('--theme=' + str(TARGET / 'theme-colors.txt'))
    if snapshot:
        args.append('--snapshot-path=' + str(directory / 'snapshot.json'))
    if golden:
        args.append('--check-grid=' + case['alacritty_grid_path'])
    env = measurement_environment(round_index)
    metrics = directory / 'process.json'
    started = time.monotonic()
    result = checked([build_info['metrics']['path'], '--metrics', metrics, '--', *args], env=env, timeout=240)
    value = json.loads(result.stdout)
    if value.get('schema') != ADAPTER_SCHEMA or value.get('engine') != engine:
        raise ValueError('unexpected adapter protocol')
    for key, expected in [('columns',case['columns']),('rows',case['rows']),('iterations',iterations),('chunk_bytes',chunk or case['chunk'])]:
        if value.get(key) != expected:
            raise ValueError('adapter replay shape mismatch: '+key)
    # Short validation prefixes can legitimately round to zero at the
    # platform clock's resolution. They are never performance samples.
    if value['elapsed_ns'] < 0:
        raise ValueError('adapter returned negative elapsed time')
    value['process'] = read_json(metrics)
    value['wall_seconds'] = time.monotonic() - started
    length = pathlib.Path(input_path or case['input_path']).stat().st_size
    if value['processed_bytes'] != length * iterations or value['input_bytes'] != length:
        raise ValueError('adapter did not process the expected input')
    if snapshot:
        value['snapshot'] = normalize_snapshot(read_json(directory / 'snapshot.json'))
    return value


GHOSTTY_HISTORY_TOLERANCE = 0.05


def history_limit(case):
    kind, _, number = case['history'].partition('-')
    return int(number) if kind == 'bounded' else 0


def ghostty_history_ok(left, right, values, limit):
    """Accept a Ghostty history count that is fewer rows than the other engine keeps.

    Ghostty drops whole pages, so under a bounded limit it keeps a few rows less than the limit. The count is
    accepted when it is below the other engine's count and at most GHOSTTY_HISTORY_TOLERANCE below the limit.
    This only ever favours Ghostty, because it keeps less to compare.
    """
    if 'ghostty' not in (left, right) or limit <= 0:
        return False
    ghostty = values['ghostty']['snapshot']['history']
    other = values[right if left == 'ghostty' else left]['snapshot']['history']
    return ghostty < other and ghostty >= (1 - GHOSTTY_HISTORY_TOLERANCE) * limit


def without_history(snapshot):
    return {key: value for key, value in snapshot.items() if key != 'history'}


def validate(build_info, engines, case, directory, thorough=True):
    data = pathlib.Path(case['input_path']).read_bytes()
    sizes = (1, 63, 1023, 1024, 1025, 4095, 16383, len(data)//4, len(data)//2, len(data)) if thorough else (1, 1023, len(data))
    pairs = [p for p in PAIRS if all(e in engines for e in p)]
    eligibility = {'/'.join(p): True for p in pairs}
    points = []
    consistent = {e: True for e in engines}
    for offset in sorted({min(len(data), x) for x in sizes if x > 0}):
        path = directory / 'prefix.vt'
        path.write_bytes(data[:offset])
        values = {e: invoke(build_info, e, case, directory, input_path=str(path), snapshot=True,
                            golden=e == 'alacritty' and offset == len(data) and 'alacritty_grid_path' in case) for e in engines}
        hashes = {e: snapshot_hash(v['snapshot']) for e, v in values.items()}
        chunk_diffs = {}
        for e in engines:
            # The same prefix in one piece and byte by byte must end in the state of the piece size of the case.
            for name, piece in (('one-piece', max(1, offset)), ('byte-by-byte', 1)):
                replay = invoke(build_info, e, case, directory, input_path=str(path), snapshot=True, chunk=piece)
                if snapshot_hash(replay['snapshot']) == hashes[e] and replay['state_hash'] == values[e]['state_hash']:
                    continue
                save_json(directory / (case['id'] + f'-{offset}-{name}-failure.json'), {'engine': e, 'offset': offset, 'chunked': values[e], 'replay': replay})
                consistent[e] = False
                chunk_diffs[e + ' ' + name] = difference(values[e]['snapshot'], replay['snapshot']) or {'field': 'state-digest'}
                if e == 'tsvt':
                    raise ValueError(f'{case["id"]}: {e} {name} replay diverges at {offset}')
        diffs = {}
        for left, right in pairs:
            key = left + '/' + right
            extended_ok = (left, right) not in DIGEST_PAIRS or values[left]['state_hash'] == values[right]['state_hash']
            visible_ok = snapshot_hash(without_history(values[left]['snapshot'])) == snapshot_hash(without_history(values[right]['snapshot']))
            history_ok = values[left]['snapshot']['history'] == values[right]['snapshot']['history'] or ghostty_history_ok(left, right, values, history_limit(case))
            if not (visible_ok and history_ok) or not extended_ok or not (consistent[left] and consistent[right]):
                eligibility[key] = False
                diffs[key] = difference(values[left]['snapshot'], values[right]['snapshot']) or {'field': 'extended-state-digest' if consistent[left] and consistent[right] else 'reference-chunk-divergence'}
        if diffs:
            for e, v in values.items():
                (directory / f'{case["id"]}-{offset}-{e}.snapshot.json.gz').write_bytes(gzip.compress(json.dumps(v['snapshot']).encode(), mtime=0))
        points.append({'offset': offset, 'portable_hashes': hashes, 'history_rows': {e: v['snapshot']['history'] for e, v in values.items()},
                       'engine_hashes': {e: v['state_hash'] for e, v in values.items()}, 'differences': diffs, 'chunk_boundary_differences': chunk_diffs})
    return {'checkpoints': points, 'pair_eligibility': eligibility, 'chunk_consistency': consistent,
            'alacritty_upstream_golden_passed': 'alacritty' in engines and 'alacritty_grid_path' in case}


def verify_adapters(build_info, engines, directory):
    """Exercise reset, final capture and deferred work before collecting timings."""
    payload = b'\x1b]8;;https://example.invalid/benchmark\x07linked\x1b]8;;\x07\r\nlast\r\n'
    path = directory / 'adapter-contract.vt'
    path.write_bytes(payload)
    case = {'id': 'adapter_contract', 'input_path': str(path), 'columns': 80, 'rows': 24,
            'history': 'zero', 'chunk': 11}
    checks = []
    for engine in engines:
        one = invoke(build_info, engine, case, directory, snapshot=True)
        three = invoke(build_info, engine, case, directory, iterations=3)
        if one['state_hash'] != three['state_hash']:
            raise ValueError(engine + ' does not restart each session')
        checks.append(engine + ': three fresh non-idempotent replays preserve state')
        synchronized = directory / 'adapter-contract-synchronized.vt'
        synchronized.write_bytes(b'\x1b[?2026h' + payload)
        flushed = invoke(build_info, engine, case, directory, input_path=str(synchronized), snapshot=True)
        if snapshot_hash(flushed['snapshot']) != snapshot_hash(one['snapshot']):
            raise ValueError(engine + ' leaves terminal work deferred after replay')
        checks.append(engine + ': unterminated synchronized update is fully processed')
        if engine != 'alacritty':
            if invoke(build_info, engine, case, directory, mode='capture')['state_hash'] != one['state_hash']:
                raise ValueError(engine + ' capture changes terminal state')
            checks.append(engine + ': a capture preserves the state')
    return checks
