#!/usr/bin/env python3
"""Compare original zsh modules without using the real HOME or credentials."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BOSH = Path(os.environ.get('BOSH_BIN', ROOT.parent / 'bosh/target/debug/bosh')).resolve()
with tempfile.TemporaryDirectory(prefix='bosh-legacy-') as directory:
    home = Path(directory)
    shutil.copytree(ROOT / 'dot_config/zsh', home / '.config/zsh')
    env = {'HOME': directory, 'PATH': '/usr/bin:/bin', 'TERM': 'xterm', 'LC_ALL': 'C'}
    print('| Original file | zsh exit / diagnostic lines | bosh exit / diagnostic lines |')
    print('|---|---|---|')
    files = [ROOT / 'dot_zshenv', ROOT / 'dot_zprofile', ROOT / 'dot_zshrc']
    files += sorted((ROOT / 'dot_config/zsh/conf.d').glob('*.zsh'))
    files += [ROOT / 'dot_config/zsh/tools.zsh']
    for file in files:
        columns = []
        for command in [['zsh', '-d', '-f'], [str(BOSH)]]:
            result = subprocess.run(command + [str(file)], cwd=home, env=env,
                                    capture_output=True, text=True, timeout=15)
            columns.append(f'{result.returncode} / {len(result.stderr.splitlines())}')
        print(f'| {file.relative_to(ROOT)} | {columns[0]} | {columns[1]} |')
