# Contributing

Thanks for helping make `visual-qa` sharper, faster, and more reliable!

## Development Setup

```bash
git clone https://github.com/supereric918/visual-qa.git
cd visual-qa
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
pip install -e .
playwright install chromium-headless-shell
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

Try the CLI on the bundled example fixtures:

```bash
visual-qa examples/good-page.html
visual-qa examples/buggy-page.html --strict
```

## Pull Request Guidelines

1. Keep changes focused and minimal — one concern per PR.
2. Preserve local-only safety by default. Any change touching URL validation or runtime request filtering must include unit tests covering bypass attempts (subdomains, userinfo tricks, non-local redirects, remote `file://` hosts).
3. Avoid heavy new dependencies. Standard library + `Pillow` + `playwright` is the intentional footprint.
4. Keep compatibility with Python 3.10+ (`from __future__ import annotations`).
5. Never commit personal paths, cookies, credentials, or private site screenshots.

## Ideas Welcome

- New deterministic DOM/CSS layout checks with low false-positive rates
- Improved optical balance heuristics for SVG/icon pairs
- Cross-platform browser detection improvements (Windows/Linux/macOS)
- Agent Skill integration snippets for additional coding assistants

## Contribution License (Inbound = Outbound)

By submitting a pull request or patch, you agree that your contribution is licensed under the repository's [MIT License](LICENSE).
You confirm that you have the right to submit the contribution and that it contains no conflicting third-party or confidential code.
