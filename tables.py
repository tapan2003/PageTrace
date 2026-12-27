"""Recover numeric columns from PDF coordinates, including column-ordered OCR text."""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
import re

NUMBER = re.compile(r"(?<![\w./])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\w/])")
HEADER = re.compile(r"\b(?:total|tootal|amount|cost|price|revenue|sales|profit|score|marks?|"
                    r"quantity|units?|count|duration|time|weight|distance|hours?|days?|"
                    r"minutes?|points?|value|rate|percent(?:age)?|balance|budget|expenses?|"
                    r"spend|income|visits?|requests?|population|temperature|salary|fee|"
                    r"maximum|minimum|max|capacity|limit|actual|target|earned|possible)\b", re.I)


@dataclass(frozen=True)
class Column:
    label: str
    rows: tuple[tuple[str, Decimal], ...]
    unit: str = ""
    maximum: Decimal | None = None


def cells(text_page, text):
    """Use the position of each number, rather than the order of the PDF text layer."""
    numbers, labels, headers = [], [], []
    for line in re.finditer(r"[^\r\n]+", text):
        raw = line.group()
        for number in NUMBER.finditer(raw):
            # PDFium can concatenate adjacent single-digit cells into "1073".
            start = number.start()
            left, bottom, _, top = text_page.get_charbox(line.start() + start)
            center = (bottom + top) / 2
            for pos in range(start + 1, number.end()):
                x, y, _, h = text_page.get_charbox(line.start() + pos)
                if abs((y + h) / 2 - center) > 6:
                    numbers.append((left, center, Decimal(raw[start:pos].replace(",", ""))))
                    start, left, center = pos, x, (y + h) / 2
            numbers.append((left, center, Decimal(raw[start:number.end()].replace(",", ""))))
        if not re.search(r"[A-Za-z]", raw):
            continue
        left, bottom, _, top = text_page.get_charbox(line.start())
        label = raw[:NUMBER.search(raw).start()].strip() if NUMBER.search(raw) else raw.strip()
        if label:
            labels.append((left, (bottom + top) / 2, label))
        for match in HEADER.finditer(raw):
            start = line.start() + match.start()
            end = line.start() + match.end() - 1
            x, y, _, h = text_page.get_charbox(start)
            right = text_page.get_charbox(end)[2]
            heading = re.split(r"\s{2,}|\t", raw[match.start():], maxsplit=1)[0]
            headers.append(((x + right) / 2, (y + h) / 2, match.group().lower(), heading))
    return numbers, labels, headers


def extract_columns(text_page, text):
    if not HEADER.search(text) or len(NUMBER.findall(text)) < 2:
        return []
    numbers, labels, headers = cells(text_page, text)
    groups = defaultdict(list)
    for x, y, value in sorted(numbers):
        # A few points of horizontal drift are common in OCR layers.
        key = next((k for k in groups if abs(k - x) < 5), x)
        groups[key].append((y, value))

    columns = []
    for x, entries in groups.items():
        if len(entries) < 2:
            continue
        entries.sort(reverse=True)
        above = [h for h in headers if abs(h[0] - x) < 35 and
                 any(0 < h[1] - y < 65 for y, _ in entries)]
        if not above:
            continue
        _, top, name, heading = min(above, key=lambda h: abs(h[0] - x))
        name = "total" if name == "tootal" else name
        rows = []
        previous = top
        for y, value in entries:
            if y >= top:
                continue
            if previous - y > 65:
                break
            nearby = [(lx, ly, label) for lx, ly, label in labels if lx < x - 5 and abs(ly - y) <= 6]
            if not nearby:
                continue
            label = min(nearby, key=lambda item: (abs(item[1] - y), item[0]))[2]
            if re.match(r"^(?:grand\s+)?(?:total|subtotal|average|mean)\b", label, re.I):
                break
            rows.append((label, value))
            previous = y
        if len(rows) < 2:
            continue
        unit = next((u for u in ("$", "£", "€", "₹", "%") if u in heading[:len(name) + 5]), "")
        if name in ("hours", "minutes", "days", "units"):
            unit = " " + name
        maximum = re.search(r"(?:out of|/|max(?:imum)?\s*[:=]?)\s*(\d+)", heading, re.I)
        columns.append(Column(name, tuple(rows), unit, Decimal(maximum.group(1)) if maximum else None))
    return columns
