# CI regression coverage

`Dotfiles checks` validates the declared configuration mode, parses zsh and rendered setup scripts, and applies chezmoi twice in a disposable HOME. It checks idempotence, preservation of an unmanaged Git configuration file, and exclusion of repository tooling from HOME. Three contract tests ensure missing native tests and malformed mode declarations fail rather than silently skip coverage.

This branch declares `native_bosh: true` in `.github/ci-contract.json`. Its ten native session tests cover startup, argument forwarding, PATH deduplication, synthetic token provenance, XDG paths with spaces, failed directory changes, private history and bindings, missing executables, command wrappers, tmux startup, and authorized/unauthorized direnv behavior. Unauthorized `.envrc` code must not execute. No personal credentials or host configuration are used.

Native tests run against both a fixed bosh baseline and current bosh main. The latter checkout logs its commit so a drift failure can be reproduced. The bosh repository also tests its candidate binary against a pinned revision of this configuration; update that fixture deliberately when the supported configuration changes.

Run locally with chezmoi, zsh, direnv, tmux, and a built bosh:

```sh
python3 scripts/check-config.py
python3 -m unittest discover -s scripts -p 'test_*.py'
BOSH_BIN=/absolute/path/to/bosh timeout 120s python3 tests/test_bosh.py
```

The legacy main branch explicitly declares native coverage disabled until the native migration is merged. It validates configuration deployment but does not claim native session coverage. Syntax checks do not establish compatibility of every zsh plugin, and these tests do not execute machine-provisioning scripts or validate every optional external application. CI execution still requires MITSUBOSHI's environment approval; a waiting run is not a passing run.
