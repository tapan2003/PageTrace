"""Answer each explicit question with a traceable passage or abstain."""
from dataclasses import dataclass
import re

from calculations import table_answer
from fields import field_answer
from query import alternate_query, canonical, repair
from retrieval import Passage

MIN_SCORE = 2.0
MIN_SENTENCE_SCORE = 1.0
MISSING = "I couldn’t find enough evidence in these documents."


@dataclass
class Answer:
    question: str
    text: str
    source: Passage | None
    searches: list[str]
    score: float
    generated: bool = False
    calculated: bool = False


def normalized(text):
    return " ".join(text.casefold().split())


def answer_one(index, question):
    original = question
    searches = [question]
    result = field_answer(index, question) or table_answer(index, question)
    if result:
        text, source = result
        return Answer(original, text, source, searches, 0, calculated=True)
    hits = index.search(question)
    best, score = hits[0]
    if score < MIN_SCORE:
        vocabulary = index.lexical.vocabulary_
        retry = repair(alternate_query(question), vocabulary)
        if retry != question:
            question = retry
            result = field_answer(index, question) or table_answer(index, question)
            if result:
                text, source = result
                return Answer(original, text, source, searches + [retry], 0, calculated=True)
        else:
            terms = re.findall(r"\b\w+\b", canonical(question))
            retry = " ".join(word for word in terms if word in vocabulary)
        if retry and retry != original.lower().rstrip("?"):
            searches.append(retry)
            more = index.search(retry, "hybrid")
            candidates = list(dict.fromkeys([p for p, _ in hits[:4]] + [p for p, _ in more[:4]]))
            scores = index.models.rank(question, [index.search_text[p] for p in candidates])
            position = scores.argmax()
            best, score = candidates[position], float(scores[position])
    # A relevant sentence can be buried in an otherwise weak passage.
    if score < 0:
        return Answer(original, MISSING, None, searches, score)

    sentences = re.split(r"(?<=[.!?])\s+", best.text)
    # A section title can match the topic without supplying an answer.
    sentences = [s for s in sentences if len(s.split()) >= 4] or [best.text]
    scores = index.models.rank(question, sentences)
    evidence = sentences[scores.argmax()]
    if scores.max() < MIN_SENTENCE_SCORE:
        return Answer(original, MISSING, None, searches, score)
    # Short search phrases often lack enough context for a standalone answer.
    if len(question.split()) <= 3:
        return Answer(original, evidence, best, searches, score)
    text = index.models.generate(question, evidence)
    # Only accept a span from the strongest sentence, never a nearby distractor.
    span = re.escape(normalized(text))
    # A model can repeat a query term instead of answering it.
    repeated = normalized(text) in normalized(question)
    if text and not repeated and re.search(r"(?<!\w)" + span + r"(?!\w)", normalized(evidence)):
        return Answer(original, text, best, searches, score, True)
    return Answer(original, evidence, best, searches, score)


def related_questions(index, question):
    """Expand a shared question about two sections or named documents."""
    query = canonical(question)
    parts = re.findall(r"\b(?:class|semester|section|chapter|unit|part) \d+\b", query)
    if len(parts) == 2 and parts[0] != parts[1]:
        return [" ".join(query.replace(other, "").replace(" and ", " ").split()) for other in reversed(parts)]
    names = [name.rsplit(".", 1)[0] for name in {p.file for p in index.passages}]
    mentioned = [name for name in names if re.search(rf"\b{re.escape(name)}\b", question, re.I)]
    if len(mentioned) == 2 and re.search(r"\b(?:and|vs|versus|compare|both)\b", question, re.I):
        ordered = sorted(mentioned, key=lambda name: question.lower().index(name.lower()))
        shared = re.sub(r"\b(?:compare|both|versus|vs|and)\b", "", question, flags=re.I)
        return [" ".join(re.sub(rf"\b{re.escape(other)}\b", "", shared, flags=re.I).split())
                for other in reversed(ordered)]
    return [question]


def ask(index, question):
    parts = re.split(r"(?<=\?)(?!\?)|\n+|\s+(?:and|also)\s+(?=(?:what|when|where|why|how|who|which|can|does|is|are)\b)",
                     question.strip(), flags=re.I)
    return [answer_one(index, q) for part in parts if part.strip().strip("?")
            for q in related_questions(index, part.strip())]
