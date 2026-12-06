# Contributing to GigSonar

Thanks for helping. Small, focused pull requests are easiest to review.

## Set up

```bash
git clone https://github.com/Markoksa/gigsonar.git && cd gigsonar
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
gigsonar --demo
```

## Ground rules

- **No auto-outreach.** GigSonar finds leads. It must never message clients or send proposals.
- **No Upwork or LinkedIn automation or scraping.** Email alerts the user receives themselves are fine.
- **Respect source terms.** New sources must use an official API, a public feed, or the user's own data.
- **No secrets in the repo.** Tokens live in `.env`. Tests use fakes.
- **Keep the score explainable.** Every point must show up in the lead breakdown.

## Adding a source

1. Add an adapter in `src/gigsonar/sources/` that returns posts in the shared model.
2. Register it in the pipeline and add an on/off setting in `config.py`.
3. Add a test with a recorded response (no live network in unit tests).
4. Mention it in the README and CHANGELOG.

## Pull requests

- Run `pytest` and make sure it passes.
- Describe what changed and why. Add a screenshot for any UI change, dark and light.
- UI text should be plain English a non-technical user understands.

## Reporting bugs

Use the issue templates. Include your Python version, OS, and the source that misbehaved. Do not paste tokens or chat IDs.
