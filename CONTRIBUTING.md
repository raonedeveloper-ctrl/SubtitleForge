# Contributing to SubtitleForge

Thanks for your interest in improving SubtitleForge.

## Before You Start

- Please be respectful and constructive.
- For bugs, include a reproducible sample (file snippet, command, and expected vs actual behavior).
- For feature requests, explain the real subtitle workflow/problem you are trying to solve.

## Development Setup

1. Fork and clone the repository.
2. Create a virtual environment.
3. Install development dependencies:

```bash
pip install -e ".[dev]"
```

## Running the Project

Web UI:

```bash
subtitleforge serve
```

CLI help:

```bash
subtitleforge --help
```

## Tests and Quality Checks

Run tests before opening a pull request:

```bash
pytest
```

Run lint/format checks:

```bash
ruff check .
ruff format --check .
```

If you add a bug fix, please include a regression test when practical.

## Pull Request Guidelines

- Keep PRs focused and small when possible.
- Describe the problem and the solution clearly.
- Update documentation if behavior or commands change.
- Do not include unrelated refactors.
- Do not add telemetry, external services, or secrets.
- Do not include copyrighted subtitle files you do not have permission to share.

## Commit Messages

Use clear, descriptive commit messages. Examples:

- `fix: handle BOM in SRT parser`
- `feat: add batch validation report output`
- `docs: clarify ASS conversion limitations`

## Reporting Security Issues

Please do not open public issues for sensitive security reports. See [SECURITY.md](SECURITY.md).
