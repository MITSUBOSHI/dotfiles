# Repository review and CI policy

The sole code owner is `@MITSUBOSHI`, declared for all files in `.github/CODEOWNERS` on main. An active main-branch ruleset requires a pull request, one approving code-owner review, resolution of review conversations, up-to-date required CI checks, and dismissal of stale approvals after new commits.

The ruleset has exactly one named-user bypass: MITSUBOSHI (GitHub user ID 8204936), in `always` mode. This permits the owner to push directly to main without a PR or successful pre-push CI checks. Other users, including any future administrators, are not included in this exception. This is not a blanket administrator bypass. Separate classic branch protection continues to prohibit force pushes and deletion for everyone, including the owner.

GitHub does not permit a pull-request author to approve their own PR. Owner-controlled direct pushes provide an operational path without self-approval. GitHub's ruleset bypass also permits owner-initiated PR merges without satisfying the bypassed requirements; it cannot be limited only to commits authored by that owner. External contributions should still receive an explicit MITSUBOSHI review. The exception does not grant anyone repository write access.

CI execution approval remains independent: even a direct main push by MITSUBOSHI creates jobs that wait for MITSUBOSHI's explicit environment approval. No CI jobs are automatically approved by this exception.

## CI approval is separate from code review

Every CI job uses the `ci-owner-approval` environment. Its sole required reviewer is MITSUBOSHI, with administrator bypass disabled. Self-review prevention is disabled for this environment so MITSUBOSHI can manually approve CI runs they initiated. This does not allow self-approval of PR reviews. No environment secrets are configured for CI.

All external contributors require approval for workflows from forks, including contributors with previously merged changes. GitHub's fork-approval screen permits any repository writer to authorize a run; currently MITSUBOSHI is the only writer/admin. After that authorization, protected-environment approval is still required before the configured jobs start. For regular PRs and main pushes, the environment gate applies directly. Opening a PR, pushing a commit, or approving a code review does not automatically approve CI execution.

To run CI, inspect the proposed workflow/code changes, authorize the fork workflow if GitHub requests it, and use **Review deployments** in the Actions run to approve `ci-owner-approval`. New runs require new approvals. Automation must not approve this gate using the owner's credentials merely to make checks pass.

Workflows use GitHub-hosted runners, read-only repository permissions, pinned action commits, and checkout without persisted credentials. They do not use `pull_request_target` or privileged deployment secrets. A PR cannot change branch protection or environment settings through its read-only Actions token.

## Trust boundary

Environment protection applies only to jobs referencing that environment. A contributor can propose a changed workflow that removes it; the repository-level all-external-contributors policy is the first gate for that untrusted workflow. Do not grant write/admin access to external contributors just so they can send PRs. Adding other writers changes who can authorize fork runs and therefore requires reviewing this policy. Owners/admins retain the ability to deliberately change repository settings; repository code cannot prevent that administrative action.

CODEOWNERS and workflow files in Git are not enough by themselves. GitHub-side protection must remain enabled, and CODEOWNERS from the PR's base branch must remain present. These settings are installed directly on main separately from feature PRs.

## Checks

Required GitHub Actions check name: `Dotfiles checks`.

CI checks zsh syntax, chezmoi-rendered setup-script syntax without executing setup scripts, launcher syntax, and Python syntax. The mandatory .github/ci-contract.json declares whether native bosh integration is required. Native mode fails if the configuration, launcher, or test file is missing; existing native files cannot silently opt out. It tests the isolated chezmoi/tmux/direnv/widget/history suite against both a pinned baseline and current bosh main. Legacy main explicitly uses native_bosh=false until the migration is merged. Repeated isolated chezmoi application must preserve unmanaged Git configuration and be idempotent. chezmoi is pinned to a release and verified by SHA-256. Dependency checkouts are siblings of the dotfiles source, so chezmoi cannot accidentally deploy build outputs.

Approval controls whether these checks execute; waiting for approval is not a successful check.

## References

- [Code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)
- [Required PR reviews and self-approval](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews)
- [Approving fork workflows](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/approve-runs-from-forks)
- [Environment protection](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)
