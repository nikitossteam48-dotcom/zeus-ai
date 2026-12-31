"""Local, read-only Excel/CSV preview and inert workbook/Markdown exports.

No network, macros, formula calculation, implicit merge, or contact actions.
"""
import csv
from collections import Counter, defaultdict
from html import escape
from io import BytesIO, StringIO
import posixpath
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
LIMIT_BYTES = 20 * 1024**2
LIMIT_XML = 48 * 1024**2
LIMIT_ROWS, LIMIT_COLS = 5000, 100
VIEW_NAMES = {"to_contact": "Кому написать", "working": "В работе",
              "attention": "Требует внимания", "complete": "Касания завершены"}
ALIASES = {
    "id": ["id", "lead_id", "id клиента"],
    "name": ["name", "company", "компания", "организация", "контрагент", "название"],
    "email": ["email", "e-mail", "рабочая почта", "почта"],
    "city": ["city", "город", "населенный пункт"],
    "segment": ["segment", "сегмент"],
    "company_key": ["company_key", "устойчивый ключ"],
    "opt_out": ["opt_out", "не писать", "отказ от контакта", "контакт ограничен"],
    "detail": ["detail", "источник и факт", "основание"],
    "note": ["note", "заметка", "примечание"],
    "location": ["location", "адрес", "адрес точки", "точка / адрес"],
    "inn": ["inn", "инн"],
    "source_url": ["source_url", "источник", "ссылка"],
    "source_date": ["source_date", "проверено", "дата проверки"],
    "verified_fact": ["verified_fact", "подтвержденный факт", "факт"],
    "fit": ["fit", "почему подходит"],
    "channel": ["channel", "разрешенный рабочий канал", "рабочий канал"],
    "next_action": ["next_action", "следующее действие"],
    "deal_stage": ["deal_stage", "этап сделки"],
}
MAX = {"name": 240, "email": 254, "city": 120, "segment": 120, "id": 120,
       "company_key": 250, "detail": 1200, "note": 1200}
STOP = {"да", "yes", "1", "true", "не писать", "отказ", "запрещено"}
STABLE = re.compile(r"(?:inn:\d{10}(?:\d{2})?:[^\s]+|external:[a-z0-9._-]+:[^\s]+)\Z")
FORMULA = re.compile(r"^[\s\u200b]*[=+@\-]")
EVENT_HEADERS = ["ID события", "ID клиента", "Тип", "Зафиксировано", "Описание"]
CLIENT_HEADERS = ["ID клиента", "Компания", "Город", "Точка / адрес", "ИНН", "Сегмент",
                  "Источник", "Проверено", "Подтверждённый факт", "Почему подходит",
                  "Разрешённый рабочий канал", "Контакт ограничен", "Касание 1 подтверждено",
                  "Касание 2 подтверждено", "Ответ получен", "Требует внимания",
                  "Следующее действие", "Этап сделки", "Обновлено", "Рабочий список"]

def _string(v):
    return str(v) if v is not None else ""

def _normal(v):
    return " ".join(unicodedata.normalize("NFKC", _string(v)).casefold().replace("ё", "е").split())

def _xml(archive, part):
    if part not in archive.namelist():
        raise ValueError("Повреждённая структура XLSX")
    raw = archive.read(part)
    if b"\x00" in raw or re.search(br"<!\s*(?:DOCTYPE|ENTITY)\b", raw, re.I):
        raise ValueError("Небезопасный XML в XLSX")
    return ET.fromstring(raw)

