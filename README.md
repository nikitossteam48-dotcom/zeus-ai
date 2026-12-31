# ZEUS AI · Workshop toolkit

Offline tools for small fabrication teams, from quoting cut parts to reviewing customer spreadsheets. No server, API key or cloud account required.

**[Download the standalone calculator](https://raw.githubusercontent.com/nikitossteam48-dotcom/zeus-ai/main/workshop/ZEUS.html)** · [Русская инструкция](GUIDE.ru.md) · [Example CRM report](examples/sample.md)

## Laser cutting and powder coating

Save ZEUS.html and open it in a browser. The Russian interface supports separate or combined operations, per-piece and batch totals, setup charges, price floors, CSV and print-to-PDF. Rates are illustrative. No form data leaves the page.

| Operation | Calculation |
| --- | --- |
| Laser | quantity × (cut length × metre rate + pierces × pierce rate) + setup |
| Coating | quantity × surface per part × layers × rate + preparation |
| Material | quantity × stock cost per piece |
| Quote | larger of order minimum and combined cost with percentage markup |

Use exact surface area for bent parts. The automatic estimate uses rectangular faces only. No nesting, kerf compensation, tax or delivery is included. Default inputs yield 1,200 RUB for cutting, 1,400 RUB for coating and 1,000 RUB for stock. With 20% markup the order totals 4,320 RUB for ten parts.

Run `node workshop/test.js` to check the pricing model and `python workshop/build.py` to rebuild the single file. Browser tests in CI check mobile and desktop widths and CSV download.

**Related Android project** · [ZeusINC](https://github.com/nikitossteam48-dotcom/ZeusINC) contains the Kotlin order and measurement app. It has its own source tree and configuration. This toolkit does not connect to its backend.

## Offline CRM reports

Turn a contact spreadsheet into a review queue, an Excel workbook and a Markdown note for Obsidian. Extracted from the ZEUS sales desk. Runs locally with the Python standard library. No account, model, email service or API key is required.

## Try it in one minute

From this repository with Python 3.11 or newer, run

    python zeus.py examples/demo.csv out
    python -m unittest -v

Expect `{"exported": 2, "review": 1}`. Open [the sample note](examples/sample.md) or inspect the new out directory. North Workshop appears in the contact view. Sample Studio opted out and appears under review with a do-not-contact label. Test Works has a formula-like segment and is held back.

| File | What to check |
| --- | --- |
| review.json | Parsed fields, row numbers, decisions and warnings, including excluded rows |
| report.xlsx | Client list, workflow views, statistics and event sheets |
| report.md | Compact tables for a private Obsidian vault |

## Use your own data

    python zeus.py contacts.xlsx private-results --sheet "Leads"

Choose a new destination each time. If there are multiple visible sheets, select one explicitly. CSV and TSV also work. Use company or Компания for the business name. Optional columns include city, segment, email, opt_out and next_action. Use yes for an opt-out. English and Russian headers are accepted. Report headings and diagnostics are in Russian.

The input limit is 20 MiB, 5,000 data rows and 100 columns. Legacy XLS and macro-enabled XLSM files are unsupported. Only recognized fields are parsed. Keep the original file. The report is a selected view and omits some fields such as email, which can still appear in review.json.

## Behaviour and limits

The CLI starts with an empty client list on each run. It exports only warning-free create candidates. Row IDs are local to the snapshot. Existing IDs and conflicting identifiers can require review. Check duplicates and restrictions across files manually. A report never authorizes outreach. The CLI sends nothing and has no access to prior contact history.

For applications with existing records, call the library directly.

```python
from pathlib import Path
from lead_io import preview_import, export_obsidian

source = Path("examples/demo.csv")
preview = preview_import(source.read_bytes(), source.name, existing=[])
print(preview["counts"])
note = export_obsidian([{"id": "1", "name": "Demo"}], [])
print(note.decode("utf-8"))
```

The second export argument is an event list. The CLI supplies an empty list, so no replies or contacts are inferred. The CRM module only reviews and exports data.

## Contributing

Run the tests and include a synthetic regression case with parser changes. See [security guidance](SECURITY.md). MIT license.
