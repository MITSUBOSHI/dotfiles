#!/usr/bin/env python3
"""Parse configuration and render setup templates without executing setup code."""
import ast
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
chezmoi = shutil.which('chezmoi')
if chezmoi is None:
    raise SystemExit('chezmoi is required')
with tempfile.TemporaryDirectory(prefix='dotfiles-ci-') as directory:
    home = Path(directory) / 'home'
    home.mkdir()
    config = Path(directory) / 'chezmoi.toml'
    config.touch()
    env = {'HOME': str(home), 'PATH': os.environ['PATH'], 'LC_ALL': 'C'}
    zsh_files = [ROOT / name for name in ('dot_zshenv', 'dot_zprofile', 'dot_zshrc')]
    zsh_files += list((ROOT / 'dot_config/zsh').rglob('*.zsh'))
    zsh_files += list((ROOT / 'dot_config/zsh/functions').glob('*'))
    for source in zsh_files:
        subprocess.run(['zsh', '-d', '-f', '-n', str(source)], env=env, check=True)
    for source in ROOT.glob('run_once_*.sh*'):
        text = source.read_text()
        if source.suffix == '.tmpl':
            text = subprocess.check_output(
                [chezmoi, '--source', str(ROOT), '--destination', str(home),
                 '--config', str(config), 'execute-template'], input=text, env=env, text=True)
        subprocess.run(['bash', '-n'], input=text, env=env, text=True, check=True)
    launcher = ROOT / 'dot_local/bin/executable_bosh-session'
    if launcher.exists():
        subprocess.run(['sh', '-n', str(launcher)], env=env, check=True)
    for directory in ('tests', 'scripts'):
        for source in (ROOT / directory).glob('*.py'):
            ast.parse(source.read_text(), filename=str(source))
print('OK: zsh syntax, rendered setup scripts, launcher, and Python syntax')
