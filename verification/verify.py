"""Check all proofs, then require AnTT to detect the original CLI discrepancies."""
import csv
import json
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parent
checker = os.environ.get('ANTT') or shutil.which('antt') or str(root.parent / 'rattle-src/antt/target/debug/antt')

def check(folder):
    return subprocess.run([checker, 'check', '--no-cache', 'src'], cwd=folder,
                          text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

run = check(root)
print(run.stdout)
run.check_returncode()
(root / 'check.log').write_text(run.stdout)
with (root / 'comparison.csv').open() as f:
    rows = list(csv.DictReader(f))
if len(rows) != 108 or 'src/Cases.antt: 108 declaration(s) admitted' not in run.stdout:
    raise RuntimeError('Incomplete matrix')
# Keep the working project untouched. Recheck the same matrix with old observations.
with tempfile.TemporaryDirectory() as name:
    tmp = Path(name)
    project = json.loads((root / 'antt-project.json').read_text())
    project['mounts'] = {k: str((root / v).resolve()) for k, v in project['mounts'].items()}
    (tmp / 'antt-project.json').write_text(json.dumps(project))
    shutil.copytree(root / 'src', tmp / 'src')
    cases = tmp / 'src/Cases.antt'
    lines = cases.read_text().splitlines()
    bad = set()
    for n, line in enumerate(lines):
        m = re.match(r'cli-(\d+) : observe ', line)
        if not m:
            continue
        row = rows[int(m[1]) - 1]
        merged = ', '.join(row[k] for k in ['status','exit','json_exit'])
        old = ', '.join(row['old_' + k] for k in ['status','exit','json_exit'])
        if '≡ (' + merged + ',' not in line:
            raise RuntimeError(f'CSV differs from proof at {n+1}')
        if merged != old:
            bad.add(n+2)
        lines[n] = line.replace('≡ (' + merged + ',', '≡ (' + old + ',')
    cases.write_text('\n'.join(lines)+'\n')
    old_run = check(tmp)
    (root / 'negative-control.log').write_text(old_run.stdout)
    rejected = {int(x) for x in re.findall(r'Cases.antt:(\d+):\d+:', old_run.stdout)}
    if old_run.returncode != 1 or len(bad)!=15 or rejected != bad:
        raise RuntimeError(f'Unexpected negative control: expected {sorted(bad)}, saw {sorted(rejected)}')
    print('Negative control: AnTT rejected precisely the 15 pre-fix discrepancies.')
