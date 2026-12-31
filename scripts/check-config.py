#!/usr/bin/env python3
"""Validate the declared CI contract and deploy twice without running setup scripts."""
import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def validate_contract(root):
    contract = json.loads((root / '.github/ci-contract.json').read_text())
    if contract.get('schema') != 1 or type(contract.get('native_bosh')) is not bool:
        raise ValueError('invalid CI contract')
    native = contract['native_bosh']
    required = ['dot_config/bosh/init.bosh', 'dot_local/bin/executable_bosh-session', 'tests/test_bosh.py']
    if native:
        for path in required:
            if not (root / path).is_file():
                raise ValueError(f'required native integration input is missing: {path}')
    elif any((root / path).exists() for path in required):
        raise ValueError('native bosh files require native_bosh=true; refusing to skip integration tests')
    return native


def main():
    native = validate_contract(ROOT)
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
            subprocess.run(['zsh', '-d', '-f', '-n', str(source)], env=env, check=True, timeout=10)
        chezmoi_cmd = [chezmoi, '--source', str(ROOT), '--destination', str(home), '--config', str(config)]
        for source in ROOT.glob('run_once_*.sh*'):
            text = source.read_text()
            if source.suffix == '.tmpl':
                text = subprocess.check_output(chezmoi_cmd + ['execute-template'], input=text,
                                               env=env, text=True, timeout=10)
            subprocess.run(['bash', '-n'], input=text, env=env, text=True, check=True, timeout=10)
        if native:
            subprocess.run(['sh', '-n', str(ROOT / 'dot_local/bin/executable_bosh-session')],
                           env=env, check=True, timeout=10)
        for folder in ('tests', 'scripts'):
            for source in (ROOT / folder).glob('*.py'):
                ast.parse(source.read_text(), filename=str(source))
        local = home / '.config/git/config.local'
        local.parent.mkdir(parents=True)
        local.write_text('[user]\nname = fixture-local\n')
        previous = None
        for _ in range(2):
            subprocess.run(chezmoi_cmd + ['apply', '--exclude', 'scripts'], env=env, check=True, timeout=20)
            assert local.read_text() == '[user]\nname = fixture-local\n'
            assert (home / '.zshrc').is_file()
            assert (home / '.config/git/config').is_file()
            for unwanted in ('scripts', 'tests', '.github', 'docs', 'ai'):
                assert not (home / unwanted).exists(), unwanted
            snapshot = {str(p.relative_to(home)): (p.read_bytes(), p.stat().st_mode & 0o777)
                        for p in home.rglob('*') if p.is_file()}
            if previous is not None:
                assert snapshot == previous, 'second apply changed managed output'
            previous = snapshot
    if output := os.environ.get('GITHUB_OUTPUT'):
        with open(output, 'a') as stream:
            stream.write(f'native_bosh={str(native).lower()}\n')
    print(f'OK: syntax, isolated repeated apply, local configuration preservation; native_bosh={native}')


if __name__ == '__main__':
    main()
