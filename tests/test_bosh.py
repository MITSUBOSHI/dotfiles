#!/usr/bin/env python3
"""Run against a built bosh, with a disposable HOME and no personal credentials."""
import os
import json
import shlex
from pathlib import Path
import pty
import select
import shutil
import signal
import subprocess
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
BOSH = Path(os.environ.get('BOSH_BIN', ROOT.parent / 'bosh/target/debug/bosh')).resolve()
CHEZMOI = shutil.which('chezmoi')


class BoshDotfiles(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='bosh-dotfiles-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / 'home with spaces'
        self.home.mkdir()
        self.env = {'HOME': str(self.home), 'PATH': '/usr/bin:/bin',
                    'TERM': 'xterm', 'BOSH_BIN': str(BOSH), 'LC_ALL': 'C'}
        config = Path(self.temp.name) / 'chezmoi.toml'
        config.touch()
        result = subprocess.run([CHEZMOI, '--source', str(ROOT), '--destination', str(self.home),
                                 '--config', str(config), 'apply', '--exclude', 'scripts'],
                                env=self.env, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.launcher = self.home / '.local/bin/bosh-session'
        self.assertTrue(os.access(self.launcher, os.X_OK))

    def session(self, code):
        out = subprocess.run([str(self.launcher)], input=code + '\nexit\n', env=self.env,
                             cwd=self.home, capture_output=True, text=True, timeout=10)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stderr, '')
        return out.stdout

    def test_clean_home_and_argument_forwarding(self):
        self.assertEqual(self.session('printf "%s:%s\\n" "$EDITOR" "$LANG"'), 'vi:ja_JP.UTF-8\n')
        out = subprocess.run([str(self.launcher), '-c', 'printf "%s" "$1"', 'test', 'a b'],
                             env=self.env, capture_output=True, text=True, timeout=10)
        self.assertEqual((out.returncode, out.stdout, out.stderr), (0, 'a b', ''))
        self.assertFalse((self.home / 'README.md').exists())
        self.assertFalse((self.home / 'tests/test_bosh.py').exists())
        scripts = subprocess.check_output([CHEZMOI, '--source', str(ROOT),
                                           '--destination', str(self.home), '--config',
                                           str(Path(self.temp.name) / 'chezmoi.toml'),
                                           'managed', '--include', 'scripts'], env=self.env, text=True)
        self.assertNotIn('install-sheldon.sh', scripts)
        self.assertIn('setup-ai.sh', scripts)

    def test_paths_tokens_and_provenance(self):
        for path in ['.cargo/bin', '.local/share/mise/shims', '.local/share/pnpm', '.local/google-cloud-sdk/bin']:
            (self.home / path).mkdir(parents=True, exist_ok=True)
        (self.home / '.npm_access_token').write_text('synthetic-test-token')
        code = '''. "$XDG_CONFIG_HOME/bosh/init.bosh"
printf '%s\\n' "$PATH"
[ "$NPM_AUTH_TOKEN" = synthetic-test-token ] && [ "$NODE_AUTH_TOKEN" = "$NPM_AUTH_TOKEN" ] && echo token-ok
bosh-env explain LANG'''
        out = self.session(code)
        paths = out.splitlines()[0].split(':')
        self.assertEqual(len(paths), len(set(paths)))
        self.assertIn(str(self.home / '.local/share/mise/shims'), paths)
        self.assertIn('token-ok\n', out)
        self.assertIn('source: ', out)
        self.assertIn('/bosh/init.bosh', out)
        self.assertNotIn('synthetic-test-token', out)

    def test_xdg_and_directory_with_spaces(self):
        custom = self.home / 'custom config'
        shutil.copytree(self.home / '.config/bosh', custom / 'bosh')
        self.env['XDG_CONFIG_HOME'] = str(custom)
        repo = self.home / 'repo with spaces'
        repo.mkdir()
        subprocess.run(['git', 'init', '-q', str(repo)], env=self.env, check=True)
        (repo / 'sub dir').mkdir()
        output = self.session(f'cd "{repo}/sub dir"\ncroot\npwd\ncroot "sub dir"\npwd')
        self.assertEqual(output, f'{repo}\n{repo}/sub dir\n')

    def test_failed_cd_preserves_directory_state(self):
        output = self.session('cd /; cd "$HOME"; cd "$HOME/missing" 2>/dev/null; '
                              'printf "%s\\n%s\\n" "$PWD" "$OLDPWD"')
        self.assertEqual(output, f'{self.home}\n/\n')

    def test_unapproved_direnv_never_executes(self):
        project = self.home / 'unapproved'
        project.mkdir()
        marker = self.home / 'must-not-exist'
        (project / '.envrc').write_text(
            'touch ' + shlex.quote(str(marker)) + '\nexport UNAPPROVED_VALUE=unsafe\n')
        code = 'cd "' + str(project) + '"; printf "%s\\n" "${UNAPPROVED_VALUE-unset}"\nexit\n'
        result = subprocess.run([str(self.launcher)], input=code, env=self.env,
                                cwd=self.home, capture_output=True, text=True, timeout=10)
        self.assertEqual((result.returncode, result.stdout), (0, 'unset\n'))
        self.assertEqual(result.stderr,
                         'bosh: direnv evaluation failed or is not allowed; environment unchanged\n'
                         'bosh: precmd hook bosh_sync_direnv failed\n')
        self.assertFalse(marker.exists())

    def test_native_interactive_settings_and_private_history(self):
        out = self.session('bosh-bind; bosh-widget; bosh-prompt')
        self.assertIn('^P history-search-backward', out)
        self.assertIn('^R reverse-search-history', out)
        self.assertIn('^] widget:project', out)
        self.assertIn('Enter empty:empty_enter', out)
        self.assertIn('project cproj', out)
        self.assertIn('right: {git} {cwd}', out)
        self.assertIn('Tab complete', out)
        self.assertIn('format: [{user}@{host}]{error}$ ', out)
        history = self.home / '.local/state/bosh/history.jsonl'
        self.assertEqual(history.stat().st_mode & 0o777, 0o600)
        entries = [json.loads(line) for line in history.read_text().splitlines()]
        self.assertIn('bosh-bind; bosh-widget; bosh-prompt', entries)

    def test_installed_name_and_legacy_selection(self):
        self.env.pop('BOSH_BIN')
        bin_dir = self.home / '.local/bin'
        self.env['PATH'] = str(bin_dir) + ':/usr/bin:/bin'
        named = bin_dir / 'bosh'
        legacy = bin_dir / 'bosh-shell'
        named.write_text('#!/bin/sh\nprintf "%s" "$0"\n')
        named.chmod(0o755)
        legacy.symlink_to('bosh')
        result = subprocess.run([str(self.launcher), '--version'], env=self.env,
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, str(named))
        legacy.unlink()
        legacy.write_text('#!/bin/sh\nprintf legacy\n')
        legacy.chmod(0o755)
        result = subprocess.run([str(self.launcher), '--version'], env=self.env,
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, 'legacy')

    def test_missing_binary_fails_with_actionable_message(self):
        self.env['BOSH_BIN'] = str(self.home / 'missing')
        out = subprocess.run([str(self.launcher)], env=self.env, capture_output=True, text=True)
        self.assertEqual(out.returncode, 127)
        self.assertIn('build bosh', out.stderr)

    def test_commands_preserve_arguments_without_running_zsh_initializers(self):
        bin_dir = self.home / '.local/bin'
        for name in ['mise', 'rbenv', 'sheldon']:
            script = bin_dir / name
            script.write_text('#!/bin/sh\necho unexpected-initializer >&2\nexit 99\n')
            script.chmod(0o755)
        for name in ['ls', 'finch']:
            script = bin_dir / name
            script.write_text('#!/bin/sh\nprintf "<%s>\\n" "$@"\n')
            script.chmod(0o755)
        self.assertEqual(self.session('ll "a b"; docker "c d"'), '<--color=auto>\n<-lF>\n<a b>\n<c d>\n')

    def test_tmux_starts_bosh_and_loads_configuration(self):
        socket = str(Path(self.temp.name) / 'tmux.sock')
        tmux = ['tmux', '-S', socket]
        subprocess.run(tmux + ['-f', str(self.home / '.tmux.conf'), 'new-session',
                               '-d', '-s', 'test', '-x', '80', '-y', '24'],
                       env=self.env, check=True, capture_output=True, timeout=10)
        try:
            result = self.home / 'tmux-result'
            command = f'printf "%s" "$EDITOR" > "{result}"'
            subprocess.run(tmux + ['send-keys', '-t', 'test', '-l', command], check=True)
            subprocess.run(tmux + ['send-keys', '-t', 'test', 'Enter'], check=True)
            deadline = time.monotonic() + 8
            while not result.exists() and time.monotonic() < deadline:
                time.sleep(.05)
            self.assertTrue(result.exists())
            self.assertEqual(result.read_text(), 'vi')
            pane = subprocess.check_output(tmux + ['display-message', '-p', '-t', 'test',
                                                   '#{pane_current_command}'], text=True).strip()
            self.assertEqual(pane, 'bosh')
        finally:
            subprocess.run(tmux + ['kill-server'], capture_output=True)

    def test_interactive_direnv_load_and_unload(self):
        project = self.home / 'project'
        project.mkdir()
        (project / '.envrc').write_text('export DOTFILES_DIRENV=authorized\n')
        for name, source in [("ghq", "printf '%s\\n' " + shlex.quote(str(project))), ("peco", "head -n 1")]:
            tool = self.home / '.local/bin' / name
            tool.write_text('#!/bin/sh\n' + source + '\n')
            tool.chmod(0o755)
        self.env['XDG_DATA_HOME'] = str(self.home / '.local/share')
        self.env['XDG_CONFIG_HOME'] = str(self.home / '.config')
        subprocess.run(['direnv', 'allow', str(project)], env=self.env, check=True, capture_output=True)
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(self.home)
            os.execve(str(self.launcher), [str(self.launcher)], self.env)

        def prompt():
            data = b''
            deadline = time.monotonic() + 8
            while b'\x1b[?2004h' not in data or b']$ ' not in data.split(b'\x1b[?2004h', 1)[-1]:
                if time.monotonic() >= deadline:
                    self.fail(repr(data))
                if select.select([fd], [], [], .05)[0]:
                    data += os.read(fd, 65536)
            self.assertNotIn(b'bosh: ', data)
            return data

        try:
            prompt()
            os.write(fd, b'\x1d')
            prompt()
            os.write(fd, b'printf "value=<%s>\\n" "$DOTFILES_DIRENV"\n')
            self.assertIn(b'value=<authorized>', prompt())
            os.write(fd, b'bosh-env files\n')
            self.assertIn(b'.envrc', prompt())
            os.write(fd, b'cd ..\n')
            prompt()
            os.write(fd, b'printf "value=<%s>\\n" "${DOTFILES_DIRENV-unset}"\n')
            self.assertIn(b'value=<unset>', prompt())
        finally:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
            os.close(fd)


if __name__ == '__main__':
    unittest.main()
