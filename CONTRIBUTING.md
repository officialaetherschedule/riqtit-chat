# Contributing to Riqtit

Thanks for taking the time to contribute!

## Reporting issues

- Search the existing issues first to avoid duplicates.
- Use the bug report template and fill in the setup information (version, deployment method, MongoDB and Node.js versions) — it makes triage much faster.
- For security issues, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

## Proposing features

Open an issue that describes the problem you want to solve and the proposed behavior before investing in a large implementation, so it can be discussed first.

## Opening pull requests

1. Fork the repository and create a feature branch.
2. Keep one concern per pull request so it can be reviewed — and reverted — on its own (see [docs/change-organization.md](docs/change-organization.md)).
3. Add a changeset for user-facing changes; this repository uses [Changesets](https://github.com/changesets/changesets) (see the `.changeset/` directory).
4. Make sure lint and unit tests pass locally: `yarn lint` and `yarn testunit` from the repository root.

Pull request titles use conventional-commit-style prefixes: `feat:`, `fix:`, `refactor:`, `chore:`, `docs:`, `ci:`, `test:`, `i18n:`.

## Code style

- Indentation uses tabs — enforced by [Prettier](https://prettier.io) (`.prettierrc`) and [EditorConfig](.editorconfig).
- Lint configuration lives in `.oxlintrc.json` and the workspace lint packages; run `yarn lint` before pushing.
- Comments should state intent, not mechanism — see [docs/code-comments.md](docs/code-comments.md).

## Development setup

See [docs/getting-started.md](docs/getting-started.md) for prerequisites and the first run, or the Development section of the [README](README.md) for the short version.
