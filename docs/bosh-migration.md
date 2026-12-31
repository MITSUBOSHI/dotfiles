# bosh session migration

Date: 2026-12-31. Baseline dotfiles revision: `9814da4`. Platform tested: Linux x86_64.

## Decision

Use a dedicated bosh startup plugin and a POSIX launcher. Do not source zsh startup files or evaluate tool-generated zsh code in bosh. Keep zsh files as a fallback until the missing interactive features are implemented. Explicit startup loading preserves bosh's existing behavior for scripts and `-c`; no current-directory configuration discovery is introduced.

The corresponding bosh change introduces `--init-plugin PATH -i`. It loads one existing v1 plugin before the first prompt, using the plugin loader's regular-file, UTF-8, size, parse, and provenance checks. Missing/invalid plugins and nonzero initialization stop startup. `exit` retains its normal meaning. Only this exact option order is supported. Plugins run with the user's privileges and are not sandboxed.

The launcher handles core-dump limits and executable selection. tmux executes that launcher through `/bin/sh`, avoiding unsupported login options. No system shell registration, account changes, host package installation, or automatic tool/plugin downloads are part of the migration.

## Original configuration compatibility

`python3 tests/check_legacy.py` executes each original file with both shells in a disposable HOME. The following were observed before porting; exit zero alone is not proof of compatibility because earlier commands can fail. Diagnostics are counted, not suppressed. Tool integrations absent from the isolated environment are not exercised by this baseline.

| Original file | zsh exit / diagnostic lines | bosh exit / diagnostic lines |
|---|---|---|
| dot_zshenv | 0 / 0 | 0 / 1 |
| dot_zprofile | 0 / 0 | 0 / 0 |
| dot_zshrc | 0 / 0 | 2 / 1 |
| 01-options.zsh | 0 / 0 | 0 / 6 |
| 02-history.zsh | 0 / 0 | 127 / 3 |
| 03-completion.zsh | 0 / 0 | 127 / 3 |
| 04-keybind.zsh | 0 / 0 | 2 / 1 |
| 05-prompt.zsh | 1 / 0 | 1 / 3 |
| 10-aliases.zsh | 0 / 0 | 127 / 21 |
| tools.zsh | 0 / 0 | 2 / 7 |

The isolated prompt file also returns 1 under zsh because its last conditional is false; this is not a zsh parsing error. The profile test does not establish SDK integration compatibility because no SDK is installed in that fixture.

## Ported behavior and limitations

| Area | bosh migration |
|---|---|
| Locale, editor, XDG, core dumps | Preserved, while honoring existing XDG and EDITOR values. Core dumps disabled by launcher. Locale availability remains host-dependent. |
| Rust, mise, language managers, pnpm, SDK | Existing bin/shim directories added once. Paths containing spaces tested. No generated initialization scripts are evaluated. Shims are not a claim of full manager integration. |
| NPM authentication | Existing token file exported to children as before. Tests use a synthetic token only. Environment explanations redact values. |
| Common aliases | Replaced with functions, preserving quoted arguments. ls color chosen by platform; Linux tested. Commands that shadow external names delegate through POSIX sh. |
| Navigation | `croot` replaces `cd-git-root`; `cproj` replaces the ghq ZLE widget; `cworktree` selects a worktree without zsh `git wt --init`. Ctrl-] now invokes cproj through a native widget, changes directory immediately, and preserves pending input. |
| direnv | Native JSON synchronization before each fresh prompt. Authorized load and unload tested through a PTY. No automatic `direnv allow`. Nested files still require bosh's tracing helper. |
| Plugins | bosh v1 startup plugin. Sheldon/zsh highlighting, suggestions, and completion plugins are not loaded. |
| History and completion | Opt-in shared JSONL history (10000 entries, 4 MiB), native reverse/prefix search, and basic completion. No zsh history import or compinit/compdef. |
| Prompt and keys | Native Git/context/status theme, Ctrl-P/N and Alt-p/n prefix search, Ctrl-R reverse search, Ctrl-] project widget, and blank-Enter listing. A native right-aligned directory/Git prompt is configured; this does not implement the zsh ZLE API. |
| Shell options | No auto_cd, auto_pushd, correction, REPORTTIME reporting, or setopt emulation. Plain cd no longer auto-lists. |
| Runtime-manager integration | rvm, nvm activation, anyenv discovery, opam environment, asdf shell functions, and mise shell hooks are not ported. Explicit shims cover only managers with an existing shim directory. |
| Miscellaneous legacy behavior | No dynamic SSH config rewrite, `a` alias manager or abbreviated blank-Enter listing. Use bosh-history list for history. Existing SSH configuration must be prepared separately. No local arbitrary `env` scripts sourced. |
| Platforms | Linux x86_64 validated. macOS/FreeBSD branches, Homebrew integration, and reattach-to-user-namespace clipboard wrapping have not been validated; the latter is no longer configured. |

`where` checks external commands, not bosh functions. Function helpers use a few `bosh_*` variables in the shell namespace because local variables are not yet implemented. Shell-function aliases are not textual aliases and may differ for unusual redirections or prefix assignments.

## Verification and adoption

`tests/test_bosh.py` applies files with the real chezmoi binary into a temporary destination, excluding all setup scripts. It verifies clean startup, noninteractive argument forwarding, custom XDG directories, whitespace in paths, path deduplication, token exports, source attribution, quoted command arguments, absence of zsh tool initialization, missing-binary errors, real tmux startup, and real interactive direnv load/unload. It checks stderr as well as exit status.

Run bosh's Rust tests, Clippy, formatting checks, and all three PTY scripts, including scripts/test_interactive_pty.py for widgets, history, and prompts. Full POSIX/zsh conformance, interactive feature parity, and prolonged daily use remain outstanding. The migration is usable for the explicitly tested subset; it does not justify changing the account login shell yet.

Adopt by applying only the three session targets in the README, then selecting the launcher in the terminal. Keep an existing zsh terminal open during evaluation. Existing zsh files provide rollback without changing account configuration.

## Native interactive feature validation

The isolated dotfiles tests also verify configured keys/widgets/theme, private history persistence, and Ctrl-] navigation followed by authorized direnv loading. Selector tests use deterministic ghq/peco stand-ins, while bosh's PTY suite separately exercises an interactive callback reading from the real terminal. The selected widget function is trusted code and may change directory; user editing buffers are not implicitly executed. The account login shell and real HOME remain unchanged by these tests.

The current migration keeps user/host on the left and Git/current directory on the right. Successful status 0 is hidden; failures appear as [exit: N]. Tab completion handles paths (including ~/), commands and native functions. Programmable zsh completion is not imported.
