"""Page-preserving PDF ingestion and two retrieval routes in Qdrant."""
from dataclasses import dataclass
from pathlib import Path
import re
from threading import Lock

import pypdfium2 as pdfium
from qdrant_client import QdrantClient, models as qm
from sklearn.feature_extraction.text import TfidfVectorizer

from query import ROMAN, canonical
from tables import extract_columns

COLLECTION = "passages"
PDF_LOCK = Lock()


@dataclass(frozen=True)
class Passage:
    file: str
    page: int
    text: str


def split_page(text, size=120, overlap=20):
    words = text.split()
    for start in range(0, len(words), size - overlap):
        yield " ".join(words[start:start + size])
        if start + size >= len(words):
            break


def page_titles(text, page_count):
    """Follow explicit document-to-page mappings in a front-page index."""
    if not re.search(r"\b(?:index|contents)\b", text, re.I):
        return {}
    titles = {}
    for line in text.splitlines():
        match = re.fullmatch(r"\s*\d+\.?\s+(.+?)\s+(\d+)(?:\s*[-–]\s*(\d+))?\s*", line)
        if match:
            title, first, last = match.groups()
            start, end = int(first), int(last or first)
            if 1 < start <= end <= page_count:
                span = re.search(r"\b(semester|chapter|section|part|unit)\b.*?\(([IVX]+) to ([IVX]+)\)", title, re.I)
                for page in range(start, end + 1):
                    titles[page] = title
                    if span and span[2].lower() in ROMAN and span[3].lower() in ROMAN:
                        first_number = ROMAN.index(span[2].lower()) + 1
                        if ROMAN.index(span[3].lower()) + 1 - first_number == end - start:
                            titles[page] += f" {span[1]} {first_number + page - start}"
    return titles


def read_files(files, metadata=None, fields=None):
    passages = []
    skipped = []
    for name, data in files.items():
        try:
            # PDFium is not thread-safe across simultaneous Streamlit sessions.
            with PDF_LOCK, pdfium.PdfDocument(data) as pdf:
                for number, page in enumerate(pdf, 1):
                    text_page = page.get_textpage()
                    text = text_page.get_text_range()
                    if metadata is not None:
                        if number == 1:
                            titles = page_titles(text, len(pdf))
                        title = titles.get(number, Path(name).stem.replace("_", " "))
                        metadata[name, number] = (title, extract_columns(text_page, text))
                    if fields is not None:
                        from fields import labeled_values
                        fields[name, number] = list(labeled_values(text))
                    if not text.strip():
                        skipped.append(f"{name} · page {number}")
                    for chunk in split_page(text):
                        passages.append(Passage(name, number, chunk))
        except Exception as error:
            raise ValueError(f"Cannot read {name}. Use an unlocked, valid PDF.") from error
    if not passages:
        raise ValueError("No readable text found. Scanned pages need OCR first.")
    return passages, skipped


def page_preview(data, number):
    with PDF_LOCK, pdfium.PdfDocument(data) as pdf:
        return pdf[number - 1].render(scale=1.25).to_pil().copy()


def sparse(row):
    return qm.SparseVector(indices=row.indices.tolist(), values=row.data.tolist())


class Index:
    def __init__(self, files, models):
        self.models = models
        self.metadata = {}
        self.fields = {}
        self.passages, self.skipped = read_files(files, self.metadata, self.fields)
        texts = [f"{self.metadata[p.file, p.page][0]} {p.text}" for p in self.passages]
        self.search_text = dict(zip(self.passages, texts))
        self.lexical = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b", sublinear_tf=True)
        terms = self.lexical.fit_transform([canonical(text) for text in texts])
        vectors = models.embed(texts)
        self.db = QdrantClient(":memory:")
        self.db.create_collection(
            COLLECTION,
            vectors_config={"dense": qm.VectorParams(size=vectors.shape[1], distance=qm.Distance.COSINE)},
            sparse_vectors_config={"keyword": qm.SparseVectorParams()},
        )
        points = [
            qm.PointStruct(id=i, vector={"dense": vector.tolist(), "keyword": sparse(terms[i])},
                           payload=vars(self.passages[i]))
            for i, vector in enumerate(vectors)
        ]
        self.db.upsert(COLLECTION, points)

    def search(self, question, mode="rerank", limit=8):
        terms = self.lexical.transform([canonical(question)])
        keyword = self.lookup(sparse(terms), "keyword", limit) if terms.nnz else []
        if mode == "keyword":
            return keyword
        dense = self.lookup(self.models.embed([question])[0].tolist(), "dense", limit)
        if mode == "dense":
            return dense
        # Reciprocal rank fusion uses positions instead of comparing unrelated scores.
        fused = {}
        for hits in (keyword, dense):
            for position, (passage, _) in enumerate(hits, 1):
                fused[passage] = fused.get(passage, 0) + 1 / (60 + position)
        candidates = sorted(fused, key=fused.get, reverse=True)[:limit]
        if mode == "hybrid":
            return [(p, fused[p]) for p in candidates]
        scores = self.models.rank(question, [self.search_text[p] for p in candidates])
        return sorted(zip(candidates, scores.tolist()), key=lambda hit: hit[1], reverse=True)

    def lookup(self, vector, name, limit):
        hits = self.db.query_points(COLLECTION, query=vector, using=name, limit=limit,
                                    with_payload=True).points
        return [(Passage(**hit.payload), hit.score) for hit in hits]
