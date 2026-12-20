"""Exercise the Rust-compatible executable statements. No Rattle proof is implied."""
import csv
import pathlib
import subprocess
import tempfile

root = pathlib.Path(__file__).resolve().parent
source = (root / 'rattle/src/lib.rt').read_text()
body = [s for s in source.splitlines() if not s.strip().startswith(('#[total]', '#![targets(', 'ensures {'))]
body.append('fn main() {')
levels = ['none', 'low', 'medium', 'high']
with (root / 'comparison.csv').open() as f:
    cases = list(csv.DictReader(f))
assert len(cases) == 108
for i, case in enumerate(cases, 1):
    items = ', '.join(f"({levels.index(s)}, {str(case[s] == 'suppressed').lower()})"
                      for s in ['high', 'medium', 'low'] if case[s] != 'absent')
    tag = ['pass', 'warn', 'fail'].index(case['status'])
    threshold = levels.index(case['threshold'])
    body.append(f'assert_eq!(gate(&[{items}], {threshold}, 2, false), ({tag}, {int(case["exit"])}), "case {i}");')
body.append('}')
with tempfile.TemporaryDirectory() as temp:
    path = pathlib.Path(temp)
    (path / 'body.rs').write_text('\n'.join(body))
    subprocess.run(['rustc', '--edition=2021', 'body.rs'], cwd=path, check=True)
    subprocess.run([path / 'body'], check=True)
print('108 Rust-compatible body checks matched the merged CLI.')
