# Contributing

Thanks for taking a look. Bug reports with a public video link are the most useful thing you can send: they become test cases.

## Setup

```bash
git clone https://github.com/MayaLandman/scroll-spot.git
cd scroll-spot
python -m venv .venv && source .venv/bin/activate
make install        # package with every extra, dev tools, pre-commit hooks
```

## Before opening a pull request

```bash
make check          # ruff, mypy and the test suite with the coverage gate
```

CI runs the same checks on Python 3.11, 3.12 and 3.13, and builds the Docker image.

## Guidelines

- Keep pull requests small and focused, with a test for new behaviour.
- Tests must not use the network or a real LLM. Use the fakes in `tests/`, local files, or the synthetic clips from `scripts/make_synthetic_eval.py`.
- If a change affects extraction quality, run `make eval` before and after and put the numbers in the pull request.
- Never commit API keys or cookies. `.env` is ignored by git, and the pre-commit hooks check for private keys.
