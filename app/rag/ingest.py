"""Build the knowledge-base index (Part A12, ingestion steps 1-6).

    python -m app.rag.ingest --rebuild [--exclude-samples] [--doc-type experience]

Pipeline: load Markdown + front-matter -> normalise company -> chunk
(one chunk per interview round for experiences) -> auto-tag missing topics ->
embed -> upsert into Chroma, and write every chunk to `data/chunks.jsonl` for BM25.
"""

import argparse
import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import frontmatter
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import PROJECT_ROOT, get_settings
from app.core.logging import get_logger, setup_logging
from app.rag.chunk_store import CHUNKS_PATH, Chunk, write_chunks
from app.rag.tagging import auto_tag_chunks

log = get_logger(__name__)

RAW_DIR = PROJECT_ROOT / "data" / "raw"
ALIASES_PATH = PROJECT_ROOT / "data" / "company_aliases.json"
DOC_TYPES = ("experience", "jd", "cs_notes", "dsa", "hr")
COLLECTION = "placementpilot"

# ~500 tokens at roughly 4 characters per token; char-based so no tokenizer download is needed.
CHUNK_CHARS = 2000
CHUNK_OVERLAP = 240

TOPIC_MARKER = re.compile(r"\(topic: ([^)\n]{0,200})\)")  # bounded: no rescans to the end of text


@dataclass
class SourceDoc:
    """One Markdown file: its front-matter and body."""

    path: Path
    meta: dict
    body: str
    synthetic: bool = field(default=False)

    @property
    def rel_path(self) -> str:
        return self.path.relative_to(PROJECT_ROOT).as_posix()


# ---------- 1. load + normalise ----------

def load_aliases() -> dict[str, str]:
    """Alias (lower-case) -> canonical company name."""
    if not ALIASES_PATH.exists():
        return {}
    return {k.lower(): v for k, v in json.loads(ALIASES_PATH.read_text(encoding="utf-8")).items()}


def normalize_company(name: str | None, aliases: dict[str, str]) -> str:
    """Map a company name or alias to its canonical form ("tcs" -> "TCS")."""
    if not name:
        return ""
    return aliases.get(str(name).strip().lower(), str(name).strip())


def load_documents(raw_dir: Path = RAW_DIR, exclude_samples: bool = False,
                   doc_types: tuple[str, ...] = DOC_TYPES) -> list[SourceDoc]:
    """Read every `*.md` under raw_dir (skipping templates) whose doc_type is wanted."""
    aliases = load_aliases()
    docs: list[SourceDoc] = []
    for path in sorted(raw_dir.rglob("*.md")):
        parts = path.relative_to(raw_dir).parts
        if parts[0] == "_templates" or (exclude_samples and parts[0] == "_samples"):
            continue
        post = frontmatter.load(path)
        meta = dict(post.metadata)
        if meta.get("doc_type") not in doc_types:
            continue
        meta["company"] = normalize_company(meta.get("company"), aliases)
        docs.append(SourceDoc(path=path, meta=meta, body=post.content, synthetic=parts[0] == "_samples"))
    return docs


# ---------- 2. chunk ----------

def make_chunk_id(rel_path: str, index: int) -> str:
    """Deterministic id, so re-ingesting upserts instead of duplicating."""
    return hashlib.sha1(f"{rel_path}#{index}".encode()).hexdigest()[:16]


