"""Run the same questions through each retrieval stage and save per-question results."""
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from assistant import ask
from demo import QUESTIONS, manuals
from models import Models
from retrieval import Index


def evaluate(index, questions, with_answers=True):
    rows = []
    for question, expected in questions:
        row = {"question": question, "expected": expected, "retrieval": []}
        for part in question.split("? "):
            query = part.rstrip("?") + "?"
            results = {}
            for mode in ("keyword", "dense", "hybrid", "rerank"):
                start = perf_counter()
                hits = index.search(query, mode)
                pages = list(dict.fromkeys((p.file, p.page) for p, _ in hits))
                results[mode] = {"pages": [list(page) for page in pages[:3]],
                                 "ms": round((perf_counter() - start) * 1000, 2)}
                if mode == "rerank":
                    results[mode]["score"] = round(hits[0][1], 2)
            row["retrieval"].append(results)
        if not with_answers:
            rows.append(row)
            continue
        start = perf_counter()
        answers = ask(index, question)
        row["answer_ms"] = round((perf_counter() - start) * 1000, 2)
        row["answers"] = [
            {"text": a.text, "page": [a.source.file, a.source.page] if a.source else None,
             "generated": a.generated, "searches": a.searches}
            for a in answers
        ]
        rows.append(row)
    return rows


def summarize(rows):
    queries = [(hits, list(target)) for row in rows
               for hits, target in zip(row["retrieval"], row["expected"])]
    for mode in ("keyword", "dense", "hybrid", "rerank"):
        top = sum(target[:2] in hits[mode]["pages"][:1] for hits, target in queries)
        recall = sum(target[:2] in hits[mode]["pages"] for hits, target in queries)
        timings = [hits[mode]["ms"] for hits, _ in queries]
        print(f"{mode:10} top-1 {top}/{len(queries)}  top-3 {recall}/{len(queries)}  "
              f"median {median(timings):.1f} ms")
    if "answers" not in rows[0]:
        return
    correct, cited, declined = 0, 0, 0
    for row in rows:
        if not row["expected"]:
            declined += int(not row["answers"][0]["page"])
            if row["answers"][0]["page"]:
                print("Unsupported:", row["question"], row["answers"][0]["text"])
        for answer, target in zip(row["answers"], row["expected"]):
            cited += int(answer["page"] == list(target[:2]))
            if target[2].lower() in answer["text"].lower():
                correct += 1
            else:
                print("Miss:", target[2], answer["text"])
    print(f"Answer value present: {correct}/{len(queries)} | Correct page: {cited}/{len(queries)}")
    missing = sum(not row["expected"] for row in rows)
    print(f"Abstentions: {declined}/{missing} | Median end-to-end: {median(r['answer_ms'] for r in rows):.0f} ms")


if __name__ == "__main__":
    import sys

    models = Models()
    if "--python-docs" in sys.argv:
        from python_docs import documents, QUESTIONS as tests

        index = Index(documents(), models)
        questions = [(q, [(name + ".pdf", page, "")]) for q, name, page in tests]
        rows = evaluate(index, questions, with_answers=False)
        output = "python_results.json"
    else:
        index = Index(manuals(), models)
        rows = evaluate(index, QUESTIONS)
        output = "results.json"
    print(f"{len(index.passages)} indexed passages")
    Path(output).write_text(json.dumps(rows, indent=2), encoding="utf-8")
    summarize(rows)
