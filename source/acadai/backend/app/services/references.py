"""Look up curated academic articles and attach their citations to chat replies."""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from ..models import ChatReference

log = logging.getLogger(__name__)
CATALOG = Path(__file__).resolve().parents[2] / "knowledge" / "academic-planning.json"
REFERENCE_LIMIT = 2
SOURCE_REQUEST = re.compile(
    r"\b(?:sources?|articles?|papers?|studies|research|evidence|citations?|references?|(?:that|the|this) study)\b",
    re.I,
)
CITATION = re.compile(r"\[(\d{1,2})\]")
SOURCES_HEADING = "\n\nSources\n"
SOURCE_LINE = re.compile(r"\[(\d{1,2})\] (.+) — (https://\S+)")


@dataclass(frozen=True)
class Reference:
    topic: str
    url: str
    keywords: list[str]
    title: str | None = None
    authors: str | None = None
    year: int | None = None
    doi: str | None = None
    summary: str | None = None
    record_url: str | None = None

    @property
    def label(self) -> str:
        if self.title is None:
            return f"{self.topic} (unverified link)"
        if self.authors and self.year:
            return f"{self.title} ({self.authors}, {self.year})"
        return self.title


@cache
def load_references() -> tuple[Reference, ...]:
    try:
        data = json.loads(CATALOG.read_text(encoding="utf-8"))
        return tuple(Reference(**row) for row in data)
    except (OSError, ValueError, TypeError):
        log.warning("Could not load the academic reference catalog.")
        return ()


def find_references(query: str, previous_question: str = "") -> list[Reference]:
    def words(text: str) -> str:
        return f" {' '.join(re.findall(r'\w+', text.casefold()))} "

    def matches(text: str, reference: Reference) -> int:
        normalized = words(text)
        return max((len(phrase.split()) for phrase in reference.keywords if words(phrase) in normalized), default=0)

    candidates = []
    lowered = query.casefold()
    asking_for_sources = SOURCE_REQUEST.search(query) is not None
    for reference in load_references():
        exact = any(
            identifier and identifier.casefold() in lowered
            for identifier in (reference.url, reference.doi, reference.title, reference.record_url)
        )
        score = 100 if exact else matches(query, reference) * 2
        if asking_for_sources:
            score += matches(previous_question, reference)
        if score:
            candidates.append((score, reference))
    candidates.sort(key=lambda item: (item[0], item[1].summary is not None), reverse=True)
    return [reference for _, reference in candidates[:REFERENCE_LIMIT]]


def cite_reply(reply: str, references: list[Reference]) -> tuple[str, list[ChatReference]]:
    if not references:
        return reply, []
    cited = {}
    reply = reply.partition(SOURCES_HEADING)[0].rstrip()

    def replace(match: re.Match[str]) -> str:
        number = int(match[1])
        if not 1 <= number <= len(references):
            return ""
        reference = references[number - 1]
        cited[number] = ChatReference(number=number, title=reference.label, url=reference.url)
        return f"[{number}]"

    return CITATION.sub(replace, reply).strip(), list(cited.values())


def reply_for_storage(reply: str, references: list[ChatReference]) -> str:
    if not references:
        return reply
    lines = [f"[{ref.number}] {ref.title} — {ref.url}" for ref in references]
    return reply + SOURCES_HEADING + "\n".join(lines)


def read_saved_reply(content: str) -> tuple[str, list[ChatReference]]:
    reply, separator, footer = content.rpartition(SOURCES_HEADING)
    if not separator:
        return content, []
    known_urls = {reference.url for reference in load_references()}
    references = []
    for line in footer.splitlines():
        match = SOURCE_LINE.fullmatch(line)
        if match is None or match[3] not in known_urls:
            return content, []
        references.append(ChatReference(number=int(match[1]), title=match[2], url=match[3]))
    return (reply, references) if references else (content, [])