def _as_list(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [v.strip() for v in value.split(",") if v.strip()]
    return [str(v).strip() for v in value if str(v).strip()]  # type: ignore[union-attr]


def _base_metadata(doc: SourceDoc) -> dict:
    """Metadata shared by every chunk of a document (Chroma needs str/int/float/bool, no None)."""
    m = doc.meta
    title_match = re.search(r"^# (.+)$", doc.body, re.M)
    return {
        "doc_type": m.get("doc_type", ""),
        "company": m.get("company", ""),
        "role": str(m.get("role", "") or ""),
        "year": int(m.get("year") or 0),
        "source_url": str(m.get("source_url", "") or ""),
        "title": title_match.group(1).strip() if title_match else doc.path.stem,
        "market": str(m.get("market", "") or ""),
        "college_tier": str(m.get("college_tier", "") or ""),
        "offer": str(m.get("offer", "") or ""),
        "synthetic": doc.synthetic or m.get("source_url") == "synthetic",
        "path": doc.rel_path,
    }


def _split_sections(body: str) -> tuple[str, list[tuple[str, str]]]:
    """Split Markdown on `## ` headings -> (text before first heading, [(heading, text)])."""
    pieces = re.split(r"^## (.+)$", body, flags=re.M)
    preamble = pieces[0]
    sections = [(pieces[i].strip(), pieces[i + 1].strip()) for i in range(1, len(pieces) - 1, 2)]
    return preamble, sections


def chunk_experience(doc: SourceDoc) -> list[Chunk]:
    """One chunk per round, plus one 'overview' chunk (intro + overall tips).

    Each round chunk is prefixed with "Company | Role | Round" so both BM25 and the
    embedder see the company name even when the round text never mentions it.
    """
    base = _base_metadata(doc)
    fm_rounds = _as_list(doc.meta.get("rounds"))
    file_tags = _as_list(doc.meta.get("topic_tags"))
    preamble, sections = _split_sections(doc.body)
    intro = re.sub(r"^# .+$", "", preamble, flags=re.M).strip()

    chunks: list[Chunk] = []
    overview_parts = [intro] if intro else []
    round_idx = 0
    for heading, text in sections:
        if not heading.lower().startswith("round"):
            overview_parts.append(f"{heading}: {text}")
            continue
        round_key = fm_rounds[round_idx] if round_idx < len(fm_rounds) else "unknown"
        round_idx += 1
        tags = sorted({t.strip() for m in TOPIC_MARKER.findall(text) for t in m.split(",") if t.strip()})
        prefix = f"Company: {base['company']} | Role: {base['role']} | Round: {round_key} ({heading}) | Year: {base['year']}"
        chunks.append(Chunk(
            chunk_id=make_chunk_id(doc.rel_path, len(chunks)),
            text=f"{prefix}\n{text}",
            metadata={**base, "round": round_key, "round_name": heading, "topic_tags": ",".join(tags or file_tags)},
        ))
    if overview_parts:
        prefix = f"Company: {base['company']} | Role: {base['role']} | Overview | Year: {base['year']}"
        chunks.append(Chunk(
            chunk_id=make_chunk_id(doc.rel_path, len(chunks)),
            text=f"{prefix}\n{base['title']}\n" + "\n".join(overview_parts),
            metadata={**base, "round": "overview", "round_name": "Overview", "topic_tags": ",".join(file_tags)},
        ))
    return chunks


_splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_CHARS, chunk_overlap=CHUNK_OVERLAP)


def chunk_generic(doc: SourceDoc) -> list[Chunk]:
    """Header-aware chunking for JDs, CS notes, DSA patterns and HR guides.

    Sections are packed together up to ~CHUNK_CHARS; a single oversized section is
    split recursively with overlap. Short docs (most JDs) stay as one chunk so
    retrieve_jd can return the full JD text.
    """
    base = _base_metadata(doc)
    tags = ",".join(_as_list(doc.meta.get("topic_tags")))
    header = base["title"] + (f" ({base['company']})" if base["company"] else "")
    preamble, sections = _split_sections(doc.body)
    blocks = [re.sub(r"^# .+$", "", preamble, flags=re.M).strip()] + [f"## {h}\n{t}" for h, t in sections]
    blocks = [b for b in blocks if b]

    texts: list[str] = []
    current = ""
    for block in blocks:
        pieces = _splitter.split_text(block) if len(block) > CHUNK_CHARS else [block]
        for piece in pieces:
            if current and len(current) + len(piece) > CHUNK_CHARS:
                texts.append(current)
                current = ""
            current = f"{current}\n\n{piece}".strip()
    if current:
        texts.append(current)

    return [
        Chunk(chunk_id=make_chunk_id(doc.rel_path, i), text=f"{header}\n{t}",
              metadata={**base, "round": "", "round_name": "", "topic_tags": tags,
                        "subject": str(doc.meta.get("subject", "") or doc.meta.get("pattern", "") or "")})
        for i, t in enumerate(texts)
    ]


