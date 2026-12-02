from pathlib import Path
from typing import List

from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever

from app.config import DOCS_DIR, OPENAI_API_KEY

_vectorstore = None
_ensemble = None


def _init_docs() -> None:
    global _vectorstore, _ensemble

    docs_dir = Path(DOCS_DIR)
    docs_dir.mkdir(parents=True, exist_ok=True)

    loader = DirectoryLoader(str(docs_dir), glob="**/*.md", loader_cls=TextLoader)
    documents = loader.load()

    if not documents:
        print("Warning: No documents found in data/docs/")
        return

    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    splits = splitter.split_documents(documents)

    bm25 = BM25Retriever.from_documents(splits)
    bm25.k = 4

    # BM25-only fallback keeps document retrieval working without embeddings.
    _ensemble = bm25

    if not OPENAI_API_KEY:
        print("Warning: OPENAI_API_KEY not set; using BM25-only document retrieval.")
        return

    try:
        embeddings = OpenAIEmbeddings(api_key=OPENAI_API_KEY)
        _vectorstore = Chroma.from_documents(splits, embeddings)
        vector_retriever = _vectorstore.as_retriever(search_kwargs={"k": 4})

        _ensemble = EnsembleRetriever(
            retrievers=[bm25, vector_retriever],
            weights=[0.4, 0.6]
        )
    except Exception as e:
        print(
            "Warning: Vector embeddings unavailable; "
            f"using BM25-only document retrieval ({type(e).__name__})."
        )
        _ensemble = bm25


def init_docs() -> None:
    """Initialize document retrieval without preventing SQL-only answering."""
    global _ensemble

    if _ensemble is not None:
        return

    try:
        _init_docs()
    except Exception as e:
        print(f"Warning: Could not initialize document retrieval: {type(e).__name__}")


def search_docs(query: str, k: int = 4) -> List[str]:
    init_docs()
    if _ensemble is None:
        return ["No documents available."]

    try:
        docs = _ensemble.invoke(query)
    except Exception:
        return ["Document retrieval failed."]

    results = []
    for d in docs[:k]:
        source = d.metadata.get("source", "unknown")
        results.append(f"[Source: {Path(source).name}]\n{d.page_content}")

    return results
