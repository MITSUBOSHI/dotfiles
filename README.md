# dotfiles

Personal dotfiles managed with chezmoi. Interactive sessions now use [bosh](https://github.com/MITSUBOSHI/bosh) through an explicit startup plugin. The original zsh configuration remains available for rollback.

**This is a tested development migration, not full zsh compatibility.** Native widgets, shared history, and prompt themes are enabled. Zsh ZLE/plugin API compatibility, sheldon plugins and some runtime-manager shell integrations remain unavailable. See the [compatibility report and design](docs/bosh-migration.md) before adopting it as your daily shell.

## Build and try

Requires bosh commit `23fb1ec` or later on `main`, with right prompts and native Tab completion. Build using its pinned Rust toolchain:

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

The launcher selects `$BOSH_BIN` (an absolute executable path), installed `bosh` when it shares the same file as the `bosh-shell` compatibility link (otherwise legacy `bosh-shell`), or the release build at `~/ghq/github.com/MITSUBOSHI/bosh/target/release/bosh`, in that order. It never selects an unrelated executable named `bosh`. It disables core dumps, then replaces itself with bosh. Missing binaries or invalid startup plugins fail visibly.

Configure your terminal's command as the absolute path to `~/.local/bin/bosh-session`. New tmux servers use this launcher; for an existing server, explicitly reload `~/.tmux.conf` and open a new pane. The configuration uses `/bin/sh` only to launch the session, since bosh does not implement login-shell `-l` handling. No `chsh` or `/etc/shells` change is required.

Supplying launcher arguments forwards them directly to bosh; for example `bosh-session -c 'printf hello'` does **not** load the interactive plugin. `$SHELL` is not rewritten: it describes the account's configured login shell, which this migration does not change.

## Managed configuration

- `~/.config/bosh/init.bosh`: environment, tool paths, command functions, widgets/key bindings, history, prompt theme, and the direnv hook.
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

## Interactive controls

- Ctrl-P / Ctrl-N or Alt-p / Alt-n: search history by the current input prefix.
- Ctrl-R: native incremental reverse history search (no peco dependency).
- Ctrl-]: run the ghq/peco repository selector, change directory, and redraw while preserving pending input.
- Enter on an empty primary input: list files. Nonempty input executes normally.
- Prompt: user, host, current directory, Git branch, and previous command status; cyan on success, red on failure. NO_COLOR disables color. No right prompt.

History is shared through `${XDG_STATE_HOME:-$HOME/.local/state}/bosh/history.jsonl`, with up to 10000 entries and a 4 MiB bound. New directories/files are private (0700/0600). Refresh occurs before fresh prompts, not while a line is being edited. Prefix a command with a space to exclude it; tokens/passwords are not detected automatically. Use `bosh-history off`, `bosh-history list`, and `bosh-history clear` to control persistence. The existing zsh history file is not imported or modified.

Customize the managed init.bosh with bosh's [native interactive API](https://github.com/MITSUBOSHI/bosh/blob/feat/explicit-startup-file/docs/interactive.md). This does not make existing zsh theme/widget scripts compatible.

Prompt layout: user/host on the left; Git and current directory on the right. Success status is hidden, failure status appears as [exit: N]. Tab completes commands/functions and files; it does not import zsh programmable completions.
