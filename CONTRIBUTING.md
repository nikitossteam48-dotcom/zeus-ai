# Contributing to ZEUS

Use invented company names and rates. Do not attach real client files to a public issue or pull request. Read [SECURITY.md](SECURITY.md) before reporting a data handling issue.

## Reproduce the baseline

Run from the root with Python 3.11+ and Node.js 20+.

```sh
python -m unittest -v
node workshop/test.js
python workshop/build.py
git diff --exit-code workshop/ZEUS.html
```

The Python suite checks preview decisions, opt-outs, invalid formats, sheet selection, Markdown escaping, workbook XML and overwrite protection. The Node suite checks the pricing examples in the guide.

## Choose a change

| Area | Edit | Verify |
| --- | --- | --- |
| Formula | workshop/cost.js | Add an input and expected breakdown to workshop/test.js |
| Calculator fields | workshop/index.html and workshop/ui.js | Rebuild ZEUS.html and test the single file offline |
| Import rules | lead_io.py | Add a synthetic row to test_zeus.py and assert the warning or decision |
| Report routing | zeus.py | Verify both review.json and the exported views |

Chrome verification runs in [GitHub Actions](.github/workflows/tests.yml). To run it locally with Google Chrome installed, run the following in a disposable checkout.

```sh
npm install --no-save --ignore-scripts playwright@1.56.1
node workshop/browser.cjs
```

The browser check opens the bundled file at 375 and 1440 pixels. It verifies horizontal fit, default price, a single operation, disabled export when no service is selected, reset and the downloaded CSV.

For a pull request, describe the input, previous behaviour, expected output and tests run. Explain any changes to units, rounding or contact restrictions. Update the worked example when defaults change.
