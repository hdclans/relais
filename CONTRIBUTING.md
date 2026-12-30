# Contributing

## Layout

```
teampaste/          server package (Python standard library only)
  assets.py      the web files and texts, from the install folder or the single file
  config.py      TEAMPASTE_* settings
  i18n.py        the texts, in the language set or the browser's
  storage.py     commands, files, quota, 10-minute bin, expiry
  shield.py      per-address limits and blocks
  check.py       one-time browser check and pass cookie
  auth.py        shared password and sessions (TEAMPASTE_AUTH)
  oidc.py        sign-in through an OpenID Connect provider
  connection.py  one connection: TLS handshake, replies, request parsing
  access.py      access control: shield, network, host, origin, token, browser check
  login.py       session check and /auth/ routes
  handler.py     routes of the shared space (API list in its docstring)
  server.py      threaded HTTP(S) server, connection limits
  __main__.py    start: python3 -m teampaste
locales/         texts in French and English, for the server and the interface
web/             pages (app, browser check, sign-in), styles, animated background and the built interface
ui/              React sources of the interface
tests/           one test module per area, shared setup in helpers.py, a fake sign-in provider in fake_idp.py
deploy/          systemd unit, build of the single files (bundle.py for teampaste.pyz, PyInstaller for teampaste.exe)
docs/specs/      contracts of the larger features
```

Design notes and conventions: [AGENTS.md](AGENTS.md). The sign-in modes follow [docs/specs/authentication.md](docs/specs/authentication.md): a change of behaviour changes the spec in the same pull request.

## Run locally

```bash
TEAMPASTE_PORT=8080 python3 -m teampaste
```

Data goes to `./data`. Use `TEAMPASTE_DIR` to point elsewhere. The web files are read at start: restart after a change in `web/` or `locales/`.

`python3 deploy/bundle.py` builds `dist/teampaste.pyz`; `python3 tests/check_single_file.py dist/teampaste.pyz` starts it alone in an empty folder and uses it.

With a password, then with the fake provider of the tests, which signs its user in without a question:

```bash
TEAMPASTE_PORT=8080 TEAMPASTE_AUTH=password TEAMPASTE_PASSWORD=local-password python3 -m teampaste
```

```bash
python3 tests/fake_idp.py --port 8795 --client-id teampaste --client-secret local-secret --user ana@corp.fr &
TEAMPASTE_PORT=8080 TEAMPASTE_AUTH=oidc TEAMPASTE_URL=http://localhost:8080 TEAMPASTE_OIDC_ISSUER=http://localhost:8795 \
  TEAMPASTE_OIDC_CLIENT_ID=teampaste TEAMPASTE_OIDC_CLIENT_SECRET=local-secret python3 -m teampaste
```

## Tests

```bash
python3 -m unittest discover -s tests
```

Lint and coverage, as the CI runs them (tools pinned in `requirements-dev.txt`, settings in `pyproject.toml`):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check .
.venv/bin/coverage run -m unittest discover -s tests && .venv/bin/coverage report
.venv/bin/coverage report --include='teampaste/auth.py,teampaste/oidc.py' --fail-under=95
```

Coverage must stay at 90 % or more, and at 95 % or more for the two sign-in modules.

Interface lint and browser tests (Chromium, real servers in French, in English and in each sign-in mode, layouts from 320 to 1440 px, axe accessibility checks):

```bash
cd ui && npm ci && npm run lint
npx playwright install chromium && npm run e2e
```

The suite starts real servers on free ports, over HTTP and HTTPS, and runs its main parts a second time with the shield active. It needs nothing beyond Python 3.9 or later.

On GitHub, `.github/workflows/security.yml` also runs CodeQL on the code and OWASP ZAP against a running server. A new route goes in `tests/security/openapi.yaml`, so that ZAP attacks it. An alert that does not apply goes in `tests/security/zap.conf`, with the reason.

## Interface

After any change in `ui/src`, rebuild and commit `web/static/app.js` with the sources:

```bash
cd ui && npm ci && npm run build
```

The CI fails when the committed bundle does not match the sources.

## Releasing

A version is a promise to the people who installed TeamPaste, not a record of the work. Finished work waits on `main`, under `## Unreleased` in the changelog, and the version number changes only in the pull request that releases.

| Number | When |
|---|---|
| Patch, 1.1.**1** | The released version has a flaw someone can meet: a security problem at once, a bug as soon as it is fixed |
| Minor, 1.**2**.0 | A set of features worth an update, used for real on at least one site for two weeks |
| Beta, 1.2.0-**beta.1** | The next version is complete and needs those two weeks of real use |
| Major, **2**.0.0 | An update that needs action from the administrator: a setting, the data or the API changes |

Looks, texts, tests and documentation never justify a version alone. The READMEs install and describe `main`, which only takes changes that passed every check.

1. In the pull request, set the new version everywhere (a test checks it) and rename the `## Unreleased` section of `CHANGELOG.md` to `## X.Y.Z` (`## X.Y.Z-beta.N` for a beta, renamed again for the version itself). Turn what the READMEs announce for the next version into commands.
2. Once it is merged, tag `main` and push the tag:

   ```bash
   git tag -a vX.Y.Z -m "TeamPaste X.Y.Z" && git push origin vX.Y.Z
   ```

3. The `Release` workflow publishes the GitHub Release with that CHANGELOG section as notes, `teampaste.pyz`, `teampaste.exe`, their checksums and signed proofs of origin, then the image on ghcr.io. A beta is marked as a pre-release and never becomes the latest version, nor the `latest` image. The first time, check in the settings of the package that the image is public. It refuses a tag without a CHANGELOG section. For a tag that has no Release yet, run the workflow by hand, choosing the tag in "Use workflow from".

## Pull requests

- Work on a branch; `main` is protected and only takes pull requests.
- CI must pass: ruff, server tests on Python 3.9 and on 3.13 under coverage (90 % or more, 95 % for `auth.py` and `oidc.py`), ESLint, the interface build matching the committed bundle, `npm audit` with no high or critical issue, the browser tests, and the container started open, then with a password.
- Dependabot opens monthly update pull requests (actions, development tools, interface). An interface update needs `web/static/app.js` rebuilt in the pull request.
- Add a line to [CHANGELOG.md](CHANGELOG.md).
- Keep [README.md](README.md) (English) and [README.fr.md](README.fr.md) (French) in step, and so for each guide of `docs/` (`x.md` and `x.fr.md`).
- Every user-facing text goes in both languages, in `locales/fr.json` and `locales/en.json` (`server` and `ui` parts). Code, comments and commit messages are English.
- Pull requests are squash-merged.
