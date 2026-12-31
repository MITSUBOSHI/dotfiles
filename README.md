# dotfiles

Personal dotfiles managed with chezmoi. Interactive sessions now use [bosh](https://github.com/MITSUBOSHI/bosh) through an explicit startup plugin. The original zsh configuration remains available for rollback.

**This is a tested development migration, not full zsh compatibility.** ZLE widgets, sheldon plugins, shared persistent history, prompt themes, and some runtime-manager shell integrations are not available in bosh. See the [compatibility report and design](docs/bosh-migration.md) before adopting it as your daily shell.

## Build and try

Requires bosh commit `efd2b0e` or a descendant supporting `--init-plugin PATH -i` (branch `feat/explicit-startup-file` until merged). Build using its pinned Rust toolchain:

```sh
cd ~/ghq/github.com/MITSUBOSHI/bosh
cargo build --release --locked
cd ../dotfiles
export BOSH_BIN="$HOME/ghq/github.com/MITSUBOSHI/bosh/target/release/bosh"
python3 tests/test_bosh.py
python3 tests/check_legacy.py
```

Tests require Python 3, chezmoi, zsh, git, direnv, and tmux on Linux. They use disposable homes and a separate tmux server. They never change your login shell, load your credentials, or run chezmoi setup scripts.

Preview and apply only the migrated session files first:

```sh
chezmoi --source "$PWD" diff ~/.config/bosh ~/.local/bin/bosh-session ~/.tmux.conf
chezmoi --source "$PWD" apply --exclude scripts ~/.config/bosh ~/.local/bin/bosh-session ~/.tmux.conf
~/.local/bin/bosh-session
```

The launcher selects `$BOSH_BIN` (an absolute executable path), installed `bosh-shell`, or the release build at `~/ghq/github.com/MITSUBOSHI/bosh/target/release/bosh`, in that order. It never selects an unrelated executable named `bosh`. It disables core dumps, then replaces itself with bosh. Missing binaries or invalid startup plugins fail visibly.

Configure your terminal's command as the absolute path to `~/.local/bin/bosh-session`. New tmux servers use this launcher; for an existing server, explicitly reload `~/.tmux.conf` and open a new pane. The configuration uses `/bin/sh` only to launch the session, since bosh does not implement login-shell `-l` handling. No `chsh` or `/etc/shells` change is required.

Supplying launcher arguments forwards them directly to bosh; for example `bosh-session -c 'printf hello'` does **not** load the interactive plugin. `$SHELL` is not rewritten: it describes the account's configured login shell, which this migration does not change.

## Managed configuration

- `~/.config/bosh/init.bosh`: environment, tool paths, command functions, and the direnv prompt hook.
- `~/.local/bin/bosh-session`: explicit interactive launcher.
- `~/.tmux.conf`: launches bosh sessions.
- `~/.config/git/config`: existing git configuration, including unmanaged `config.local`.
- `.zshenv`, `.zprofile`, `.zshrc`, and `~/.config/zsh`: retained fallback.

Use `ll`, `la`, `lf`, `lla`, `croot [subdirectory]`, `cproj`, and `cworktree` for common navigation. `cproj` requires ghq and peco; `cworktree` requires git and peco. `docker` forwards to finch only when finch exists. `where` finds external commands using POSIX sh, not bosh functions.

Direnv remains explicitly authorized using `direnv allow`. The prompt hook uses bosh's JSON integration, not `eval` of a zsh hook. Inspect sources with `bosh-env explain NAME` and `bosh-env files`. Nested file tracking still needs the helper documented in bosh.

Sheldon is no longer installed automatically; its old setup script is excluded by `.chezmoiignore`. Other pre-existing setup scripts remain unchanged and are excluded by the commands above. A full `chezmoi apply` may still run those other scripts.

## Rollback

Launch `zsh` directly. To use zsh for new tmux panes in the current server:

```sh
tmux set-option -g default-shell "$(command -v zsh)"
tmux set-option -g default-command ''
```

Change your terminal command back to zsh and update the managed tmux file before the next apply. Existing panes and the account login shell are unaffected by repository changes.
