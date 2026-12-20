"""Prove the gate and compare it with fresh observations from the current checkout."""
import csv
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
LEVELS = ('high', 'medium', 'low')
STATES = ('absent', 'suppressed', 'retained')
INPUTS = list(itertools.product(('none', 'low', 'medium', 'high'), STATES, STATES, STATES))
OUTPUTS = ('status', 'exit', 'json_exit', 'high_count', 'medium_count', 'low_count')


def index(rows):
    result = {}
    for row in rows:
        key = tuple(row[k] for k in ('threshold', *LEVELS))
        if key in result:
            raise ValueError(f'Duplicate case {key}')
        result[key] = row
    if result.keys() != set(INPUTS):
        raise ValueError('Expected all 108 baseline combinations')
    return result


def evidence(tmp):
    path = tmp / 'cli.jsonl'
    subprocess.run(
        ['npm', 'test', '--', '--runInBand', '--runTestsByPath', 'tests/baseline-cli.test.ts'],
        cwd=ROOT.parent, check=True, env={**os.environ, 'AGENTLINT_PROOF_OUTPUT': str(path)},
    )
    return index(map(json.loads, path.read_text().splitlines()))


def antt_list(items):
    return '(' + ' ∷ '.join([*items, '[]']) + ')'


def equations(current, historical=None):
    lines = [
        'from agentlint.Gate use at, disabled, fail, high, low, medium, observe, pass, warn',
        'from std.List use [], ◌∷◌',
        'from std.Path use refl, ◌≡◌',
        '',
    ]
    for i, key in enumerate(INPUTS, 1):
        threshold, *states = key
        ids = antt_list(str(j) for j, state in enumerate(states, 1) if state == 'suppressed')
        findings = antt_list(
            f'({j}, {level})' for j, (level, state) in enumerate(zip(LEVELS, states), 1)
            if state != 'absent'
        )
        limit = 'disabled' if threshold == 'none' else f'(at {threshold})'
        row = current[key]
        values = [str(row[k]) for k in OUTPUTS]
        if historical:
            values[:3] = [historical[key]['old_' + k] for k in OUTPUTS[:3]]
        if values[0] not in ('fail', 'warn', 'pass') or not all(v in ('0', '1') for v in values[1:]):
            raise ValueError(f'Invalid CLI output for {key}: {values}')
        name = f'cli-{i:03}'
        lines.extend([f'{name} : observe {ids} {limit} {findings} ≡ ({", ".join(values)})',
                      f'{name} = refl', ''])
    return '\n'.join(lines)


def check(tmp, cases):
    (tmp / 'src/Cases.antt').write_text(cases)
    checker = os.environ.get('ANTT', 'antt')
    return subprocess.run([checker, 'check', '--no-cache', 'src'], cwd=tmp,
                          text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def verify(tmp):
    current = evidence(tmp)
    with (ROOT / 'comparison.csv').open() as f:
        reference = index(csv.DictReader(f))
    project = json.loads((ROOT / 'antt-project.json').read_text())
    project['mounts'] = {k: str((ROOT / v).resolve()) for k, v in project['mounts'].items()}
    (tmp / 'antt-project.json').write_text(json.dumps(project))
    shutil.copytree(ROOT / 'src', tmp / 'src')
    with (tmp / 'src/Lib.antt').open('a') as f:
        f.write('pub mod Cases\n')

    result = check(tmp, equations(current))
    print(result.stdout)
    result.check_returncode()
    if re.search(r'[1-9]\d* with holes', result.stdout):
        raise RuntimeError('Incomplete proof')
    if 'src/Cases.antt: 108 declaration(s) admitted, 0 rejected, 0 with holes' not in result.stdout:
        raise RuntimeError('AnTT did not check all 108 observations')

    # Replay the pre-fix decisions. Only the 15 known wrong outcomes may fail.
    expected = set()
    for i, key in enumerate(INPUTS, 1):
        row = reference[key]
        if any(str(current[key][k]) != row[k] for k in OUTPUTS):
            raise ValueError(f'CLI differs from the historical merged reference at {key}')
        if any(row['old_' + k] != row[k] for k in OUTPUTS[:3]):
            expected.add(f'cli-{i:03}')
    old = check(tmp, equations(current, reference))
    rejected = set(re.findall(r'TypeMismatch: in `(cli-\d+)`', old.stdout))
    if (old.returncode != 1 or len(expected) != 15 or rejected != expected
            or 'src/Cases.antt: 93 declaration(s) admitted, 15 rejected, 0 with holes' not in old.stdout):
        print(old.stdout)
        raise RuntimeError('Unexpected negative control result')
    print('AnTT rejected exactly the 15 historical discrepancies.')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
