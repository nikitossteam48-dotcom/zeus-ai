"""Offline reporting for ZEUS contact spreadsheets."""
import argparse
import json
from pathlib import Path
import lead_io


def build(source, target, sheet=None):
    with source.open('rb') as stream:
        preview = lead_io.preview_import(stream.read(lead_io.LIMIT_BYTES + 1),
                                         source.name, sheet=sheet)
    if preview['issues']:
        raise ValueError(' / '.join(preview['issues'] + preview['sheets']))
    leads = []
    for row in preview['rows']:
        if row['_action'] != 'create' or row['_warnings']:
            continue
        lead = {k: v for k, v in row.items() if not k.startswith('_')}
        lead['id'] = 'row-' + str(row['_row'])
        if lead.get('opt_out'):
            lead['status'] = 'attention'
            lead['next_action'] = 'Не связываться / Do not contact'
        leads.append(lead)
    summary = dict(exported=len(leads), review=len(preview['rows']) - len(leads))
    preview['summary'] = summary
    files = {'review.json': json.dumps(preview, ensure_ascii=False, indent=2).encode(),
             'report.xlsx': lead_io.export_xlsx(leads, []),
             'report.md': lead_io.export_obsidian(leads, [])}
    target.mkdir(mode=0o700)
    for name, data in files.items():
        (target / name).write_bytes(data)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path, help='New directory for private reports')
    parser.add_argument('--sheet', help='Exact XLSX sheet name')
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.source, args.target, args.sheet)))
    except (OSError, ValueError) as error:
        parser.error(str(error))
