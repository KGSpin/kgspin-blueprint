# Contributing

Thank you for your interest. Bug reports, documentation fixes and pull requests are welcome.

## Code of conduct

Be respectful and constructive in issues, reviews and discussion. Report conduct concerns to **info@kgspin.pro**.

## Licence of contributions

This project is licensed under the Apache License, Version 2.0. By contributing, you agree that your contribution is
licensed under the same licence (Apache-2.0 section 5). There is **no contributor licence agreement (CLA)**.

## Developer Certificate of Origin (DCO)

Every commit must be signed off to certify the Developer Certificate of Origin 1.1
(https://developercertificate.org/). Sign off with:

```bash
git commit -s
```

which adds this line to the commit message, using your real name and an e-mail address you control:

```
Signed-off-by: Your Name <your.email@example.org>
```

Pull requests with unsigned commits cannot be merged. To sign off commits you already made:
`git rebase --signoff <base>`, then force-push your branch.

## Setting up

The project installs from source (it is not on PyPI), and it is not a buildable Python package: it is data plus the
scripts that read it, run from the repository root. From a clone, with [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

which installs the locked development dependencies into `.venv`.

## Running the tests

```bash
uv run pytest tests
```

All kept tests must pass before a pull request is merged. No test downloads a model or needs network access. If you
change behaviour, add or update a test.

## Pull requests

- Keep each pull request to one change, with a short description of what and why.
- Do not commit credentials, personal data, model weights, or data you do not have the right to redistribute.

## Reporting security issues

Do not open a public issue. Follow [SECURITY.md](SECURITY.md).
