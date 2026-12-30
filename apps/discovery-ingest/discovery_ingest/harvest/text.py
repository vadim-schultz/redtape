"""Split xZufi HTML into plain fragments: leaf list items with their condition, or line-separated paragraphs."""

from __future__ import annotations

import re
from typing import NamedTuple

from selectolax.lexbor import LexborHTMLParser, LexborNode

_BREAK = re.compile(r"<br\s*/?>", re.IGNORECASE)
_LEADING = re.compile(r"^(?:[-–—•·*▪]+\s*|\(?\d{1,2}[.)]\s+|[a-z]\)\s+)")
_TRAILING = re.compile(r"(?:\s+(?:oder|und|sowie))?[\s;,.]*$", re.IGNORECASE)
_INTRO_END = re.compile(r":\s*$")


class Fragment(NamedTuple):
    """One text fragment of a module, the condition that governs it, and the URL of a link when it is one."""

    text: str
    condition: str | None = None
    url: str | None = None


def _parse(html: str) -> LexborHTMLParser:
    return LexborHTMLParser(_BREAK.sub("\n", html))


def collapse(text: str) -> str:
    """Collapse every whitespace run, non-breaking spaces included, to one space."""
    return " ".join(text.split())


def _strip_bullets(text: str) -> str:
    return _LEADING.sub("", text)


def _strip_list_punctuation(text: str) -> str:
    return _TRAILING.sub("", text)


def plain_text(html: str) -> str:
    """Return the visible text of ``html`` with collapsed whitespace."""
    body = _parse(html).body
    return collapse(body.text(separator=" ")) if body is not None else ""


def _leaf_items(tree: LexborHTMLParser) -> list[LexborNode]:
    """List items without a nested list item: the parent of a nested list only labels its children."""
    return [item for item in tree.css("li") if len(item.css("li")) == 1]


def _own_text(node: LexborNode) -> str:
    """Return the text of ``node`` without the text of its nested elements."""
    return collapse(node.text(deep=False, separator=" "))


def _leaf_text(leaf: LexborNode) -> str:
    return _strip_list_punctuation(_strip_bullets(collapse(leaf.text(separator=" "))))


def _previous_element(node: LexborNode) -> LexborNode | None:
    """Return the nearest preceding sibling that is an element, skipping whitespace between them."""
    sibling = node.prev
    while sibling is not None and sibling.tag == "-text" and not collapse(sibling.text()):
        sibling = sibling.prev
    return sibling


def _intro_before(container: LexborNode) -> str | None:
    """Return the paragraph before a top-level list when it ends with a colon, without the colon."""
    sibling = _previous_element(container)
    if sibling is None or sibling.tag != "p":
        return None
    text = collapse(sibling.text(separator=" "))
    return _INTRO_END.sub("", text) if _INTRO_END.search(text) else None


def _condition(leaf: LexborNode) -> str | None:
    """Return the condition that governs ``leaf``: its enclosing list item, or the intro of its top-level list."""
    container = leaf.parent
    if container is None:
        return None
    outer = container.parent
    if outer is not None and outer.tag == "li":
        return _INTRO_END.sub("", _own_text(outer)) or None
    return _intro_before(container)


def list_entries(html: str) -> list[Fragment]:
    """Return the leaf list items with their conditions, or the paragraph lines when there is no list item."""
    tree = _parse(html)
    leaves = _leaf_items(tree)
    if not leaves:
        return [Fragment(line) for line in paragraph_lines(html)]
    return [Fragment(_leaf_text(leaf), _condition(leaf)) for leaf in leaves]


def paragraph_lines(html: str) -> list[str]:
    """Return the text lines of every paragraph (or of the body when there is none), punctuation kept."""
    tree = _parse(html)
    blocks = tree.css("p") or ([tree.body] if tree.body is not None else [])
    lines = (line for block in blocks for line in block.text().splitlines())
    return [_strip_bullets(collapse(line)) for line in lines]
