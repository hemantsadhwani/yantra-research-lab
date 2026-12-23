"""Typed records that pass between fetching a PDF, parsing it and labelling its pages."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

BlockKind = Literal["text", "table", "formula", "image"]


class SourceDoc(BaseModel):
    """A discovered source, before anything is downloaded."""
    id: str                                   # e.g. arXiv id '2607.01705v1'
    title: str
    abstract: str = ""
    pdf_url: str
    categories: list[str] = Field(default_factory=list)
    published: str = ""
    source_type: str = "arxiv_pdf"


class FetchedDoc(BaseModel):
    """A source after fetch: raw bytes on disk (bronze), content-addressed."""
    source: SourceDoc
    local_path: str
    sha256: str
    n_bytes: int
    from_cache: bool = False


class Block(BaseModel):
    """One extracted unit of content with provenance back to a page."""
    kind: BlockKind
    text: str = ""                            # text / table-as-text / formula text / image caption
    page: int = 0
    image_path: str | None = None          # set for kind == 'image'
    meta: dict[str, Any] = Field(default_factory=dict)


class ParsedDoc(BaseModel):
    """A document after multimodal parsing (silver layer)."""
    source_id: str
    title: str
    pdf_url: str
    n_pages: int = 0                          # total pages in the PDF
    pages_processed: int = 0                  # pages actually parsed (may be capped for speed)
    blocks: list[Block] = Field(default_factory=list)
    n_images: int = 0
    n_tables: int = 0
    n_captioned: int = 0                      # figures rasterized + vision-captioned (sub-project A)
    has_math: bool = False
    ocr_used: bool = False
    parser: str = "pymupdf"