def chunk_document(doc: SourceDoc) -> list[Chunk]:
    """Pick the chunker for a document's type."""
    chunks = chunk_experience(doc) if doc.meta.get("doc_type") == "experience" else chunk_generic(doc)
    for c in chunks:
        c.metadata["chunk_id"] = c.chunk_id
    return chunks


# ---------- 3-5. tag, embed, upsert ----------

def get_collection(rebuild: bool = False):
    """Open (or recreate) the persistent Chroma collection. Cosine space because vectors are normalised."""
    import chromadb

    settings = get_settings()
    client = chromadb.PersistentClient(path=str(settings.path(settings.chroma_dir)))
    if rebuild:
        try:
            client.delete_collection(COLLECTION)
        except Exception:  # noqa: BLE001 - collection may simply not exist yet
            log.debug("No existing collection to delete")
    return client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})


def upsert_chunks(chunks: list[Chunk], rebuild: bool = False, batch_size: int = 128) -> None:
    """Embed chunks and upsert them into Chroma by chunk_id."""
    from app.rag.embeddings import get_embedder

    embedder = get_embedder()
    collection = get_collection(rebuild=rebuild)
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start:start + batch_size]
        collection.upsert(
            ids=[c.chunk_id for c in batch],
            documents=[c.text for c in batch],
            metadatas=[c.metadata for c in batch],
            embeddings=embedder.embed_documents([c.text for c in batch]),
        )
        log.info("Upserted %d/%d chunks", start + len(batch), len(chunks))


# ---------- 6. stats + CLI ----------

def print_stats(docs: list[SourceDoc], chunks: list[Chunk]) -> None:
    """Print files, chunks per doc_type and company coverage."""
    by_type = Counter(c.metadata["doc_type"] for c in chunks)
    companies = sorted({c.metadata["company"] for c in chunks if c.metadata["company"]})
    print(f"Files: {len(docs)}   Chunks: {len(chunks)}")
    for doc_type in DOC_TYPES:
        print(f"  {doc_type:<12} {by_type.get(doc_type, 0)} chunks")
    print(f"Companies covered: {len(companies)}")
    print("  " + ", ".join(companies))


def run(rebuild: bool = False, exclude_samples: bool = False, doc_type: str | None = None,
        embed: bool = True) -> list[Chunk]:
    """Run the full pipeline and return the chunks that were indexed."""
    doc_types = (doc_type,) if doc_type else DOC_TYPES
    docs = load_documents(exclude_samples=exclude_samples, doc_types=doc_types)
    chunks = [c for d in docs for c in chunk_document(d)]
    auto_tag_chunks(chunks)
    write_chunks(chunks, path=CHUNKS_PATH, replace_doc_types=None if rebuild else set(doc_types))
    if embed:
        upsert_chunks(chunks, rebuild=rebuild and doc_type is None)
    print_stats(docs, chunks)
    return chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the PlacementPilot RAG index.")
    parser.add_argument("--rebuild", action="store_true", help="drop and recreate the index")
    parser.add_argument("--exclude-samples", action="store_true", help="skip data/raw/_samples (synthetic)")
    parser.add_argument("--doc-type", choices=DOC_TYPES, help="only ingest one doc type")
    parser.add_argument("--no-embed", action="store_true", help="only write chunks.jsonl (no model needed)")
    args = parser.parse_args()
    setup_logging()
    run(rebuild=args.rebuild, exclude_samples=args.exclude_samples, doc_type=args.doc_type, embed=not args.no_embed)


if __name__ == "__main__":
    main()
