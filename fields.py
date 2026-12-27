"""Look up short labeled facts on forms and reports with fragmented text."""
import re

from query import canonical
from retrieval import Passage


def labeled_values(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for pos, line in enumerate(lines):
        if pos + 1 < len(lines):
            following = lines[pos + 1]
            if re.search(r"\bresult\b", line, re.I):
                results = [value for value in lines[pos + 1:pos + 12] if value.upper() in {"PASS", "FAIL"}]
                if len(results) == 1:
                    yield "result", results[0]
            if re.fullmatch(r"roll\s+no\.?", line, re.I) and re.fullmatch(r"\w{5,20}", following):
                yield "roll number", following
        # Forms often place a short field name and its value on separate lines.
        match = re.fullmatch(r"([A-Za-z][A-Za-z ]{1,32})\s*[:=]\s*(.{1,100})", line)
        if match:
            yield match[1].strip(), match[2]
        if re.fullmatch(r"[A-Za-z][A-Za-z ]{1,28}", line) and pos + 1 < len(lines):
            value = lines[pos + 1]
            if re.fullmatch(r"[+-]?\d+(?:\.\d+)?%?", value):
                yield line, value
        match = re.fullmatch(r"([A-Za-z]{2,20})\s+(\d+(?:\.\d+)?(?:\s+[A-Z][A-Z ]{2,80})?)", line)
        if match:
            yield match[1], match[2]
        for rank in re.finditer(r"\b(?:first|second|third|\d+(?:st|nd|rd|th)?)\s+rank\s+out of\s+\d+(?:\s+students)?\b", line, re.I):
            yield "rank", rank.group().lower()


def field_answer(index, question):
    query = canonical(question)
    scope = re.findall(r"\b(?:class|semester|chapter|section|part|unit) \d+\b", query)
    words = set(re.findall(r"\w+", query))
    if words & {"why", "how", "average", "total", "difference", "sum", "percentage", "compare"}:
        return None
    matches = {}
    for (file, page), fields in index.fields.items():
        title = canonical(index.metadata[file, page][0])
        if scope and not all(re.search(rf"\b{s}\b", title) for s in scope):
            continue
        for label, value in fields:
            if any(canonical(label) == s.split()[0] for s in scope):
                continue
            if not re.search(rf"\b{re.escape(canonical(label))}\b", query):
                continue
            score = len(label.split()) + len(words.intersection(title.split()))
            matches[file, page, label, value] = score
    if not matches:
        return None
    highest = max(matches.values())
    best = [match for match, score in matches.items() if score == highest]
    if len(best) > 1:
        return "Which document or section do you mean? I found multiple values.", None
    file, page, label, value = best[0]
    return value, Passage(file, page, f"{label}\n{value}")
