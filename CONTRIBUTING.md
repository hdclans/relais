# Contributing

## Layout

```
relais/          server package (Python standard library only)
  config.py      RELAIS_* settings
  i18n.py        texts of the chosen language
  storage.py     commands, files, quota, 10-minute bin, expiry
  shield.py      per-address limits and blocks
  check.py       one-time browser check and pass cookie
  handler.py     HTTP routes and access control (API list in its docstring)
  server.py      threaded HTTP(S) server, connection limits
  __main__.py    start: python3 -m relais
locales/         texts in French and English, for the server and the interface
web/             pages, styles, animated background and the built interface
ui/              React sources of the interface
tests/           one test module per area, shared setup in helpers.py
deploy/          systemd unit
```

Design notes and conventions: [AGENTS.md](AGENTS.md).

## Run locally

```bash
RELAIS_PORT=8080 python3 -m relais
```

Data goes to `./data`. Use `RELAIS_DIR` to point elsewhere.

## Tests

```bash
python3 -m unittest discover -s tests
```

Lint and coverage, as the CI runs them (tools pinned in `requirements-dev.txt`, settings in `pyproject.toml`):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check .
.venv/bin/coverage run -m unittest discover -s tests && .venv/bin/coverage report
```

Coverage must stay above 90 %.

Interface lint and browser tests (Chromium, two real servers in French and English, layouts from 320 to 1440 px, axe accessibility checks):

```bash
cd ui && npm ci && npm run lint
npx playwright install chromium && npm run e2e
```

The suite starts real servers on free ports, over HTTP and HTTPS, and runs a second time with the shield active. It needs nothing beyond Python 3.9 or later.

## Interface

After any change in `ui/src`, rebuild and commit `web/static/app.js` with the sources:

```bash
cd ui && npm ci && npm run build
```

The CI fails when the committed bundle does not match the sources.

## Releasing

1. In the pull request, set the new version everywhere (a test checks it) and open its `## X.Y.Z` section at the top of `CHANGELOG.md`.
2. Once it is merged, tag `main` and push the tag:

   ```bash
   git tag -a vX.Y.Z -m "Relais X.Y.Z" && git push origin vX.Y.Z
   ```

3. The `Release` workflow publishes the GitHub Release with that CHANGELOG section as notes. It refuses a tag without one. For a tag that has no Release yet, run the workflow by hand with the tag name.

## Pull requests

- Work on a branch; `main` is protected and only takes pull requests.
- CI must pass: ruff, server tests on Python 3.9 and on 3.13 under coverage (90 % or more), ESLint, the interface build matching the committed bundle, `npm audit` with no high or critical issue, and the browser tests.
- Dependabot opens monthly update pull requests (actions, development tools, interface). An interface update needs `web/static/app.js` rebuilt in the pull request.
- Add a line to [CHANGELOG.md](CHANGELOG.md).
- Keep [README.md](README.md) (English) and [README.fr.md](README.fr.md) (French) in step.
- Every user-facing text goes in both languages, in `locales/fr.json` and `locales/en.json` (`server` and `ui` parts). Code, comments and commit messages are English.
- Pull requests are squash-merged.
