# End-to-end tests

Builds the site from `data/articles.json`, serves it on localhost, opens it in
Chromium at desktop, tablet and phone sizes, and saves screenshots to
`e2e/screenshots/`. It never touches AWS.

```bash
pip install -r requirements-e2e.txt
playwright install chromium
pytest e2e
```

On pull requests the `E2E` workflow runs the same thing and attaches the
screenshots to the run as a downloadable `screenshots` artifact.
