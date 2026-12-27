import streamlit as st

from assistant import ask
from demo import manuals
from models import Models
from retrieval import Index, page_preview

st.set_page_config(page_title="Advanced RAG", page_icon="📚", layout="wide")


@st.cache_resource(show_spinner="Loading local models…")
def load_models():
    return Models()


def build(files):
    try:
        with st.spinner("Indexing PDF pages…"):
            index = Index(files, load_models())
    except (ValueError, OSError) as error:
        st.error(str(error))
        return
    st.session_state.index = index
    st.session_state.files = files
    st.session_state.pop("answers", None)
    st.session_state.pop("question", None)


def show_answer(answer, position):
    with st.container(border=True):
        st.text(answer.question)
        st.text(answer.text)
        if answer.source:
            source = answer.source
            method = "Document evidence" if answer.calculated else "Generated answer" if answer.generated else "Direct excerpt"
            st.caption(f"{method} · {source.file} · Page {source.page}")
            with st.expander("Show supporting passage"):
                st.text(source.text)
                if st.checkbox("Preview PDF page", key=f"preview-{position}"):
                    st.image(page_preview(st.session_state.files[source.file], source.page))
                st.download_button("Download source PDF", st.session_state.files[source.file],
                                   file_name=source.file, mime="application/pdf", on_click="ignore")
        with st.expander("Search details"):
            st.text("\n".join(answer.searches))
            if answer.calculated:
                st.caption("Matched against document headings and labeled values.")
            else:
                st.caption(f"Reranker score {answer.score:.2f} · Search attempts {len(answer.searches)}")


with st.sidebar:
    st.header("Documents")
    uploads = st.file_uploader("Choose text-based PDFs", type="pdf", accept_multiple_files=True)
    if st.button("Index PDFs", type="primary", disabled=not uploads, use_container_width=True):
        files = {file.name: file.getvalue() for file in uploads}
        if len(files) != len(uploads):
            st.error("Give each PDF a unique filename.")
        else:
            build(files)
    if st.button("Load demo manuals", use_container_width=True):
        build(manuals())
    if "index" in st.session_state:
        st.divider()
        st.subheader("Active collection")
        for name in st.session_state.files:
            st.text(name)
        index = st.session_state.index
        st.caption(f"{len(index.passages)} passages · Local Qdrant")
        if index.skipped:
            st.warning("Pages without text were skipped. Use OCR for scans.")
            st.text("\n".join(index.skipped))
        if st.button("Clear collection"):
            for key in ("index", "files", "answers", "question"):
                st.session_state.pop(key, None)
            st.rerun()

st.title("Ask your documents")
st.caption("Search across PDFs and inspect the evidence behind each answer.")
if "index" not in st.session_state:
    st.info("Choose PDFs in the sidebar or load the three demo manuals to try a question.")
    st.stop()

if set(st.session_state.files) == {"Atlas.pdf", "Cedar.pdf", "Beacon.pdf"}:
    st.caption("Try asking about backups, API limits or job scheduling.")
with st.form("ask"):
    question = st.text_area("Question", placeholder="When does Atlas run its full backup?",
                            height=100, max_chars=600)
    submitted = st.form_submit_button("Find answer", type="primary")
if submitted:
    if not question.strip():
        st.warning("Enter a question first.")
    else:
        with st.spinner("Searching and checking evidence…"):
            st.session_state.answers = ask(st.session_state.index, question)

for position, answer in enumerate(st.session_state.get("answers", [])):
    show_answer(answer, position)
