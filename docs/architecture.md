# How ZEUS processes data

[Overview](../README.md) · [Test instructions](../CONTRIBUTING.md)

## Two local entry points

```mermaid
flowchart TD
    subgraph Browser
        A["index.html + ui.js"] --> B["cost.js · estimate"]
        B --> C["Totals, CSV, print"]
    end
    subgraph Python
        D["zeus.py · build"] --> E["lead_io.py · preview_import"]
        E --> F["Review JSON"]
        E --> G["Filter and assign views"]
        G --> H["Excel and Markdown writers"]
    end
```

[build.py](../workshop/build.py) embeds both scripts in a single HTML document. After download, the browser reads no remote resources. The form holds the current values in memory. Resetting the page discards edits. The download handler creates a CSV from the enabled inputs and totals.

## Pricing contract

[estimate](../workshop/cost.js) expects a validated object. The browser handles input bounds, required fields and operation selection. Direct callers must provide numeric values in the units below.

| Inputs | Meaning |
| --- | --- |
| qty, stock | Positive integer quantity and material cost per piece |
| laser, powder | Boolean switches for each operation |
| length, meter, holes, pierce, setup | Metres per part, cost per metre, pierces per part, cost per pierce, one batch fee |
| width, height, faces, area | Millimetres, one or two faces, optional total m² per piece |
| layers, rate, prep | Positive integer layers, cost per m² per layer, one batch fee |
| markup, minimum | Percentage on subtotal and minimum batch price |

The return object contains length in metres, surface in square metres before multiplying by layers, and six monetary values. They are cut, coat, material, base, total and unit. Computation uses JavaScript numbers. The UI displays currency rounded to kopecks, while the CSV records totals to four decimals. Keep the unrounded batch value when comparing options.

## Spreadsheet contract

```sh
python zeus.py contacts.xlsx private-results --sheet "Leads"
```

Choose a new directory for every run. When there are multiple visible sheets, pass the exact sheet name. Supported inputs are XLSX, CSV and TSV up to 20 MiB, 5,000 data rows and 100 columns. XLS and XLSM are unsupported.

| Header | Russian alias | Handling |
| --- | --- | --- |
| company | Компания | A missing company name blocks export |
| city, segment | Город, Сегмент | Optional descriptive fields |
| email | Почта | Can remain in the JSON preview even when absent from a report |
| opt_out | Не писать | Use yes to mark do-not-contact |
| next_action | Следующее действие | Replaced by a do-not-contact instruction for opted-out records |
| id, company_key | ID клиента, Устойчивый ключ | Existing identifiers can trigger review in a fresh CLI session |

See [ALIASES and validation logic](../lead_io.py) for the full mapping. The CLI starts with no existing records. It assigns local IDs from source row numbers. It does not merge multiple imports or deduplicate by company name.

### Inspect a preview in Python

```python
from pathlib import Path
from lead_io import preview_import

source = Path("examples/demo.csv")
data = preview_import(source.read_bytes(), source.name)
if data["issues"]:
    raise ValueError(data["issues"])
for row in data["rows"]:
    print(row["_row"], row["_action"], row["_warnings"])
```

A create action alone is insufficient. The CLI also requires an empty warning list. The review count measures rows withheld from the reports. The attention view contains exported records, including opt-outs. These two counts describe different groups.

| File | Contents | Retention |
| --- | --- | --- |
| review.json | Parsed fields, mapping, warnings and decisions | Keep private, including rejected rows |
| report.xlsx | Clients, contact views, statistics and event sheets | Snapshot, not a backup of all input fields |
| report.md | Subset of columns for a private Obsidian vault | Check vault sync settings before copying |

The Python library accepts an event list for exports. The CLI passes an empty list. Empty event views indicate no history was supplied. They do not prove a customer has never been contacted.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Output directory already exists | Choose another path to preserve the earlier report |
| Missing company | Check the selected sheet and first-row headers |
| Numbers change after toggling an operation | Its setup or preparation fee is removed as well |
| Width edits have no effect | Set exact area to zero to use rectangular dimensions |
| Price stays fixed | Check the minimum order floor |
