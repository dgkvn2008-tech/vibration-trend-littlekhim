"""Local check: runs main.py on the kit's public examples and compares label and onset (within 4 days)."""
import json
import os
import subprocess
import sys
import tempfile

kit = sys.argv[1]
out = tempfile.mkdtemp()
env = dict(os.environ, MAKEFUN_INPUT_DIR=os.path.join(kit, 'examples', 'input'), MAKEFUN_OUTPUT_DIR=out)
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), '..', 'main.py')], env=env, check=True)
ok = 0
for f in sorted(os.listdir(os.path.join(kit, 'examples', 'reference'))):
    if not f.endswith('.out'):
        continue
    ref = json.load(open(os.path.join(kit, 'examples', 'reference', f)))
    got = json.load(open(os.path.join(out, f)))
    good = got['label'] == ref['label'] and (
        ref['onset_time'] is None or (got['onset_time'] is not None and abs(got['onset_time'] - ref['onset_time']) <= 4))
    ok += good
    print(('PASS' if good else 'FAIL'), f, 'want', ref, 'got', got)
print(f'{ok}/8')
