"""Answer questions about a labeled column with auditable arithmetic."""
from dataclasses import replace
from decimal import Decimal
import re

from query import canonical
from retrieval import Passage


def display(value):
    return format(value.normalize(), "f")


def operation(question):
    for name, words in (
        ("percentage", r"percentage|percent|pct"),
        ("average", r"average|mean|avg"),
        ("highest", r"highest|maximum|max|largest|most|top"),
        ("lowest", r"lowest|minimum|min|smallest|least"),
        ("difference", r"difference|gap|how much (?:more|less)"),
        ("sum", r"sum|total|combined|altogether|add up|in all|overall|how many (?:hours|minutes|days|units)"),
        ("count", r"how many|number of|count"),
    ):
        if re.search(rf"\b(?:{words})\b", question):
            return name
    return "lookup"


def calculate(column, question, selected):
    values = [value for _, value in selected]
    total = sum(values)
    unit = column.unit if not column.unit.startswith(" ") else ""
    suffix = column.unit if column.unit.startswith(" ") else ""
    expression = " + ".join(display(v) for v in values)
    method = operation(question)
    if method == "lookup":
        return "\n".join(f"{label} — {unit}{display(value)}{suffix}" for label, value in selected)
    if method == "count":
        return f"{len(selected)} entries"
    if method in ("highest", "lowest"):
        extreme = max(values) if method == "highest" else min(values)
        labels = ", ".join(label for label, v in selected if v == extreme)
        return f"{labels} — {unit}{display(extreme)}{suffix}"
    if method == "difference":
        if len(values) != 2:
            return "Which two entries should I compare?"
        return f"{unit}{display(abs(values[0] - values[1]))}{suffix} ({display(max(values))} - {display(min(values))})"
    if method == "percentage":
        maximum = column.maximum
        if maximum is None:
            return "What is the maximum possible value per entry? I need it to calculate the percentage."
        if maximum <= 0 or any(v < 0 or v > maximum for v in values):
            return "The values are inconsistent with the stated maximum."
        denominator = maximum * len(values)
        pct = total * 100 / denominator
        return (f"{display(round(pct, 2))}% ({display(total)} / {display(denominator)})\n"
                f"({expression}) ÷ ({len(values)} × {display(maximum)}) × 100")
    if method == "average":
        return f"{unit}{display(round(total / len(values), 2))}{suffix} ({expression}) ÷ {len(values)}"
    return f"{unit}{display(total)}{suffix} ({expression})"


def table_answer(index, question):
    """Use section names and column/row labels to scope a calculation."""
    query = canonical(question)
    words = set(re.findall(r"\w+", query))
    sections = set(re.findall(r"\b(?:class|semester|chapter|section|unit|part) \d+\b", query))
    candidates = []
    for (file, page), (title, columns) in index.metadata.items():
        heading = canonical(title)
        if sections and not all(re.search(rf"\b{part}\b", heading) for part in sections):
            continue
        for column in columns:
            metric = canonical(column.label)
            selected = [(label, value) for label, value in column.rows
                        if re.search(rf"\b{re.escape(canonical(label))}\b", query)]
            if not selected:
                selected = [(label, value) for label, value in column.rows
                            if words.intersection(canonical(label).split()) - {"the", "of", "and", "in", "for"}]
            named = metric in words
            score_question = metric == "marks" and bool(words & {"percentage", "subjects", "subject", "scored"})
            if not (named or selected or score_question):
                continue
            # State the scale explicitly when it is inferred from the exam format.
            assumed = (metric == "marks" and "percentage" in words and "marksheet" in heading
                       and "cbse" in heading and column.maximum is None
                       and all(0 <= v <= 100 for _, v in column.rows))
            if assumed:
                column = replace(column, maximum=Decimal(100))
            score = 3 * int(named) + 2 * bool(selected) + len(words.intersection(heading.split()))
            candidates.append((score, file, page, column, selected or column.rows, assumed))
    if not candidates:
        return None
    best = max(c[0] for c in candidates)
    matches = [item for item in candidates if item[0] == best]
    if len(matches) != 1:
        return "Which document or column do you mean? I found several matches.", None
    _, file, page, column, selected, assumed = matches[0]
    result = calculate(column, query, selected)
    if assumed:
        result += "\nAssuming each subject is out of 100."
    evidence = "\n".join(f"{name} — {display(value)}" for name, value in selected)
    return result, Passage(file, page, f"{column.label.title()}\n{evidence}")