def _xlsx(data, wanted):
    with zipfile.ZipFile(BytesIO(data), "r") as z:
        members = z.infolist()
        if (len(members) > 2000 or len({m.filename for m in members}) != len(members)
                or sum(m.file_size for m in members) > LIMIT_XML
                or any("vbaproject" in m.filename.casefold() or m.flag_bits & 1 for m in members)):
            raise ValueError("Макросы, шифрование или слишком большой XLSX не поддерживаются")
        book = _xml(z, "xl/workbook.xml")
        links = _xml(z, "xl/_rels/workbook.xml.rels")
        rels = {l.get("Id"): l.get("Target") for l in links
                if l.get("TargetMode") != "External"
                and _string(l.get("Type")).endswith("/worksheet")}
        elements = {s.get("name"): s for s in book.findall(".//{" + NS + "}sheet")
                    if s.get("state", "visible") == "visible"}
        sheets = list(elements)
        if not sheets:
            raise ValueError("Нет видимых листов")
        if wanted is None and len(sheets) != 1:
            return sheets, None, []
        selected = wanted or sheets[0]
        if selected not in elements:
            raise ValueError("Выбранный видимый лист не найден")
        target = rels.get(elements[selected].get("{" + REL + "}id"))
        if not target:
            raise ValueError("Нет внутренней ссылки на видимый лист")
        target = posixpath.normpath(target.strip("/") if target.startswith("/") else "xl/" + target)
        if not re.fullmatch(r"xl/worksheets/[^/]+\.xml", target):
            raise ValueError("Неподдерживаемый путь листа")
        root = _xml(z, target)
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            strings = _xml(z, "xl/sharedStrings.xml")
            shared = ["".join(el.text or "" for el in s.iter("{" + NS + "}t")) for s in strings]
        rows = []
        for i, row in enumerate(root.findall(".//{" + NS + "}sheetData/{" + NS + "}row"), 1):
            if i > LIMIT_ROWS + 1:
                raise ValueError("Разделите таблицу: лимит 5000 записей")
            row_number = int(row.get("r") or i)
            cells, formulas = {}, set()
            for j, cell in enumerate(row.findall("{" + NS + "}c")):
                address = cell.get("r", "")
                m = re.fullmatch(r"([A-Z]+)[0-9]+", address)
                ci = j
                if m:
                    ci = 0
                    for letter in m.group(1):
                        ci = ci * 26 + ord(letter) - 64
                    ci -= 1
                if not 0 <= ci < LIMIT_COLS:
                    continue
                tag = cell.get("t")
                v = cell.findtext("{" + NS + "}v", default="")
                if cell.find("{" + NS + "}f") is not None:
                    formulas.add(ci)  # cached value is not a trusted fact
                    v = ""
                elif tag == "s":
                    index = int(v)
                    if not 0 <= index < len(shared):
                        raise ValueError("Повреждённая ссылка на строку XLSX")
                    v = shared[index]
                elif tag == "inlineStr":
                    v = "".join(el.text or "" for el in cell.iter("{" + NS + "}t"))
                cells[ci] = v
            if cells:
                rows.append((row_number, [cells.get(i, "") for i in range(max(cells) + 1)], formulas))
        return sheets, selected, rows

