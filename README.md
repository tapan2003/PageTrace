# PageTrace — Retrieval-Augmented Generation for PDFs

A local question-answering app for technical PDFs. Upload multiple documents, ask a question and inspect the cited passage and original PDF page in Streamlit.

The app uses Qdrant for keyword and semantic search, a MiniLM cross-encoder for reranking and FLAN-T5 for short answers. It runs on a CPU without an API key.

![Example answer with a cited PDF passage](ui.png)

## Quick start

Install Python 3.11 and Git. In PowerShell, run:

```powershell
git clone https://github.com/tapan2003/PageTrace.git
cd PageTrace
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python download_models.py
.\.venv\Scripts\python -m streamlit run app.py --server.address 127.0.0.1
```

The first run downloads about 145 MB of model files. Open [localhost:8501](http://127.0.0.1:8501) once Streamlit starts.

## Try the app

1. Select **Load demo manuals**, or upload text-based PDFs and select **Index PDFs**.
2. For the demo, ask *When does Atlas run its full backup?* and select **Find answer**.
3. Expand **Show supporting passage** and select **Preview PDF page** to verify the answer on page 1 of `Atlas.pdf`.

Try *How much RAM does Cedar require?* to see how the app handles a missing answer. **Search details** shows the queries and the top relevance score.

Each session has its own in-memory collection. Indexing a new set of PDFs replaces the current collection. Select **Clear collection** to remove it.

## Questions across pages

The app uses a PDF's contents page when it maps section names to page numbers. It can match numbered headings such as Section II and Section 2, and read short labeled values from forms. Ask two questions joined by “and” to get separate answers with their own sources.

For supported numeric tables, try *Which team spent the most?*, *What was the average cost?* or *How many hours in total?* The app shows the source rows and calculation. It asks for the missing scale when it cannot determine a percentage. For CBSE marksheets with subject scores out of 100, it labels that assumption explicitly.

## Evaluation

The [demo benchmark](results.json) uses 50 prompts across three fictional manuals. The 40 answerable prompts cover 50 facts. The app returned the expected value and page for all 50 facts and declined the 10 unsupported questions.

The [Python benchmark](python_results.json) tests retrieval on 15 questions across 794 passages from four [Python 3.12.11 documentation PDFs](https://docs.python.org/3.12/download.html).

| Retrieval method | Demo top-1 | Demo top-3 | Python top-1 | Python top-3 | Python median search |
| --- | ---: | ---: | ---: | ---: | ---: |
| TF-IDF | 47/50 | 48/50 | 5/15 | 7/15 | 6.1 ms |
| MiniLM | 50/50 | 50/50 | 9/15 | 12/15 | 12.7 ms |
| Hybrid | 49/50 | 50/50 | 9/15 | 9/15 | 12.8 ms |
| Hybrid + reranking | 50/50 | 50/50 | 10/15 | 12/15 | 266.3 ms |

Top-1 and top-3 count how often the labeled page appears first or among the first three distinct pages. Search time excludes indexing and answer generation. Both sets were used during development. The Python benchmark measures retrieval only.

### Reproduce the results

```powershell
.\.venv\Scripts\python -m pip install pytest
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python evaluate.py
.\.venv\Scripts\python evaluate.py --python-docs
```

The Python benchmark downloads the documentation archive on first use. Check the release version before comparing page numbers.

## Limitations

- Scanned PDFs require OCR before indexing.
- Table extraction relies on aligned text and recognizable column headers. Check the cited page for merged cells, multi-page tables and irregular layouts.
- The app works best for short factual questions. A question mark is optional. Separate multiple questions with a question mark or a new line.
- A weak search can trigger a retry for joined words and likely typos. Check **Search details** to see what the app searched for.
- Answers that require combining details from several pages may be incomplete.

## Models

[MiniLM embeddings](https://huggingface.co/Xenova/all-MiniLM-L6-v2) · [MS MARCO reranker](https://huggingface.co/Xenova/ms-marco-MiniLM-L-6-v2) · [FLAN-T5 small](https://huggingface.co/Xenova/flan-t5-small)
