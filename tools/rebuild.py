"""Rebuild everything after a pack update: python tools/rebuild.py

KubeJS changes are read from build/kubejs_out.json. If the pack's KubeJS scripts changed,
refresh that file first: run `python tools/kubejs_runner.py ..` and open http://localhost:8765/
in a browser once (it saves the result and you can stop the runner).
"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
INST = os.path.abspath(os.path.join(HERE, '..', '..'))
for step in (['collect.py', INST], ['normalize.py'], ['build.py']):
    print('==>', step[0])
    subprocess.run([sys.executable, os.path.join(HERE, step[0])] + step[1:], check=True, cwd=HERE)
print('done: open', os.path.join(HERE, '..', 'index.html'))
