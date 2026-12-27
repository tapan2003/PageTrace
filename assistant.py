"""Answer each explicit question with a traceable passage or abstain."""
from dataclasses import dataclass
import re

from query import repair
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


def normalized(text):
    return " ".join(text.casefold().split())


def answer_one(index, question):
    original = question
    searches = [question]
    hits = index.search(question)
    best, score = hits[0]
    if score < MIN_SCORE:
        vocabulary = index.lexical.vocabulary_
        retry = repair(question, vocabulary)
        if retry != question:
            question = retry
        else:
            terms = re.findall(r"\b\w+\b", question.lower())
            retry = " ".join(word for word in terms if word in vocabulary)
        if retry and retry != original.lower().rstrip("?"):
            searches.append(retry)
            more = index.search(retry, "hybrid")
            candidates = list(dict.fromkeys([p for p, _ in hits[:4]] + [p for p, _ in more[:4]]))
            scores = index.models.rank(question, [p.text for p in candidates])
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


def ask(index, question):
    parts = re.split(r"(?<=\?)(?!\?)|\n+", question.strip())
    return [answer_one(index, q.strip()) for q in parts if q.strip().strip("?")]
