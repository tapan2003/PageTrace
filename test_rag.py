import pytest

from assistant import ask
from demo import manuals
from models import Models
from query import repair
from retrieval import Index, page_preview, read_files, split_page


@pytest.fixture(scope="module")
def index():
    return Index(manuals(), Models())


def test_chunk_overlap():
    words = [str(i) for i in range(220)]
    chunks = list(split_page(" ".join(words)))
    assert len(chunks) == 2
    assert chunks[0].split()[-20:] == chunks[1].split()[:20]


def test_pdf_validation():
    with pytest.raises(ValueError, match="bad.pdf"):
        read_files({"bad.pdf": b"invalid"})
    with pytest.raises(ValueError, match="No readable text"):
        read_files({})


def test_page_preview():
    image = page_preview(manuals()["Atlas.pdf"], 1)
    assert image.width > 0 and image.height > 0


def test_index_isolation(index):
    files = manuals()
    isolated = Index({"Cedar.pdf": files["Cedar.pdf"]}, index.models)
    assert all(p.file == "Cedar.pdf" for p, _ in isolated.search("Atlas backup"))
    assert len(index.passages) == 30


def test_keyword_and_vector_search(index):
    for mode in ("keyword", "dense", "hybrid", "rerank"):
        passage, _ = index.search("What is the maximum storage per Atlas workspace?", mode)[0]
        assert (passage.file, passage.page) == ("Atlas.pdf", 6)


def test_multiple_questions(index):
    answers = ask(index, "When does Atlas run its full backup? How long does Beacon retain request logs?")
    assert [a.source.page for a in answers] == [1, 8]
    assert [a.source.file for a in answers] == ["Atlas.pdf", "Beacon.pdf"]
    for answer in answers:
        assert answer.text.lower() in answer.source.text.lower()


@pytest.mark.parametrize("question", [
    "When does Atlas run fullbackup",
    "When does Atlas run full backup",
    "When does Atals run full bakcup",
    "whendoesatlasrunfullbackup",
    "When does Atlas run fullbackupp",
])
def test_imperfect_questions(index, question):
    answer, = ask(index, question)
    assert answer.question == question
    assert (answer.source.file, answer.source.page) == ("Atlas.pdf", 1)
    assert "02:00 UTC" in answer.text


def test_question_boundaries(index):
    answers = ask(index, "When does Atlas run fullbackup?How long does Beacon retain request logs")
    assert [a.source.file for a in answers] == ["Atlas.pdf", "Beacon.pdf"]
    assert "30 days" in answers[1].text


def test_short_query(index):
    answer, = ask(index, "Atlas fullbackup")
    assert "02:00 UTC" in answer.text
    assert answer.source.file == "Atlas.pdf"


def test_repair_preserves_identifiers_and_ambiguous_words():
    vocabulary = {"full", "backup", "fullbackup", "run", "runs", "rune", "atlas"}
    query = "fullbackup RAM v2.1 runa"
    assert repair(query, vocabulary) == query


def test_missing_evidence(index):
    answer, = ask(index, "How much RAM does Cedar require?")
    assert answer.source is None
    assert len(answer.searches) == 2


def test_related_topic_without_answer(index):
    answer, = ask(index, "Does Atlas support fingerprint authentication?")
    assert answer.source is None


def test_repeated_query_term(index, monkeypatch):
    monkeypatch.setattr(index.models, "generate", lambda *_: "health")
    answer, = ask(index, "Which path checks the health of Beacon?")
    assert not answer.generated and "/healthz" in answer.text


def test_unsupported_generation(index, monkeypatch):
    monkeypatch.setattr(index.models, "generate", lambda *_: "300 days")
    answer, = ask(index, "How long does Atlas keep daily snapshots?")
    assert not answer.generated
    assert "14 days" in answer.text
