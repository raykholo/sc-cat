#!/usr/bin/env python3
"""Run independent build checks and media jobs with one subprocess per core."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(command):
    # Keep each job's diagnostics together, including the complete failing output.
    result = subprocess.run([sys.executable, *command], cwd=ROOT,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    sys.stdout.buffer.write(result.stdout)
    sys.stdout.flush()
    if result.returncode:
        raise RuntimeError(f'{command} exited {result.returncode}')


def main():
    commands = [[f'scripts/{name}.py'] for name in
                ('coat-golden', 'coat-streaks')]
    commands += [[f'tests/test_{name}.py'] for name in
                 ('wgsl_minify', 'chonk', 'breed_fallback', 'yarn')]
    for breed in ('house', 'persian', 'scottish-fold'):
        for amount in ('0', '0.3', '1'):
            for script in ('placement-sim', 'agent-placement-sim'):
                commands.append([f'scripts/{script}.py', '--chonk', amount,
                                 '--breed', breed, '--size', '1'])
    cores = len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else os.cpu_count() or 1
    with ThreadPoolExecutor(max_workers=cores) as pool:
        list(pool.map(run, commands))
    for script in ('chonk-media', 'breed-media'):
        run([f'scripts/{script}.py'])


if __name__ == '__main__':
    main()