def _csv(data):
    for enc in ("utf-8-sig", "cp1251"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("Нужен CSV в UTF-8 или Windows-1251")
    if "\x00" in text:
        raise ValueError("Некорректный CSV")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows = []
    for no, row in enumerate(csv.reader(StringIO(text, newline=""), dialect), 1):
        if no > LIMIT_ROWS + 1:
            raise ValueError("Разделите таблицу: лимит 5000 записей")
        if len(row) > LIMIT_COLS:
            raise ValueError("Слишком много колонок")
        if any(c.strip() for c in row):
            rows.append((no, row, set()))
    return ["CSV"], "CSV", rows

def preview_import(file_bytes, file_name, *, sheet=None, mapping=None, existing=()):
    """Return local preview and explicit candidates; never touch DB or update events."""
    result = {"rows": [], "issues": [], "counts": {}, "headers": [], "mapping": {},
              "sheets": [], "sheet": None}
    if not file_bytes or len(file_bytes) > LIMIT_BYTES:
        result["issues"].append("Выберите непустой XLSX или CSV до 20 МиБ")
        return result
    if mapping is not None and not isinstance(mapping, dict):
        result["issues"].append("Сопоставление должно быть набором поле → заголовок или индекс")
        return result
    try:
        name = _string(file_name).casefold()
        if name.endswith(".xlsx"):
            sheets, picked, grid = _xlsx(file_bytes, sheet)
        elif name.endswith(".csv") or name.endswith(".tsv"):
            sheets, picked, grid = _csv(file_bytes)
        else:
            raise ValueError("Только XLSX, CSV или TSV. XLS и XLSM не открываются")
        result["sheets"], result["sheet"] = sheets, picked
        if not picked:
            result["issues"].append("Выберите видимый лист")
            return result
        if not grid:
            result["issues"].append("На выбранном листе нет записей")
            return result
        _, header, header_formulas = grid[0]
        result["headers"] = ["" if i in header_formulas else _string(h)[:160]
                             for i, h in enumerate(header)]
        h = result["headers"]
        cols = {}
        for canonical, aliases in ALIASES.items():
            raw = (mapping or {}).get(canonical)
            if raw is not None:
                if isinstance(raw, int) and not isinstance(raw, bool):
                    matches = [raw] if 0 <= raw < len(h) else []
                elif isinstance(raw, str) and raw.strip():
                    matches = [i for i, n in enumerate(h) if _normal(n) == _normal(raw)]
                else:
                    matches = []
                if len(matches) != 1:
                    result["issues"].append("Проверьте явное сопоставление поля " + canonical)
            else:
                matches = [i for i, n in enumerate(h) if _normal(n) in aliases]
                if len(matches) > 1:
                    result["issues"].append("Назначьте один столбец для поля " + canonical)
            if len(matches) == 1:
                cols[canonical] = matches[0]
        result["mapping"] = cols
        if "name" not in cols:
            result["issues"].append("Сопоставьте обязательное поле «Компания»")
            return result
        byid, bykey = defaultdict(list), defaultdict(list)
        for record in existing or []:
            if record.get("id") is not None:
                byid[str(record["id"])].append(record)
            key = _normal(record.get("company_key"))
            if STABLE.fullmatch(key):
                bykey[key].append(record)
        counts, seen = Counter(), set()
        for row_no, values, forbidden in grid[1:]:
            lead, warnings = {}, []
            for key, i in cols.items():
                if i in forbidden:
                    warnings.append("Пропущена формула: " + key)
                    continue
                v = _string(values[i] if i < len(values) else "").strip()
                if FORMULA.match(v):
                    warnings.append("Пропущено значение, похожее на формулу: " + key)
                    continue
                if v:
                    lead[key] = v[:MAX.get(key, 500)]
            if not any(_string(c).strip() for c in values) and not forbidden:
                continue
            command = "create"
            matchid = None
            if "opt_out" in lead:
                flag = _normal(lead["opt_out"])
                if flag in STOP:
                    lead["opt_out"] = True
                else:
                    del lead["opt_out"]  # import cannot remove a prior restriction
                    if flag not in {"нет", "no", "0", "false"}:
                        warnings.append("Ограничение контактов требует проверки")
            knownid = lead.get("id")
            stablekey = _normal(lead.get("company_key"))
            if stablekey and not STABLE.fullmatch(stablekey):
                warnings.append("Ключ без устойчивого формата не используется для объединения")
                del lead["company_key"]
                stablekey = ""
            if not lead.get("name"):
                command = "skip"
                warnings.append("Не задана компания")
            else:
                a = byid.get(knownid, [])
                b = bykey.get(stablekey, [])
                if len(a) > 1 or len(b) > 1 or (a and b and a[0].get("id") != b[0].get("id")):
                    command = "ambiguous"
                    warnings.append("Устойчивые идентификаторы неоднозначны или противоречат друг другу")
                elif a or b:
                    record = (a or b)[0]
                    if ((knownid and not a and b) or
                        (a and stablekey and _normal(record.get("company_key")) not in {"", stablekey}) or
                        (a and _normal(record.get("name")) and _normal(record.get("name")) != _normal(lead.get("name")))):
                        command = "ambiguous"
                        warnings.append("Проверьте конфликт ID, устойчивого ключа или названия")
                    else:
                        command = "match"
                        matchid = record.get("id")
                elif knownid:
                    command = "ambiguous"
                    warnings.append("ID не найден в этой базе: проверьте происхождение ID")
                identity = ("id", knownid) if knownid else ("key", stablekey) if stablekey else None
                if identity is not None and identity in seen:
                    command, matchid = "ambiguous", None
                    warnings.append("Устойчивый идентификатор повторяется в импортируемом файле")
                if identity is not None:
                    seen.add(identity)
            lead.pop("id", None)  # server assigns IDs; matching is a separate review action
            lead.update({"_row": row_no, "_action": command, "_match_id": matchid, "_warnings": warnings})
            counts[command] += 1
            result["rows"].append(lead)
        result["counts"] = dict(counts)
    except (ValueError, KeyError, csv.Error, ET.ParseError, zipfile.BadZipFile, RuntimeError) as err:
        result["issues"].append(str(err) if isinstance(err, ValueError) else "Не удалось безопасно прочитать файл")
    return result

def _bool(value):
    return value is True or _normal(value) in {"true", "1", "да", "yes"}

def _xmltext(v):
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", _string(v))[:32767]
    return escape(s, quote=False)

def _col(i):
    s = ""
    while i:
        i, n = divmod(i - 1, 26)
        s = chr(65 + n) + s
    return s

def _sheet(rows):
    cols = max(map(len, rows), default=1)
    sizes = [min(58, max(13, *(3 + len(_string(row[c])) for row in rows[:250] if c < len(row))))
             for c in range(cols)]
    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', '<worksheet xmlns="' + NS + '">',
           '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>',
           '<cols>' + "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(sizes, 1)) + '</cols>',
           '<sheetData>']
    for rn, row in enumerate(rows, 1):
        out.append(f'<row r="{rn}"' + (' ht="28" customHeight="1"' if rn == 1 else '') + '>')
        for c, val in enumerate(row, 1):
            style = 1 if rn == 1 else 2 if rn % 2 == 0 else 0
            ref = _col(c) + str(rn)
            if isinstance(val, bool):
                out.append(f'<c r="{ref}" s="{style}" t="b"><v>{int(val)}</v></c>')
            elif isinstance(val, int):
                out.append(f'<c r="{ref}" s="{style}"><v>{val}</v></c>')
            else:
                # Inline strings cannot become formulas, even if they start with "=".
                out.append(f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{_xmltext(val)}</t></is></c>')
        out.append('</row>')
    out.append('</sheetData>')
    if rows:
        out.append(f'<autoFilter ref="A1:{_col(cols)}{len(rows)}"/>')
    out.append('</worksheet>')
    return "".join(out)

STYLES = ('<styleSheet xmlns="' + NS + '">'
          '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font></fonts>'
          '<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
          '<fill><patternFill patternType="solid"><fgColor rgb="FF123431"/><bgColor indexed="64"/></patternFill></fill>'
          '<fill><patternFill patternType="solid"><fgColor rgb="FFEAF4F0"/><bgColor indexed="64"/></patternFill></fill></fills>'
          '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
          '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
          '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
          '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
          '<xf numFmtId="0" fontId="0" fillId="3" borderId="0" xfId="0" applyFill="1"/></cellXfs>'
          '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')

def _workbook(tabs):
    output = BytesIO()
    relns = "http://schemas.openxmlformats.org/package/2006/relationships"
    typens = "http://schemas.openxmlformats.org/package/2006/content-types"
    types = ['<Types xmlns="' + typens + '"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>',
             '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
             '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>']
    relations = ['<Relationships xmlns="' + relns + '">', '<Relationship Id="sty" Type="' + REL + '/styles" Target="styles.xml"/>']
    structure = ['<workbook xmlns="' + NS + '" xmlns:r="' + REL + '"><sheets>']
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for i, (name, rows) in enumerate(tabs, 1):
            structure.append(f'<sheet name="{escape(name, quote=True)}" sheetId="{i}" r:id="rId{i}"/>')
            relations.append(f'<Relationship Id="rId{i}" Type="{REL}/worksheet" Target="worksheets/sheet{i}.xml"/>')
            types.append(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')
            z.writestr(f"xl/worksheets/sheet{i}.xml", _sheet(rows))
        z.writestr("[Content_Types].xml", "".join(types) + "</Types>")
        z.writestr("xl/_rels/workbook.xml.rels", "".join(relations) + "</Relationships>")
        z.writestr("xl/workbook.xml", "".join(structure) + "</sheets></workbook>")
        z.writestr("_rels/.rels", f'<Relationships xmlns="{relns}"><Relationship Id="rId1" Type="{REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/styles.xml", STYLES)
    return output.getvalue()

def event_row(e):
    return [e.get("event_id") or e.get("id", ""), e.get("lead_id", ""), e.get("type", ""),
            e.get("at", ""), e.get("detail", "")]

def _labels(leads, views):
    labels = {}
    for status, rows in (views or {}).items():
        if status in VIEW_NAMES:
            for row in rows:
                i = row.get("id") if isinstance(row, dict) else row
                labels[str(i)] = VIEW_NAMES[status]
    for lead in leads:
        labels.setdefault(str(lead.get("id")), VIEW_NAMES.get(lead.get("status"), "Кому написать"))
    return labels

def _confirmed(events):
    by_lead = defaultdict(lambda: {"first": "", "second": "", "reply": ""})
    first, seen = [], set()
    for e in events:
        event_id = e.get("event_id") or e.get("id")
        key = str(event_id)
        if event_id is None or key in seen:
            continue
        seen.add(key)
        kind, at = _string(e.get("type")), e.get("at", "")
        # Cabinet creates sent_confirmed exclusively from a trusted provider outcome.
        # Fact category is explicit; never infer from a draft, send intent or time.
        if kind == "sent_confirmed":
            detail = e.get("detail")
            category = e.get("kind") or (detail.get("kind") if isinstance(detail, dict) else detail)
            kind = {"first": "first_touch_sent", "followup": "second_touch_sent"}.get(_normal(category), kind)
        elif kind == "incoming":
            kind = "reply_received"
        row = by_lead[str(e.get("lead_id"))]
        if kind in {"first_touch", "first_touch_sent"}:
            first.append(e)
            if not row["first"] or _string(at) < _string(row["first"]):
                row["first"] = at
        elif kind in {"second_touch", "second_touch_sent"}:
            if not row["second"] or _string(at) < _string(row["second"]):
                row["second"] = at
        elif kind in {"reply", "reply_received"}:
            if _string(at) >= _string(row["reply"]):
                row["reply"] = at
    return by_lead, first

def sheet_tables(leads, events, views=None):
    """Fixed client schema and actual event log; no inference from email drafts."""
    leads, events = list(leads), list(events)
    labels = _labels(leads, views)
    facts, first = _confirmed(events)
    clients = []
    for p in leads:
        identity = str(p.get("id"))
        act = facts.get(identity, {})
        label = labels.get(identity, "Кому написать")
        clients.append([p.get("id", ""), p.get("name", ""), p.get("city", ""),
                        p.get("location", ""), p.get("inn", ""), p.get("segment", ""),
                        p.get("source_url", ""), p.get("source_date", ""), p.get("verified_fact", ""),
                        p.get("fit", p.get("detail", "")), p.get("channel", ""), _bool(p.get("opt_out")),
                        act.get("first", ""), act.get("second", ""), act.get("reply", ""),
                        label == "Требует внимания", p.get("next_action", ""), p.get("deal_stage", ""),
                        p.get("updated_at", ""), label])
    tables = {"Клиенты": [CLIENT_HEADERS, *clients],
              "Первые касания": [EVENT_HEADERS, *[event_row(e) for e in first]],
              "События": [EVENT_HEADERS, *[event_row(e) for e in events]]}
    for label in VIEW_NAMES.values():
        tables[label] = [CLIENT_HEADERS, *[r for r in clients if r[-1] == label]]
    metric = [["Показатель", "Количество"], ["Клиенты", len(clients)]]
    metric += [[label, len(tables[label]) - 1] for label in VIEW_NAMES.values()]
    metric += [["Клиенты с первым касанием", sum(bool(r[12]) for r in clients)],
               ["Клиенты с ответом", sum(bool(r[14]) for r in clients)],
               ["События", len(events)]]
    tables["Статистика"] = metric
    return tables

def export_xlsx(leads, events, views=None):
    """Immutable snapshot."""
    return _workbook(list(sheet_tables(leads, events, views).items()))

def _mdcell(v):
    # Prevent links, images, embeds and Obsidian/Markdown markup from imported text.
    s = escape(_string(v), quote=False).replace("\r", " ").replace("\n", " ")
    return re.sub(r"([\\\[\]\(\)|*_~\x60!#])", r"\\\1", s)

def export_obsidian(leads, events, views=None):
    """A Markdown snapshot. New UUID-keyed journal reconciliation is a separate step."""
    tables = sheet_tables(leads, events, views)
    out = ["# ZEUS · Клиенты и журнал касаний", "",
           "Снимок кабинета. Статус цепочки не меняет этап сделки.", ""]
    for name in ("Статистика", *VIEW_NAMES.values(), "Первые касания", "События"):
        h, *rs = tables[name]
        out += ["## " + name, ""]
        if not rs:
            out += ["Нет записей.", ""]
            continue
        if name in VIEW_NAMES.values():
            ix = [0, 1, 2, 5, 12, 13, 14, 16, 17]
            h = [h[i] for i in ix]
            rs = [[r[i] for i in ix] for r in rs]
        out += ["| " + " | ".join(h) + " |", "| " + " | ".join("---" for _ in h) + " |"]
        out += ["| " + " | ".join(map(_mdcell, row)) + " |" for row in rs]
        out += [""]
    return "\n".join(out).encode("utf-8")

