"""Generic fixed-size-with-overlap chunker for arbitrary user documents.

Unlike sec2md.chunk_pages() (section-aligned, SEC-specific), this has no
knowledge of document structure — it just walks word-by-word across all
pages and cuts chunks at a target size, keeping an overlap so context
isn't lost at chunk boundaries. This is the accepted quality regression
named in the changeover plan versus the original SEC pipeline's chunking.
"""

from dataclasses import dataclass

CHUNK_SIZE_WORDS = 400
CHUNK_OVERLAP_WORDS = 50


@dataclass
class GenericChunk:
    content: str
    page_start: int
    page_end: int


def chunk_pages(pages: list[tuple[int, str]]) -> list[GenericChunk]:
    """pages: [(page_number, text), ...] from a parser in parsers.py.

    Flattens all pages into one word stream (tracking which page each word
    came from), then slides a fixed-size window with overlap across it.
    """
    words_with_page: list[tuple[str, int]] = []
    for page_number, text in pages:
        for word in text.split():
            words_with_page.append((word, page_number))

    if not words_with_page:
        return []

    chunks: list[GenericChunk] = []
    start = 0
    step = CHUNK_SIZE_WORDS - CHUNK_OVERLAP_WORDS

    while start < len(words_with_page):
        end = min(start + CHUNK_SIZE_WORDS, len(words_with_page))
        window = words_with_page[start:end]

        content = " ".join(w for w, _ in window)
        page_start = window[0][1]
        page_end = window[-1][1]

        chunks.append(GenericChunk(content=content, page_start=page_start, page_end=page_end))

        if end == len(words_with_page):
            break
        start += step

    return chunks