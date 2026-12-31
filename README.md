![ZEUS workshop toolkit · Ten 500 × 400 mm parts for 4,320 rubles](docs/cover.svg)

# ZEUS AI · Workshop toolkit

[![Tests](https://github.com/nikitossteam48-dotcom/zeus-ai/actions/workflows/tests.yml/badge.svg)](https://github.com/nikitossteam48-dotcom/zeus-ai/actions/workflows/tests.yml)
[![License MIT](https://img.shields.io/badge/license-MIT-103c35)](LICENSE)
[**Русская версия**](GUIDE.ru.md) · [Architecture](docs/architecture.md) · [Contributing](CONTRIBUTING.md)

A fabrication shop needs two answers before sending a quote. How much will the batch cost? Which customer records need a second look? ZEUS provides two independent tools that run locally, without a server or API keys.

| I want to… | Start here | Output |
| --- | --- | --- |
| Price a laser cutting or coating job | [Download ZEUS.html](https://github.com/nikitossteam48-dotcom/zeus-ai/raw/refs/heads/main/workshop/ZEUS.html) and open it in a browser | Unit price, batch total, CSV, print view |
| Review a contact list | Run [the Python example](#review-a-contact-list) | Review JSON, Excel workbook, Obsidian note |
| Understand the calculation | [Walk through the order in Russian](docs/order.ru.md) | Itemized costs and five alternatives |

The calculator and report labels are in Russian. The examples below use synthetic data and illustrative rates.

## Price ten steel panels

![Calculator showing cutting, coating, setup, material and a total of 4,320 RUB](docs/desktop.png)

[Full desktop image](docs/desktop.png) · [Phone layout](docs/mobile.png) · [Pricing code](workshop/cost.js) · [Calculation tests](workshop/test.js)

Open the calculator with its defaults. The drawing shows the **outer dimensions**. The cut length and pierce count come from a separate CAM estimate. They cannot be inferred from the bounding rectangle.

| Cost | Inputs for ten parts | Batch |
| --- | --- | ---: |
| Stock | 10 × 100 ₽ | 1,000 ₽ |
| Cutting | 10 × (2 m × 40 ₽/m + 3 pierces × 5 ₽) + 250 ₽ setup | 1,200 ₽ |
| Coating | 10 × 0.5 m × 0.4 m × 2 faces × 1 layer × 300 ₽/m² + 200 ₽ prep | 1,400 ₽ |
| Subtotal | Stock and both operations | 3,600 ₽ |
| Markup | 20% of subtotal | 720 ₽ |
| **Quote** | **432 ₽ per part** | **4,320 ₽** |

```mermaid
flowchart TD
    A["Material · 1,000 ₽"] --> D["Subtotal · 3,600 ₽"]
    B["Laser · 1,200 ₽"] --> D
    C["Coating · 1,400 ₽"] --> D
    D --> E["Apply markup · 4,320 ₽"]
    E --> F["Use the higher of marked-up price and order minimum"]
    F --> G["Batch price ÷ quantity = unit price"]
```

**Try a change.** Set the order minimum to 5,000 ₽. The price becomes 500 ₽ per part. Reset, then turn off coating. The quote falls to 2,640 ₽ because coating preparation is also removed. Stock is still included.

For bent parts, enter the measured area of all coated surfaces per part. A positive area overrides dimensions and face count. Layer count still applies. Nesting, cut path generation, tax and delivery are outside the calculation.

## Review a contact list

From the repository root, using Python 3.11 or newer with no third-party packages, run

```sh
python zeus.py examples/demo.csv out
```

Expected console output is `{"exported": 2, "review": 1}`. Open the [input](examples/demo.csv) next to the [resulting note](examples/sample.md).

| Demo company | Decision | Where to find it |
| --- | --- | --- |
| North Workshop | Clean record | Contact view |
| Sample Studio | Opted out | Attention view with a do-not-contact label |
| Test Works | Formula-like segment | Warning in review.json only |

```mermaid
flowchart TD
    A["CSV, TSV or XLSX"] --> B["Preview recognized fields"]
    B --> C["review.json · all parsed rows"]
    B --> D{"New candidate without warnings?"}
    D -->|No| E["Hold for review"]
    D -->|Yes| F{"Opted out?"}
    F -->|Yes| G["Attention · do not contact"]
    F -->|No| H["Contact view"]
    G --> I["Excel and Markdown snapshots"]
    H --> I
```

**Exported means included in a report.** No messages are sent. The review file can contain personal data even when a row was excluded from the report. Keep all three files outside public repositories.

[Input schema and Python API](docs/architecture.md#spreadsheet-contract) · [Privacy guidance](SECURITY.md) · [Regression tests](test_zeus.py)

## Project boundaries

The calculator and CRM utility work independently. Neither syncs files, runs a model or accesses a production CRM. [ZeusINC](https://github.com/nikitossteam48-dotcom/ZeusINC) is a separate Kotlin project for Android measurements and orders. No Android installation is needed here.

## Development

Run `python -m unittest -v` and `node workshop/test.js` from the repository root. The [CI workflow](.github/workflows/tests.yml) also rebuilds the offline bundle and exercises Chrome at two screen widths.

[How to make a change](CONTRIBUTING.md) · [MIT license](LICENSE)
