#!/usr/bin/env python3
"""Checks that the inputs of this suite are what the other projects publish.

    python3 benchmarks/vt/check-inputs.py [--ghostty CHECKOUT --zig ZIG]

It downloads the archives of Alacritty and vtebench that references.json pins and compares every byte:

- alacritty_*: the recordings and their golden grids with the files in alacritty_terminal/tests/ref.
- vtebench_*: with what upstream's scripts write to a terminal of 120x80. The scripts run here, in a pseudo terminal,
  and need bash, ps, seq, tput and tr. The manifest says how often a script's output is repeated.
- ghostty_*: with what Ghostty's own generator writes for the arguments in the manifest. This needs a checkout of the
  pinned revision, as build-ghostty.sh makes it, and Zig: ghostty-gen.zig runs the generator from that checkout.

The kitty_* inputs cannot be made again: kitty's benchmark draws its text at random.
"""
import argparse
import fcntl
import gzip
import os
import pathlib
import pty
import signal
import struct
import subprocess
import sys
import termios

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / 'scripts/benchmarks'))
import vt_external as vt  # noqa: E402

END = '<end of the script>'


def terminal_output(script, columns, rows):
    """What a shell script writes to a terminal of this size, with the CR LF that a terminal makes of each LF."""
    pid, terminal = pty.fork()
    if pid == 0:
        fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack('HHHH', rows, columns, 0, 0))
        # The driver of macOS writes some CRs twice when its buffer is full, so the LFs are translated below.
        settings = termios.tcgetattr(0)
        settings[1] &= ~termios.OPOST
        termios.tcsetattr(0, termios.TCSANOW, settings)
        # The shell that owns the terminal waits after the script: when it ends, the system can drop unread output.
        os.execvpe('bash', ['bash', '-c', f'bash "$0" || exit; printf "{END}"; read', str(script)], {**os.environ, 'TERM': 'xterm'})
    output = bytearray()
    while not output.endswith(END.encode()):
        data = os.read(terminal, 65536)
        if not data:
            raise RuntimeError(f'{script} failed')
        output += data
    os.kill(pid, signal.SIGKILL)
    os.waitpid(pid, 0)
    os.close(terminal)
    return bytes(output[:-len(END)]).replace(b'\n', b'\r\n')


def alacritty(case, sources):
    recording = sources / 'alacritty/alacritty_terminal/tests/ref' / case['id'].removeprefix('alacritty_')
    return {'input': (recording / 'alacritty.recording').read_bytes(), 'alacritty_grid': (recording / 'grid.json').read_bytes()}


def vtebench(case, sources):
    directory = sources / 'vtebench/benchmarks' / case['id'].removeprefix('vtebench_')
    script = directory / 'benchmark'
    if not script.exists():
        script = directory.parent / 'scrolling/benchmark'  # a symbolic link in the archive
    size = case['columns'], case['rows']
    result = {'input': terminal_output(script, *size) * case['provenance']['repeats']}
    if (directory / 'setup').exists():
        result['setup'] = terminal_output(directory / 'setup', *size)
    return result


def build_generator(zig, checkout):
    program = vt.TARGET / 'ghostty-gen'
    subprocess.run([zig, 'build-exe', '-OReleaseFast', '--dep', 'styled', f'-Mroot={vt.CORPUS / "ghostty-gen.zig"}',
                    f'-Mstyled={checkout / "src/synthetic/cli/Styled.zig"}', f'-femit-bin={program}'], check=True)
    return program


def ghostty(case, generator):
    return {'input': subprocess.run([generator, *case['provenance']['arguments']], check=True, stdout=subprocess.PIPE).stdout}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--ghostty', type=pathlib.Path, help='a checkout of Ghostty, to check the ghostty_* inputs')
    parser.add_argument('--zig', default='zig', help='the Zig compiler for them')
    args = parser.parse_args()
    for name in ('alacritty', 'vtebench'):
        vt.prepare_source(name)
    sources = vt.TARGET / 'sources'
    makers = {'alacritty-recording': lambda case: alacritty(case, sources), 'vtebench': lambda case: vtebench(case, sources)}
    if args.ghostty:
        generator = build_generator(args.zig, args.ghostty)
        makers['ghostty-generator'] = lambda case: ghostty(case, generator)
    failed = 0
    for case in vt.manifest()['cases']:
        if case['group'] not in makers:
            print('not checked', case['id'])
            continue
        expected = makers[case['group']](case)
        wrong = [field for field in ('input', 'setup', 'alacritty_grid') if (field in case) != (field in expected)
                 or field in case and gzip.decompress((vt.CORPUS / case[field]['path']).read_bytes()) != expected[field]]
        failed += bool(wrong)
        print('DIFFERENT  ' if wrong else 'same       ', case['id'], *wrong)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
