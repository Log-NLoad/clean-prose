"""Two-stage region scanner classifying Protected Zones, Math Spans, and Prose Regions."""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
import re

from clean_prose.types import (
    DEFAULT_PROSE_HINTS,
    BlockLang,
    BulletHint,
    Format,
    FormatArg,
    GapKind,
    ItalicHint,
    LangMode,
    ProseHints,
    Region,
    ScanResult,
    ZoneKind,
)

_EXT_TO_FORMAT: dict[str, Format] = {
    ".md": "md",
    ".markdown": "md",
    ".mdx": "md",
    ".html": "html",
    ".htm": "html",
    ".xhtml": "html",
    ".tex": "tex",
    ".ltx": "tex",
    ".latex": "tex",
    ".txt": "txt",
}

# Persian/Arabic letters and Persian/Arabic-Indic digits/numeric punctuation.
_PERSIAN_LETTER_RE = re.compile(
    r"[\u0621-\u065F\u0670-\u06D3\u06D5\u06EE-\u06EF\u06FA-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]"
)
_PERSIAN_DIGIT_PUNCT_RE = re.compile(r"[\u0660-\u0669\u06F0-\u06F9\u066B\u066C\u066A]")
_LATIN_LETTER_RE = re.compile(r"[A-Za-z]")

# Markdown block patterns
_FRONTMATTER_RE = re.compile(
    r"\A(?:\ufeff)?---[ \t]*\r?\n.*?\r?\n(?:---|\.\.\.)[ \t]*(?:\r?\n|\Z)", re.DOTALL
)
_FENCE_OPEN_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
_CALLOUT_HEADER_RE = re.compile(r"^([ \t]{0,3}>[ \t]*\[![^\]]+\][+-]?[ \t]*)")
_CALLOUT_PREFIX_RE = re.compile(r"^([ \t]{0,3}>[ \t]?)")
_NESTED_QUOTE_RE = re.compile(r"^[ \t]{0,3}>[ \t]*>")
_PLAIN_QUOTE_RE = re.compile(r"^[ \t]{0,3}>")
_REF_LINK_DEF_RE = re.compile(r"^[ \t]{0,3}\[[^\]]+\]:[ \t]+\S+.*(?:\r?\n|\Z)")
_MD_HEADING_RE = re.compile(r"^[ \t]{0,3}#{1,6}[ \t]")
_MD_CALLOUT_HR_RE = re.compile(r"^[ \t]{0,3}-(?:[ \t]*-){2,}[ \t]*$")
_MD_BLOCK_START_RE = re.compile(r"^[ \t]{0,3}(?:#{1,6}[ \t]|[-*+][ \t]|\d+[.)][ \t]|\|)")

# Ignore directive patterns
_IGNORE_START_RE = re.compile(r"<!--\s*style:ignore-start\b[^>]*-->", re.IGNORECASE)
_IGNORE_END_RE = re.compile(r"<!--\s*(?:style:ignore-end|/style:ignore)\b[^>]*-->", re.IGNORECASE)
_IGNORE_NEXT_LINE_RE = re.compile(r"<!--\s*style:ignore-next-line\b[^>]*-->", re.IGNORECASE)
_IGNORE_SIMPLE_RE = re.compile(r"<!--\s*style:ignore\b[^>]*-->", re.IGNORECASE)
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)

# HTML tag patterns
_HTML_TAG_OPEN_RE = re.compile(
    r"<([A-Za-z][A-Za-z0-9:-]*)((?:\s+[^<>\"']*(?:\"[^\"]*\"|'[^']*')?)*?)\s*(/?)>",
    re.DOTALL,
)
_HTML_ANY_TAG_RE = re.compile(
    r"</?[A-Za-z!][^<>\"']*(?:(?:\"[^\"]*\"|'[^']*')[^<>\"']*)*>",
    re.DOTALL,
)
_DATA_IGNORE_ATTR_RE = re.compile(
    r"\bdata-style-ignore(?:\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+))?", re.IGNORECASE
)
_CLASS_ATTR_RE = re.compile(
    r"""\bclass\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE
)
_PROTECTED_HTML_TAGS = {
    "script": "html_script",
    "style": "html_style",
    "svg": "html_svg",
    "blockquote": "html_blockquote",
    "pre": "html_pre",
    "code": "html_code",
}
_VOID_HTML_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}
_BLOCK_HTML_TAGS = {
    "address", "article", "aside", "dd", "details", "div", "dl", "dt",
    "figcaption", "figure", "footer", "h1", "h2", "h3", "h4", "h5", "h6",
    "header", "hr", "li", "main", "nav", "ol", "p", "section", "summary",
    "table", "tbody", "td", "tfoot", "th", "thead", "tr", "ul",
}

# Inline URL / link / wiki-link patterns
_AUTOLINK_RE = re.compile(r"<(?:https?://|mailto:)[^>\s]+>")
_BARE_URL_RE = re.compile(r"(?:https?://|mailto:)[^\s<>()\[\]\"']+")
_WIKI_EMBED_RE = re.compile(r"!\[\[[^\]]+\]\]")
_WIKI_LINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
_MD_IMAGE_LINK_RE = re.compile(r"(!?\[)([^\]]*?)(\]\([^)\n]+\))")

# LaTeX environment & command tables
_TEX_MATH_ENVS = {
    "equation", "equation*", "align", "align*", "aligned",
    "gather", "gather*", "multline", "multline*", "flalign", "flalign*",
    "alignat", "alignat*", "eqnarray", "eqnarray*", "math", "displaymath",
    "cases", "split",
}
_TEX_VERBATIM_ENVS = {"verbatim", "verbatim*", "lstlisting", "minted", "Verbatim", "comment"}
_TEX_QUOTE_ENVS = {"quote", "quotation"}
_TEX_PROTECTED_ARG_CMDS = {
    "url": "url",
    "href": "url",
    "texttt": "latex_verbatim",
    "label": "latex_command",
    "ref": "latex_command",
    "eqref": "latex_command",
    "pageref": "latex_command",
    "autoref": "latex_command",
    "cref": "latex_command",
    "cite": "latex_command",
    "citep": "latex_command",
    "citet": "latex_command",
    "includegraphics": "latex_command",
    "input": "latex_command",
    "include": "latex_command",
    "usepackage": "latex_command",
    "documentclass": "latex_command",
}
_TEX_BLOCK_CMDS = {
    "part", "chapter", "section", "subsection", "subsubsection", "paragraph", "item",
}
_TEX_BEGIN_DOC_RE = re.compile(r"\\begin\{document\}")
_TEX_END_DOC_RE = re.compile(r"\\end\{document\}")
_TEX_ENV_OPEN_RE = re.compile(r"\\begin\{([^}]+)\}")
_TEX_ENV_CLOSE_RE = re.compile(r"\\end\{([^}]+)\}")
_TEX_CMD_RE = re.compile(r"\\([A-Za-z@]+)\*?")
_TEX_IGNORE_START_RE = re.compile(r"%\s*style:ignore-start\b[^\n]*", re.IGNORECASE)
_TEX_IGNORE_END_RE = re.compile(r"%\s*(?:style:ignore-end|/style:ignore)\b[^\n]*", re.IGNORECASE)
_TEX_IGNORE_NEXT_RE = re.compile(r"%\s*style:ignore-next-line\b[^\n]*", re.IGNORECASE)

# Scanner-level structural prose-hint patterns (kept inside scanner per ADR-0001)
_INLINE_HTML_TAG_RE = re.compile(
    r"^<(/?)(?:span|em|i|strong|b|u|s|sub|sup|small|mark|abbr|bdi|bdo|a|cite|q|time|dfn|var|kbd|samp|wbr)\b",
    re.IGNORECASE,
)
_HTML_TAG_TOKEN_RE = re.compile(
    r"<(/?)([A-Za-z][A-Za-z0-9:-]*)(?:\s+[^<>\"']*(?:\"[^\"]*\"|'[^']*')?)*?\s*(/?)>",
    re.DOTALL,
)
_TEX_INLINE_CMD_RE = re.compile(
    r"^\\(?:emph|textit|textbf|textsc|textrm|textsf|underline|text)\b"
)
_TEX_TOKEN_RE = re.compile(
    r"\\begin\{[^}]+\}|\\end\{[^}]+\}|\\[A-Za-z@]+\*?|\{|\}"
)
_HINT_WORD_RE = re.compile(
    r"[\u0621-\u06FF0-9A-Za-z]+(?:[\u200C'-][\u0621-\u06FF0-9A-Za-z]+)*"
)


@dataclass
class _DraftRegion:
    kind: ZoneKind
    start: int
    end: int
    reason: str
    block_id: int
    in_callout: bool = False
    callout_prefix: str = ""


class _RegionBuilder:
    """Builds a disjoint, contiguous partition of a document and assigns block languages."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.drafts: list[_DraftRegion] = []
        self.block_id = 0
        self._line_starts = self._compute_line_starts(text)

    @staticmethod
    def _compute_line_starts(text: str) -> list[int]:
        starts = [0]
        pos = 0
        while True:
            idx = text.find("\n", pos)
            if idx == -1:
                break
            starts.append(idx + 1)
            pos = idx + 1
        return starts

    def line_of(self, offset: int) -> int:
        return bisect_right(self._line_starts, offset)

    def next_block(self) -> None:
        self.block_id += 1

    def add(
        self,
        kind: ZoneKind,
        start: int,
        end: int,
        reason: str,
        *,
        in_callout: bool = False,
        callout_prefix: str = "",
    ) -> None:
        if end <= start:
            return
        if self.drafts:
            prev = self.drafts[-1]
            if (
                prev.kind is kind
                and prev.reason == reason
                and prev.end == start
                and prev.block_id == self.block_id
                and prev.in_callout == in_callout
                and prev.callout_prefix == callout_prefix
            ):
                prev.end = end
                return
        self.drafts.append(
            _DraftRegion(
                kind=kind,
                start=start,
                end=end,
                reason=reason,
                block_id=self.block_id,
                in_callout=in_callout,
                callout_prefix=callout_prefix,
            )
        )

    def finalize(
        self,
        *,
        doc_format: Format,
        lang_mode: LangMode,
        scoped_to_main: bool,
    ) -> ScanResult:
        if not self.text:
            return ScanResult(
                regions=(),
                scoped_to_main=scoped_to_main,
                detected_languages=(),
                prose_hints=DEFAULT_PROSE_HINTS,
            )

        block_lang_map = _classify_blocks(self.text, self.drafts, lang_mode=lang_mode)
        detected: set[str] = set()
        regions: list[Region] = []
        pending_gap: dict[int, GapKind] = {}

        for draft in self.drafts:
            slice_text = self.text[draft.start : draft.end]
            lang: BlockLang | None = None
            gap_before: GapKind = "none"
            if draft.kind is ZoneKind.PROSE:
                if draft.reason == "html_comment" or not slice_text.strip():
                    lang = "neutral"
                else:
                    lang = block_lang_map.get(draft.block_id, "neutral")
                    if lang in ("fa", "en") and (
                        _has_script_signal(slice_text) or lang_mode != "auto"
                    ):
                        detected.add(lang)
                if draft.reason not in ("html_comment", "md_callout_hr"):
                    gap_before = pending_gap.pop(draft.block_id, "none")
            else:
                gap = _classify_non_prose_gap(draft.kind, draft.reason, slice_text)
                prev_gap = pending_gap.get(draft.block_id, "none")
                if gap == "zone" or (gap == "space" and prev_gap == "none"):
                    pending_gap[draft.block_id] = gap

            regions.append(
                Region(
                    kind=draft.kind,
                    start=draft.start,
                    end=draft.end,
                    text=slice_text,
                    reason=draft.reason,
                    lang=lang,
                    line=self.line_of(draft.start),
                    block=draft.block_id + 1,
                    in_callout=draft.in_callout,
                    callout_prefix=draft.callout_prefix,
                    gap_before=gap_before,
                )
            )

        region_tuple = tuple(regions)
        hints = _extract_prose_hints(region_tuple, doc_format=doc_format)
        return ScanResult(
            regions=region_tuple,
            scoped_to_main=scoped_to_main,
            detected_languages=tuple(sorted(detected)),
            prose_hints=hints,
        )


def _has_script_signal(text: str) -> bool:
    return bool(
        _PERSIAN_LETTER_RE.search(text)
        or _LATIN_LETTER_RE.search(text)
        or _PERSIAN_DIGIT_PUNCT_RE.search(text)
    )


def _classify_blocks(
    text: str,
    drafts: list[_DraftRegion],
    *,
    lang_mode: LangMode,
) -> dict[int, BlockLang]:
    block_texts: dict[int, list[str]] = {}
    for draft in drafts:
        if draft.kind is ZoneKind.PROSE and draft.reason != "html_comment":
            block_texts.setdefault(draft.block_id, []).append(text[draft.start : draft.end])

    result: dict[int, BlockLang] = {}
    for block_id, chunks in block_texts.items():
        combined = "".join(chunks)
        if not combined.strip():
            result[block_id] = "neutral"
            continue
        if lang_mode != "auto":
            result[block_id] = lang_mode
            continue
        fa_count = len(_PERSIAN_LETTER_RE.findall(combined))
        en_count = len(_LATIN_LETTER_RE.findall(combined))
        total = fa_count + en_count
        if total > 0:
            result[block_id] = "fa" if (fa_count > 0 and (fa_count / total) >= 0.25) else "en"
        elif _PERSIAN_DIGIT_PUNCT_RE.search(combined):
            result[block_id] = "fa"
        else:
            result[block_id] = "neutral"
    return result


def resolve_format(format_arg: FormatArg, filename: str | Path | None = None) -> Format:
    """Resolve explicit or extension-inferred document format."""
    if format_arg != "auto":
        return format_arg
    if filename is not None:
        ext = Path(filename).suffix.lower()
        if ext in _EXT_TO_FORMAT:
            return _EXT_TO_FORMAT[ext]
    return "txt"


def scan_document(
    text: str,
    *,
    doc_format: Format,
    lang_mode: LangMode = "auto",
) -> ScanResult:
    """Partition text into disjoint Protected Zones, Math Spans, and Prose Regions."""
    if not text:
        return ScanResult(regions=(), scoped_to_main=False, detected_languages=())

    builder = _RegionBuilder(text)
    if doc_format == "md":
        _scan_markdown(text, builder)
        return builder.finalize(doc_format="md", lang_mode=lang_mode, scoped_to_main=False)
    if doc_format == "html":
        scoped_to_main = _scan_html(text, builder)
        return builder.finalize(
            doc_format="html", lang_mode=lang_mode, scoped_to_main=scoped_to_main
        )
    if doc_format == "tex":
        _scan_latex(text, builder)
        return builder.finalize(doc_format="tex", lang_mode=lang_mode, scoped_to_main=False)

    _scan_plain_text_range(
        text, 0, len(text), builder, reason="prose", math_prefix="", split_paragraphs=True
    )
    return builder.finalize(doc_format="txt", lang_mode=lang_mode, scoped_to_main=False)


# ---------------------------------------------------------------------------
# Shared HTML, Math, Ignore, and URL helpers
# ---------------------------------------------------------------------------


def _line_end(text: str, start: int) -> int:
    nl = text.find("\n", start)
    return nl + 1 if nl != -1 else len(text)


def _find_matching_html_element(text: str, tag_name: str, open_end: int) -> int:
    """Return end offset after the matching closing tag for `tag_name`."""
    tag_lower = tag_name.lower()
    if tag_lower in _VOID_HTML_TAGS:
        return open_end
    if tag_lower in ("script", "style"):
        close_re = re.compile(rf"</{re.escape(tag_lower)}\s*>", re.IGNORECASE)
        match = close_re.search(text, open_end)
        return match.end() if match else len(text)

    token_re = re.compile(
        rf"<(/?){re.escape(tag_lower)}(?=[\s/>])[^>]*>",
        re.IGNORECASE | re.DOTALL,
    )
    depth = 1
    pos = open_end
    while depth > 0:
        match = token_re.search(text, pos)
        if not match:
            return len(text)
        pos = match.end()
        if match.group(1) == "/":
            depth -= 1
        elif not match.group(0).rstrip().endswith("/>"):
            depth += 1
    return pos


def _html_inner_end(text: str, open_end: int, elem_end: int, tag_name: str) -> int:
    close_m = re.search(
        rf"</{re.escape(tag_name)}\s*>\Z", text[open_end:elem_end], re.IGNORECASE
    )
    return open_end + close_m.start() if close_m else elem_end


def _extract_class_tokens(attrs: str) -> set[str]:
    match = _CLASS_ATTR_RE.search(attrs)
    if not match:
        return set()
    raw = match.group(1) or match.group(2) or match.group(3) or ""
    return {tok.strip().lower() for tok in raw.split() if tok.strip()}


def _try_scan_html_special_element(
    text: str,
    tag_start: int,
    limit: int,
    builder: _RegionBuilder,
    *,
    prefix_start: int | None = None,
    in_callout: bool = False,
    callout_prefix: str = "",
) -> tuple[int, str] | None:
    """Emit a protected HTML element or `.tex`/`.tex-block` Math Span if matched at `tag_start`.

    Returns `(elem_end, tag_lower)` if matched, else `None`.
    """
    open_m = _HTML_TAG_OPEN_RE.match(text, tag_start, limit)
    if not open_m:
        return None
    tag_name = open_m.group(1)
    tag_lower = tag_name.lower()
    attrs = open_m.group(2)
    self_closing = bool(open_m.group(3))
    emit_start = prefix_start if prefix_start is not None else tag_start

    has_ignore = bool(_DATA_IGNORE_ATTR_RE.search(attrs))
    if has_ignore or tag_lower in _PROTECTED_HTML_TAGS:
        elem_end = (
            open_m.end()
            if self_closing
            else min(limit, _find_matching_html_element(text, tag_name, open_m.end()))
        )
        reason = "html_ignore" if has_ignore else _PROTECTED_HTML_TAGS[tag_lower]
        builder.add(
            ZoneKind.PROTECTED,
            emit_start,
            elem_end,
            reason,
            in_callout=in_callout,
            callout_prefix=callout_prefix,
        )
        return elem_end, tag_lower

    classes = _extract_class_tokens(attrs)
    if "tex-block" in classes or "tex" in classes:
        elem_end = (
            open_m.end()
            if self_closing
            else min(limit, _find_matching_html_element(text, tag_name, open_m.end()))
        )
        inner_end = _html_inner_end(text, open_m.end(), elem_end, tag_name)
        builder.add(
            ZoneKind.PROTECTED,
            emit_start,
            open_m.end(),
            "html_tag",
            in_callout=in_callout,
            callout_prefix=callout_prefix,
        )
        math_reason = "html_tex_block" if "tex-block" in classes else "html_tex"
        builder.add(
            ZoneKind.MATH,
            open_m.end(),
            inner_end,
            math_reason,
            in_callout=in_callout,
            callout_prefix=callout_prefix,
        )
        builder.add(
            ZoneKind.PROTECTED,
            inner_end,
            elem_end,
            "html_tag",
            in_callout=in_callout,
            callout_prefix=callout_prefix,
        )
        return elem_end, tag_lower

    return None


def _is_escaped(text: str, pos: int) -> bool:
    backslashes = 0
    cursor = pos - 1
    while cursor >= 0 and text[cursor] == "\\":
        backslashes += 1
        cursor -= 1
    return (backslashes % 2) == 1


def _find_inline_dollar_end(text: str, start: int, limit: int) -> int | None:
    """Find closing `$` for inline math starting at `start`, avoiding currency false positives."""
    if start + 1 >= limit:
        return None
    if text[start + 1] in ("$", " ", "\t", "\r", "\n"):
        return None
    pos = start + 1
    while pos < limit:
        ch = text[pos]
        if ch == "\n":
            if pos + 1 < limit and text[pos + 1] == "\n":
                return None
        elif ch == "$" and not _is_escaped(text, pos):
            if pos + 1 < limit and text[pos + 1] == "$":
                return None
            if text[pos - 1] in (" ", "\t", "\r", "\n"):
                return None
            if pos + 1 < limit and text[pos + 1].isdigit():
                return None
            return pos + 1
        pos += 1
    return None


def _find_closing_delimiter(text: str, start: int, closing: str, limit: int) -> int | None:
    pos = start
    while pos < limit:
        idx = text.find(closing, pos, limit)
        if idx == -1:
            return None
        if not _is_escaped(text, idx):
            return idx + len(closing)
        pos = idx + len(closing)
    return None


def _try_match_inline_math(
    text: str, pos: int, limit: int, *, prefix: str
) -> tuple[int, str] | None:
    """Match `$...$`, `$$...$$`, `\\(...\\)`, or `\\[...\\]` at `pos`."""
    ch = text[pos]
    if ch == "$" and not _is_escaped(text, pos):
        if pos + 1 < limit and text[pos + 1] == "$":
            m_end = _find_closing_delimiter(text, pos + 2, "$$", limit)
            if m_end is not None:
                return m_end, f"{prefix}display_dollar"
        else:
            m_end = _find_inline_dollar_end(text, pos, limit)
            if m_end is not None:
                return m_end, f"{prefix}inline_dollar"
    elif ch == "\\" and pos + 1 < limit and not _is_escaped(text, pos):
        nxt = text[pos + 1]
        if nxt == "(":
            m_end = _find_closing_delimiter(text, pos + 2, "\\)", limit)
            if m_end is not None:
                return m_end, f"{prefix}inline_paren"
        elif nxt == "[":
            m_end = _find_closing_delimiter(text, pos + 2, "\\]", limit)
            if m_end is not None:
                return m_end, f"{prefix}display_bracket"
    return None


def _try_match_bare_url(text: str, pos: int, limit: int) -> int | None:
    ch = text[pos]
    if ch not in ("h", "m"):
        return None
    if not (
        text.startswith("http://", pos)
        or text.startswith("https://", pos)
        or text.startswith("mailto:", pos)
    ):
        return None
    url_m = _BARE_URL_RE.match(text, pos, limit)
    if not url_m:
        return None
    url_end = url_m.end()
    while url_end > pos and text[url_end - 1] in ".,;:!?":
        url_end -= 1
    return url_end if url_end > pos else None


def _find_ignore_directive_end(text: str, start: int, limit: int) -> tuple[int, str] | None:
    """Match an explicit `<!-- style:ignore... -->` block or directive at `start`."""
    m_start = _IGNORE_START_RE.match(text, start, limit)
    if m_start:
        m_end = _IGNORE_END_RE.search(text, m_start.end(), limit)
        return (m_end.end() if m_end else limit), "ignore_block"

    m_next = _IGNORE_NEXT_LINE_RE.match(text, start, limit)
    if m_next:
        nl = text.find("\n", m_next.end(), limit)
        if nl == -1:
            return limit, "ignore_block"
        next_nl = text.find("\n", nl + 1, limit)
        return (next_nl + 1 if next_nl != -1 else limit), "ignore_block"

    m_simple = _IGNORE_SIMPLE_RE.match(text, start, limit)
    if m_simple:
        m_end = _IGNORE_END_RE.search(text, m_simple.end(), limit)
        if m_end:
            return m_end.end(), "ignore_block"
        return m_simple.end(), "ignore_comment"

    return None


def _match_latex_math_env(text: str, start: int, limit: int) -> int | None:
    """Match a bare `\\begin{math_env}...\\end{math_env}` block at `start`."""
    env_m = _TEX_ENV_OPEN_RE.match(text, start, limit)
    if not env_m:
        return None
    env_name = env_m.group(1).strip()
    if env_name not in _TEX_MATH_ENVS:
        return None
    close_token = f"\\end{{{env_name}}}"
    close_idx = text.find(close_token, env_m.end(), limit)
    return close_idx + len(close_token) if close_idx != -1 else limit


# ---------------------------------------------------------------------------
# Markdown / Obsidian Scanner
# ---------------------------------------------------------------------------


def _scan_markdown(text: str, builder: _RegionBuilder) -> None:
    n = len(text)
    pos = 0

    fm = _FRONTMATTER_RE.match(text)
    if fm:
        builder.add(ZoneKind.PROTECTED, 0, fm.end(), "yaml_frontmatter")
        pos = fm.end()
        builder.next_block()

    while pos < n:
        line_end = _line_end(text, pos)
        line = text[pos:line_end]
        stripped = line.strip()

        if not stripped:
            builder.add(ZoneKind.PROSE, pos, line_end, "prose")
            builder.next_block()
            pos = line_end
            continue

        # Explicit ignore directives & multi-line HTML comments starting on this line
        lws = len(line) - len(line.lstrip(" \t"))
        if line[lws:].startswith("<!--"):
            ign = _find_ignore_directive_end(text, pos + lws, n)
            if ign is not None:
                end_pos, reason = ign
                if end_pos < n and text[end_pos] == "\n":
                    end_pos += 1
                builder.add(ZoneKind.PROTECTED, pos, end_pos, reason)
                builder.next_block()
                pos = end_pos
                continue
            cm = _HTML_COMMENT_RE.match(text, pos + lws, n)
            if cm:
                end_pos = cm.end()
                if lws > 0:
                    builder.add(ZoneKind.PROSE, pos, pos + lws, "prose")
                builder.add(ZoneKind.PROSE, pos + lws, end_pos, "html_comment")
                if end_pos < n and text[end_pos] == "\n":
                    builder.add(ZoneKind.PROSE, end_pos, end_pos + 1, "prose")
                    end_pos += 1
                builder.next_block()
                pos = end_pos
                continue

        # Fenced code block
        fence_m = _FENCE_OPEN_RE.match(line)
        if fence_m:
            end_pos = _consume_fenced_code(text, pos, fence_m.group(1), callout=False)
            builder.add(ZoneKind.PROTECTED, pos, end_pos, "fenced_code")
            builder.next_block()
            pos = end_pos
            continue

        # Display math blocks (`$$`, `\[`, or bare `\begin{align*}...\end{align*}`)
        if stripped.startswith("$$"):
            end_pos = _consume_md_display_math(text, pos, "$$", callout=False)
            if end_pos is not None:
                builder.add(ZoneKind.MATH, pos, end_pos, "md_display_dollar")
                pos = end_pos
                continue
        if stripped.startswith("\\["):
            end_pos = _consume_md_display_math(text, pos, "\\[", callout=False)
            if end_pos is not None:
                builder.add(ZoneKind.MATH, pos, end_pos, "md_display_bracket")
                pos = end_pos
                continue
        if stripped.startswith("\\begin{"):
            env_end = _match_latex_math_env(text, pos + lws, n)
            if env_end is not None:
                if lws > 0:
                    builder.add(ZoneKind.PROSE, pos, pos + lws, "prose")
                builder.add(ZoneKind.MATH, pos + lws, env_end, "latex_math_env")
                if env_end < n and text[env_end] == "\n":
                    builder.add(ZoneKind.PROSE, env_end, env_end + 1, "prose")
                    env_end += 1
                builder.next_block()
                pos = env_end
                continue

        # Embedded HTML protected or math blocks
        if stripped.startswith("<") and not stripped.startswith("<!--"):
            html_res = _try_scan_html_special_element(
                text, pos + lws, n, builder, prefix_start=pos
            )
            if html_res is not None:
                end_pos, _ = html_res
                if end_pos < n and text[end_pos] == "\n":
                    builder.add(ZoneKind.PROSE, end_pos, end_pos + 1, "prose")
                    end_pos += 1
                builder.next_block()
                pos = end_pos
                continue

        # Obsidian callouts vs plain Markdown blockquotes
        if _PLAIN_QUOTE_RE.match(line):
            if _CALLOUT_HEADER_RE.match(line):
                pos = _consume_obsidian_callout(text, pos, builder)
            else:
                end_pos = _consume_plain_md_blockquote(text, pos)
                builder.add(ZoneKind.PROTECTED, pos, end_pos, "md_blockquote")
                builder.next_block()
                pos = end_pos
            continue

        # Reference link definition (`[id]: https://...`)
        if _REF_LINK_DEF_RE.match(line):
            builder.add(ZoneKind.PROTECTED, pos, line_end, "url")
            builder.next_block()
            pos = line_end
            continue

        # Mid-line `<!-- style:ignore -->` protects the current line unambiguously
        if _IGNORE_SIMPLE_RE.search(line):
            builder.add(ZoneKind.PROTECTED, pos, line_end, "ignore_block")
            builder.next_block()
            pos = line_end
            continue

        is_heading = bool(_MD_HEADING_RE.match(line))
        if _MD_BLOCK_START_RE.match(line):
            builder.next_block()

        _scan_inline_markdown(text, pos, line_end, builder, reason="prose")
        if is_heading:
            builder.next_block()
        pos = line_end


def _consume_fenced_code(text: str, start: int, fence: str, *, callout: bool) -> int:
    n = len(text)
    fence_char = fence[0]
    fence_len = len(fence)
    pos = _line_end(text, start)
    close_re = re.compile(rf"^[ \t]{{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$")

    while pos < n:
        end = _line_end(text, pos)
        raw_line = text[pos:end]
        check_line = raw_line
        if callout:
            m = _CALLOUT_PREFIX_RE.match(raw_line)
            if not m:
                return pos
            check_line = raw_line[m.end() :]
        if close_re.match(check_line.rstrip("\r\n")):
            return end
        pos = end
    return n


def _consume_md_display_math(text: str, start: int, opener: str, *, callout: bool) -> int | None:
    closer = "$$" if opener == "$$" else "\\]"
    n = len(text)
    first_line_end = _line_end(text, start)
    open_idx = text.find(opener, start, first_line_end)
    if open_idx == -1:
        return None
    same_line_end = _find_closing_delimiter(text, open_idx + len(opener), closer, first_line_end)
    if same_line_end is not None:
        return same_line_end

    pos = first_line_end
    while pos < n:
        end = _line_end(text, pos)
        if callout and not _PLAIN_QUOTE_RE.match(text[pos:end]):
            return None
        found = _find_closing_delimiter(text, pos, closer, end)
        if found is not None:
            return found
        pos = end
    return None


def _consume_plain_md_blockquote(text: str, start: int) -> int:
    n = len(text)
    pos = start
    while pos < n:
        end = _line_end(text, pos)
        line = text[pos:end]
        if not _PLAIN_QUOTE_RE.match(line) or _CALLOUT_HEADER_RE.match(line):
            break
        pos = end
    return pos


def _consume_callout_ignore_block(text: str, start: int, body_start: int) -> int | None:
    """Handle `<!-- style:ignore... -->` directives inside an Obsidian callout."""
    n = len(text)
    line_end = _line_end(text, start)
    if _IGNORE_NEXT_LINE_RE.match(text, body_start, line_end):
        if line_end < n and _PLAIN_QUOTE_RE.match(text[line_end : _line_end(text, line_end)]):
            return _line_end(text, line_end)
        return line_end
    if _IGNORE_START_RE.match(text, body_start, line_end) or _IGNORE_SIMPLE_RE.match(
        text, body_start, line_end
    ):
        pos = line_end
        while pos < n:
            end = _line_end(text, pos)
            line = text[pos:end]
            if not _PLAIN_QUOTE_RE.match(line):
                return pos
            if _IGNORE_END_RE.search(line):
                return end
            pos = end
        return n
    return None


def _consume_obsidian_callout(text: str, start: int, builder: _RegionBuilder) -> int:
    n = len(text)
    pos = start

    header_end = _line_end(text, pos)
    header_m = _CALLOUT_HEADER_RE.match(text[pos:header_end])
    assert header_m is not None
    prefix_end = pos + header_m.end()
    builder.next_block()
    builder.add(
        ZoneKind.PROTECTED, pos, prefix_end, "md_callout_marker",
        in_callout=True, callout_prefix="> ",
    )
    if prefix_end < header_end:
        _scan_inline_markdown(
            text, prefix_end, header_end, builder,
            reason="callout_prose", in_callout=True, callout_prefix="> ",
        )
    builder.next_block()
    pos = header_end
    prev_was_break = True

    while pos < n:
        end = _line_end(text, pos)
        line = text[pos:end]
        if not _PLAIN_QUOTE_RE.match(line) or _CALLOUT_HEADER_RE.match(line):
            break

        if _NESTED_QUOTE_RE.match(line):
            builder.add(ZoneKind.PROTECTED, pos, end, "md_blockquote")
            builder.next_block()
            prev_was_break = True
            pos = end
            continue

        prefix_m = _CALLOUT_PREFIX_RE.match(line)
        assert prefix_m is not None
        callout_pfx = prefix_m.group(1)
        body_start = pos + prefix_m.end()
        body_line = text[body_start:end]
        body_stripped = body_line.strip()

        if not body_stripped:
            builder.add(
                ZoneKind.PROTECTED, pos, end, "md_callout_marker",
                in_callout=True, callout_prefix=callout_pfx,
            )
            builder.next_block()
            prev_was_break = True
            pos = end
            continue

        # Standalone decorative `> ---` divider inside callout (never a Setext underline)
        if prev_was_break and _MD_CALLOUT_HR_RE.match(body_line.rstrip("\r\n")):
            builder.add(
                ZoneKind.PROSE, pos, end, "md_callout_hr",
                in_callout=True, callout_prefix=callout_pfx,
            )
            builder.next_block()
            prev_was_break = True
            pos = end
            continue

        # Ignore directive inside callout
        if body_stripped.startswith("<!--"):
            lws = len(body_line) - len(body_line.lstrip(" \t"))
            ign_end = _consume_callout_ignore_block(text, pos, body_start + lws)
            if ign_end is not None:
                builder.add(
                    ZoneKind.PROTECTED, pos, ign_end, "ignore_block",
                    in_callout=True, callout_prefix=callout_pfx,
                )
                builder.next_block()
                prev_was_break = True
                pos = ign_end
                continue

        # Fenced code block inside callout
        fence_m = _FENCE_OPEN_RE.match(body_line)
        if fence_m:
            fence_end = _consume_fenced_code(text, pos, fence_m.group(1), callout=True)
            builder.add(
                ZoneKind.PROTECTED, pos, fence_end, "fenced_code",
                in_callout=True, callout_prefix=callout_pfx,
            )
            builder.next_block()
            prev_was_break = True
            pos = fence_end
            continue

        # Display math inside callout (`> $$...`, `> \[...`, or `> \begin{align*}...`)
        if body_stripped.startswith("$$") or body_stripped.startswith("\\["):
            opener = "$$" if body_stripped.startswith("$$") else "\\["
            reason = "md_display_dollar" if opener == "$$" else "md_display_bracket"
            math_end = _consume_md_display_math(text, body_start, opener, callout=True)
            if math_end is not None:
                builder.add(
                    ZoneKind.PROTECTED, pos, body_start, "md_callout_marker",
                    in_callout=True, callout_prefix=callout_pfx,
                )
                builder.add(
                    ZoneKind.MATH, body_start, math_end, reason,
                    in_callout=True, callout_prefix=callout_pfx,
                )
                tail_end = _line_end(text, math_end) if math_end < n and text[math_end - 1] != "\n" else math_end
                if tail_end > math_end:
                    _scan_inline_markdown(
                        text, math_end, tail_end, builder,
                        reason="callout_prose", in_callout=True, callout_prefix=callout_pfx,
                    )
                prev_was_break = True
                pos = tail_end
                continue

        if body_stripped.startswith("\\begin{"):
            lws = len(body_line) - len(body_line.lstrip(" \t"))
            env_end = _match_latex_math_env(text, body_start + lws, n)
            if env_end is not None:
                builder.add(
                    ZoneKind.PROTECTED, pos, body_start, "md_callout_marker",
                    in_callout=True, callout_prefix=callout_pfx,
                )
                if lws > 0:
                    builder.add(
                        ZoneKind.PROSE, body_start, body_start + lws, "callout_prose",
                        in_callout=True, callout_prefix=callout_pfx,
                    )
                builder.add(
                    ZoneKind.MATH, body_start + lws, env_end, "latex_math_env",
                    in_callout=True, callout_prefix=callout_pfx,
                )
                tail_end = _line_end(text, env_end) if env_end < n and text[env_end - 1] != "\n" else env_end
                if tail_end > env_end:
                    builder.add(
                        ZoneKind.PROSE, env_end, tail_end, "callout_prose",
                        in_callout=True, callout_prefix=callout_pfx,
                    )
                builder.next_block()
                prev_was_break = True
                pos = tail_end
                continue

        # Mid-line ignore inside callout
        if _IGNORE_SIMPLE_RE.search(body_line):
            builder.add(
                ZoneKind.PROTECTED, pos, end, "ignore_block",
                in_callout=True, callout_prefix=callout_pfx,
            )
            builder.next_block()
            prev_was_break = True
            pos = end
            continue

        builder.add(
            ZoneKind.PROTECTED, pos, body_start, "md_callout_marker",
            in_callout=True, callout_prefix=callout_pfx,
        )
        is_heading = bool(_MD_HEADING_RE.match(body_line))
        if _MD_BLOCK_START_RE.match(body_line):
            builder.next_block()
        _scan_inline_markdown(
            text, body_start, end, builder,
            reason="callout_prose", in_callout=True, callout_prefix=callout_pfx,
        )
        if is_heading:
            builder.next_block()
        prev_was_break = is_heading
        pos = end

    builder.next_block()
    return pos


def _scan_inline_markdown(
    text: str,
    start: int,
    end: int,
    builder: _RegionBuilder,
    *,
    reason: str,
    in_callout: bool = False,
    callout_prefix: str = "",
) -> None:
    pos = start
    prose_start = start

    def flush_prose(up_to: int) -> None:
        nonlocal prose_start
        if up_to > prose_start:
            builder.add(
                ZoneKind.PROSE, prose_start, up_to, reason,
                in_callout=in_callout, callout_prefix=callout_prefix,
            )
        prose_start = up_to

    while pos < end:
        ch = text[pos]

        # 1. Inline code span (`...` or ``...``)
        if ch == "`" and not _is_escaped(text, pos):
            tick_end = pos
            while tick_end < end and text[tick_end] == "`":
                tick_end += 1
            ticks = text[pos:tick_end]
            close_idx = text.find(ticks, tick_end, end)
            while close_idx != -1:
                after = close_idx + len(ticks)
                if (close_idx == tick_end or text[close_idx - 1] != "`") and (
                    after >= end or text[after] != "`"
                ):
                    break
                close_idx = text.find(ticks, close_idx + 1, end)
            if close_idx != -1:
                span_end = close_idx + len(ticks)
                flush_prose(pos)
                builder.add(
                    ZoneKind.PROTECTED, pos, span_end, "inline_code",
                    in_callout=in_callout, callout_prefix=callout_prefix,
                )
                pos = span_end
                prose_start = pos
                continue

        # 2. Inline math (`$$...$$`, `$...$`, `\(...\)`, `\[...\]`)
        math_hit = _try_match_inline_math(text, pos, end, prefix="md_")
        if math_hit is not None:
            m_end, m_reason = math_hit
            flush_prose(pos)
            builder.add(
                ZoneKind.MATH, pos, m_end, m_reason,
                in_callout=in_callout, callout_prefix=callout_prefix,
            )
            pos = m_end
            prose_start = pos
            continue

        # 3. Obsidian embeds `![[...]]` and wiki-links `[[target]]` / `[[target|alias]]`
        if ch == "!" and text.startswith("![[", pos):
            emb = _WIKI_EMBED_RE.match(text, pos, end)
            if emb:
                flush_prose(pos)
                builder.add(
                    ZoneKind.PROTECTED, pos, emb.end(), "wiki_link_target",
                    in_callout=in_callout, callout_prefix=callout_prefix,
                )
                pos = emb.end()
                prose_start = pos
                continue

        if ch == "[" and text.startswith("[[", pos):
            wl = _WIKI_LINK_RE.match(text, pos, end)
            if wl:
                flush_prose(pos)
                if wl.group(2) is None:
                    builder.add(
                        ZoneKind.PROTECTED, pos, wl.end(), "wiki_link_target",
                        in_callout=in_callout, callout_prefix=callout_prefix,
                    )
                else:
                    builder.add(
                        ZoneKind.PROTECTED, pos, wl.start(2), "wiki_link_target",
                        in_callout=in_callout, callout_prefix=callout_prefix,
                    )
                    builder.add(
                        ZoneKind.PROSE, wl.start(2), wl.end(2), reason,
                        in_callout=in_callout, callout_prefix=callout_prefix,
                    )
                    builder.add(
                        ZoneKind.PROTECTED, wl.end(2), wl.end(), "wiki_link_target",
                        in_callout=in_callout, callout_prefix=callout_prefix,
                    )
                pos = wl.end()
                prose_start = pos
                continue

        # 4. Markdown links & images `[label](url)` / `![alt](url)`
        if (ch == "[" or (ch == "!" and pos + 1 < end and text[pos + 1] == "[")) and not _is_escaped(text, pos):
            ml = _MD_IMAGE_LINK_RE.match(text, pos, end)
            if ml:
                flush_prose(pos)
                builder.add(
                    ZoneKind.PROTECTED, ml.start(1), ml.end(1), "url",
                    in_callout=in_callout, callout_prefix=callout_prefix,
                )
                if ml.end(2) > ml.start(2):
                    _scan_inline_markdown(
                        text, ml.start(2), ml.end(2), builder,
                        reason=reason, in_callout=in_callout, callout_prefix=callout_prefix,
                    )
                builder.add(
                    ZoneKind.PROTECTED, ml.start(3), ml.end(3), "url",
                    in_callout=in_callout, callout_prefix=callout_prefix,
                )
                pos = ml.end()
                prose_start = pos
                continue

        # 5. HTML comments, autolinks, protected/math HTML elements, and generic tags
        if ch == "<":
            if text.startswith("<!--", pos):
                ign = _find_ignore_directive_end(text, pos, end)
                if ign is not None:
                    ign_end, ign_reason = ign
                    flush_prose(pos)
                    builder.add(
                        ZoneKind.PROTECTED, pos, ign_end, ign_reason,
                        in_callout=in_callout, callout_prefix=callout_prefix,
                    )
                    pos = ign_end
                    prose_start = pos
                    continue
                cm = _HTML_COMMENT_RE.match(text, pos, end)
                if cm:
                    flush_prose(pos)
                    builder.add(
                        ZoneKind.PROSE, pos, cm.end(), "html_comment",
                        in_callout=in_callout, callout_prefix=callout_prefix,
                    )
                    pos = cm.end()
                    prose_start = pos
                    continue

            al = _AUTOLINK_RE.match(text, pos, end)
            if al:
                flush_prose(pos)
                builder.add(
                    ZoneKind.PROTECTED, pos, al.end(), "url",
                    in_callout=in_callout, callout_prefix=callout_prefix,
                )
                pos = al.end()
                prose_start = pos
                continue

            flush_prose(pos)
            html_res = _try_scan_html_special_element(
                text, pos, end, builder, in_callout=in_callout, callout_prefix=callout_prefix
            )
            if html_res is not None:
                pos = html_res[0]
                prose_start = pos
                continue

            any_tag = _HTML_ANY_TAG_RE.match(text, pos, end)
            if any_tag:
                builder.add(
                    ZoneKind.PROTECTED, pos, any_tag.end(), "html_tag",
                    in_callout=in_callout, callout_prefix=callout_prefix,
                )
                pos = any_tag.end()
                prose_start = pos
                continue

        # 6. Bare URLs
        url_end = _try_match_bare_url(text, pos, end)
        if url_end is not None:
            flush_prose(pos)
            builder.add(
                ZoneKind.PROTECTED, pos, url_end, "url",
                in_callout=in_callout, callout_prefix=callout_prefix,
            )
            pos = url_end
            prose_start = pos
            continue

        pos += 1

    flush_prose(end)


# ---------------------------------------------------------------------------
# HTML Scanner (Full Study Shell <main> scoping + Content Fragments)
# ---------------------------------------------------------------------------


def _find_main_bounds(text: str) -> tuple[int, int] | None:
    """Locate real `<main>...</main>` inner bounds while skipping comments, script, and style."""
    n = len(text)
    pos = 0
    while pos < n:
        lt = text.find("<", pos)
        if lt == -1:
            return None
        if text.startswith("<!--", lt):
            cm = _HTML_COMMENT_RE.match(text, lt)
            pos = cm.end() if cm else n
            continue
        open_m = _HTML_TAG_OPEN_RE.match(text, lt)
        if open_m:
            tag_name = open_m.group(1)
            tag_lower = tag_name.lower()
            self_closing = bool(open_m.group(3))
            if tag_lower in ("script", "style"):
                pos = open_m.end() if self_closing else _find_matching_html_element(text, tag_name, open_m.end())
                continue
            if tag_lower == "main" and not self_closing:
                end_pos = _find_matching_html_element(text, tag_name, open_m.end())
                inner_end = _html_inner_end(text, open_m.end(), end_pos, tag_name)
                return open_m.end(), inner_end
            pos = open_m.end()
            continue
        pos = lt + 1
    return None


def _scan_html(text: str, builder: _RegionBuilder) -> bool:
    bounds = _find_main_bounds(text)
    if bounds is not None:
        inner_start, inner_end = bounds
        builder.add(ZoneKind.PROTECTED, 0, inner_start, "outside_main")
        builder.next_block()
        _scan_html_range(text, inner_start, inner_end, builder)
        builder.next_block()
        builder.add(ZoneKind.PROTECTED, inner_end, len(text), "outside_main")
        return True

    _scan_html_range(text, 0, len(text), builder)
    return False


def _scan_html_range(text: str, start: int, end: int, builder: _RegionBuilder) -> None:
    pos = start
    text_start = start

    def flush_text(up_to: int) -> None:
        nonlocal text_start
        if up_to > text_start:
            _scan_plain_text_range(
                text, text_start, up_to, builder,
                reason="html_prose", math_prefix="html_", split_paragraphs=False,
            )
        text_start = up_to

    while pos < end:
        lt = text.find("<", pos, end)
        if lt == -1:
            break

        if text.startswith("<!--", lt):
            ign = _find_ignore_directive_end(text, lt, end)
            if ign is not None:
                ign_end, ign_reason = ign
                flush_text(lt)
                builder.add(ZoneKind.PROTECTED, lt, ign_end, ign_reason)
                pos = ign_end
                text_start = pos
                continue
            cm = _HTML_COMMENT_RE.match(text, lt, end)
            if cm:
                flush_text(lt)
                builder.add(ZoneKind.PROSE, lt, cm.end(), "html_comment")
                pos = cm.end()
                text_start = pos
                continue

        flush_text(lt)
        special = _try_scan_html_special_element(text, lt, end, builder)
        if special is not None:
            elem_end, tag_lower = special
            if tag_lower in _BLOCK_HTML_TAGS:
                builder.next_block()
            pos = elem_end
            text_start = pos
            continue

        open_m = _HTML_TAG_OPEN_RE.match(text, lt, end)
        if open_m:
            tag_lower = open_m.group(1).lower()
            if tag_lower in _BLOCK_HTML_TAGS:
                builder.next_block()
            builder.add(ZoneKind.PROTECTED, lt, open_m.end(), "html_tag")
            pos = open_m.end()
            text_start = pos
            continue

        any_tag = _HTML_ANY_TAG_RE.match(text, lt, end)
        if any_tag:
            builder.add(ZoneKind.PROTECTED, lt, any_tag.end(), "html_tag")
            close_name_m = re.match(r"</([A-Za-z][A-Za-z0-9:-]*)", any_tag.group(0))
            if close_name_m and close_name_m.group(1).lower() in _BLOCK_HTML_TAGS:
                builder.next_block()
            pos = any_tag.end()
            text_start = pos
            continue

        pos = lt + 1

    flush_text(end)


def _scan_plain_text_range(
    text: str,
    start: int,
    end: int,
    builder: _RegionBuilder,
    *,
    reason: str,
    math_prefix: str,
    split_paragraphs: bool,
) -> None:
    pos = start
    prose_start = start

    def flush_prose(up_to: int) -> None:
        nonlocal prose_start
        if up_to > prose_start:
            builder.add(ZoneKind.PROSE, prose_start, up_to, reason)
        prose_start = up_to

    while pos < end:
        ch = text[pos]

        if split_paragraphs and ch == "\n":
            m_blank = re.match(r"\n[ \t]*\r?\n+", text[pos:end])
            if m_blank:
                flush_prose(pos + m_blank.end())
                builder.next_block()
                pos += m_blank.end()
                prose_start = pos
                continue

        if ch == "<" and text.startswith("<!--", pos):
            ign = _find_ignore_directive_end(text, pos, end)
            if ign is not None:
                ign_end, ign_reason = ign
                flush_prose(pos)
                builder.add(ZoneKind.PROTECTED, pos, ign_end, ign_reason)
                pos = ign_end
                prose_start = pos
                continue

        math_hit = _try_match_inline_math(text, pos, end, prefix=math_prefix)
        if math_hit is not None:
            m_end, m_reason = math_hit
            flush_prose(pos)
            builder.add(ZoneKind.MATH, pos, m_end, m_reason)
            pos = m_end
            prose_start = pos
            continue

        url_end = _try_match_bare_url(text, pos, end)
        if url_end is not None:
            flush_prose(pos)
            builder.add(ZoneKind.PROTECTED, pos, url_end, "url")
            pos = url_end
            prose_start = pos
            continue

        pos += 1

    flush_prose(end)


# ---------------------------------------------------------------------------
# LaTeX Scanner
# ---------------------------------------------------------------------------


def _consume_balanced_group(
    text: str, start: int, open_ch: str, close_ch: str, limit: int
) -> int | None:
    if start >= limit or text[start] != open_ch:
        return None
    depth = 1
    pos = start + 1
    while pos < limit and depth > 0:
        ch = text[pos]
        if ch == "\\" and pos + 1 < limit:
            pos += 2
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
        pos += 1
    return pos if depth == 0 else limit


def _scan_latex(text: str, builder: _RegionBuilder) -> None:
    n = len(text)
    body_start = 0
    body_end = n

    begin_m = _TEX_BEGIN_DOC_RE.search(text)
    if begin_m:
        pre_end = begin_m.end()
        if pre_end < n and text[pre_end] == "\n":
            pre_end += 1
        builder.add(ZoneKind.PROTECTED, 0, pre_end, "latex_preamble")
        builder.next_block()
        body_start = pre_end

    end_m = _TEX_END_DOC_RE.search(text, body_start)
    if end_m:
        body_end = end_m.start()

    _scan_latex_body(text, body_start, body_end, builder)

    if body_end < n:
        builder.next_block()
        builder.add(ZoneKind.PROTECTED, body_end, n, "latex_postamble")


def _scan_latex_body(text: str, start: int, end: int, builder: _RegionBuilder) -> None:
    pos = start
    prose_start = start

    def flush_prose(up_to: int) -> None:
        nonlocal prose_start
        if up_to > prose_start:
            builder.add(ZoneKind.PROSE, prose_start, up_to, "latex_prose")
        prose_start = up_to

    while pos < end:
        ch = text[pos]

        if ch == "\n":
            m_blank = re.match(r"\n[ \t]*\r?\n+", text[pos:end])
            if m_blank:
                flush_prose(pos + m_blank.end())
                builder.next_block()
                pos += m_blank.end()
                prose_start = pos
                continue

        if ch == "%" and not _is_escaped(text, pos):
            m_ign = _TEX_IGNORE_START_RE.match(text, pos, end)
            if m_ign:
                m_end = _TEX_IGNORE_END_RE.search(text, m_ign.end(), end)
                ign_end = m_end.end() if m_end else end
                if ign_end < end and text[ign_end] == "\n":
                    ign_end += 1
                flush_prose(pos)
                builder.add(ZoneKind.PROTECTED, pos, ign_end, "ignore_block")
                builder.next_block()
                pos = ign_end
                prose_start = pos
                continue

            m_next = _TEX_IGNORE_NEXT_RE.match(text, pos, end)
            if m_next:
                nl = text.find("\n", m_next.end(), end)
                ign_end = end if nl == -1 else min(_line_end(text, nl + 1), end)
                flush_prose(pos)
                builder.add(ZoneKind.PROTECTED, pos, ign_end, "ignore_block")
                builder.next_block()
                pos = ign_end
                prose_start = pos
                continue

            nl = text.find("\n", pos, end)
            comment_end = nl if nl != -1 else end
            flush_prose(pos)
            builder.add(ZoneKind.PROTECTED, pos, comment_end, "latex_comment")
            pos = comment_end
            prose_start = pos
            continue

        # Math delimiters (`$$...$$`, `$...$`, `\(...\)`, `\[...\]`)
        math_hit = _try_match_inline_math(text, pos, end, prefix="latex_")
        if math_hit is not None:
            m_end, m_reason = math_hit
            flush_prose(pos)
            builder.add(ZoneKind.MATH, pos, m_end, m_reason)
            pos = m_end
            prose_start = pos
            continue

        if ch == "\\":
            env_m = _TEX_ENV_OPEN_RE.match(text, pos, end)
            if env_m:
                env_name = env_m.group(1).strip()
                if (
                    env_name in _TEX_MATH_ENVS
                    or env_name in _TEX_VERBATIM_ENVS
                    or env_name in _TEX_QUOTE_ENVS
                ):
                    close_token = f"\\end{{{env_name}}}"
                    close_idx = text.find(close_token, env_m.end(), end)
                    env_end = close_idx + len(close_token) if close_idx != -1 else end
                    flush_prose(pos)
                    if env_name in _TEX_MATH_ENVS:
                        builder.add(ZoneKind.MATH, pos, env_end, "latex_math_env")
                    elif env_name in _TEX_VERBATIM_ENVS:
                        builder.add(ZoneKind.PROTECTED, pos, env_end, "latex_verbatim")
                    else:
                        builder.add(ZoneKind.PROTECTED, pos, env_end, "latex_quote")
                    builder.next_block()
                    pos = env_end
                    prose_start = pos
                    continue
                flush_prose(pos)
                builder.next_block()
                builder.add(ZoneKind.PROTECTED, pos, env_m.end(), "latex_command")
                pos = env_m.end()
                prose_start = pos
                continue

            end_env_m = _TEX_ENV_CLOSE_RE.match(text, pos, end)
            if end_env_m:
                flush_prose(pos)
                builder.add(ZoneKind.PROTECTED, pos, end_env_m.end(), "latex_command")
                builder.next_block()
                pos = end_env_m.end()
                prose_start = pos
                continue

            cmd_m = _TEX_CMD_RE.match(text, pos, end)
            if cmd_m:
                cmd_name = cmd_m.group(1)
                if cmd_name in ("verb", "lstinline"):
                    delim_pos = cmd_m.end()
                    if delim_pos < end and text[delim_pos] not in ("\n", " ", "\t"):
                        delim = text[delim_pos]
                        close_idx = text.find(delim, delim_pos + 1, end)
                        verb_end = close_idx + 1 if close_idx != -1 else end
                        flush_prose(pos)
                        builder.add(ZoneKind.PROTECTED, pos, verb_end, "latex_verbatim")
                        pos = verb_end
                        prose_start = pos
                        continue

                if cmd_name in _TEX_PROTECTED_ARG_CMDS:
                    cursor = cmd_m.end()
                    while cursor < end and text[cursor] in " \t":
                        cursor += 1
                    if cursor < end and text[cursor] == "[":
                        opt_end = _consume_balanced_group(text, cursor, "[", "]", end)
                        if opt_end is not None:
                            cursor = opt_end
                    while cursor < end and text[cursor] in " \t":
                        cursor += 1
                    arg_end = _consume_balanced_group(text, cursor, "{", "}", end)
                    span_end = arg_end if arg_end is not None else cmd_m.end()
                    flush_prose(pos)
                    builder.add(
                        ZoneKind.PROTECTED, pos, span_end, _TEX_PROTECTED_ARG_CMDS[cmd_name]
                    )
                    pos = span_end
                    prose_start = pos
                    continue

                flush_prose(pos)
                if cmd_name in _TEX_BLOCK_CMDS:
                    builder.next_block()
                builder.add(ZoneKind.PROTECTED, pos, cmd_m.end(), "latex_command")
                pos = cmd_m.end()
                prose_start = pos
                continue

            if pos + 1 < end:
                pos += 2
                continue

        if ch in ("{", "}"):
            flush_prose(pos)
            builder.add(ZoneKind.PROTECTED, pos, pos + 1, "latex_command")
            pos += 1
            prose_start = pos
            continue

        url_end = _try_match_bare_url(text, pos, end)
        if url_end is not None:
            flush_prose(pos)
            builder.add(ZoneKind.PROTECTED, pos, url_end, "url")
            pos = url_end
            prose_start = pos
            continue

        pos += 1

    flush_prose(end)


# ---------------------------------------------------------------------------
# Scanner-Level Structural Prose Hints (ADR-0001 single-scanner zone boundary)
# ---------------------------------------------------------------------------


@dataclass
class _HtmlItemState:
    line: int
    block: int
    first_seen: bool = False
    in_bold: bool = False
    bold_done: bool = False
    has_trailing: bool = False
    parts: list[str] | None = None

    def __post_init__(self) -> None:
        if self.parts is None:
            self.parts = []


@dataclass
class _HtmlItalicState:
    line: int
    block: int
    parts: list[str] | None = None

    def __post_init__(self) -> None:
        if self.parts is None:
            self.parts = []


@dataclass
class _TexItemState:
    line: int
    block: int
    first_seen: bool = False
    await_bold_brace: bool = False
    bold_depth: int = 0
    bold_done: bool = False
    has_trailing: bool = False
    parts: list[str] | None = None

    def __post_init__(self) -> None:
        if self.parts is None:
            self.parts = []


def _classify_non_prose_gap(kind: ZoneKind, reason: str, text: str) -> GapKind:
    if reason == "md_callout_marker":
        return "none"
    if reason == "html_tag":
        tags = list(_HTML_TAG_TOKEN_RE.finditer(text))
        if tags and all(_INLINE_HTML_TAG_RE.match(m.group(0)) for m in tags):
            return "none"
        return "space"
    if reason == "latex_command":
        tokens = [m.group(0) for m in _TEX_TOKEN_RE.finditer(text)]
        if tokens and all(
            tok in ("{", "}") or _TEX_INLINE_CMD_RE.match(tok) for tok in tokens
        ):
            return "none"
        return "zone"
    if kind is ZoneKind.MATH or kind is ZoneKind.PROTECTED:
        return "zone"
    return "space"


def _extract_prose_hints(
    regions: tuple[Region, ...],
    *,
    doc_format: Format,
) -> ProseHints:
    has_math = any(r.kind is ZoneKind.MATH for r in regions)
    if doc_format == "html":
        bullets, italics = _extract_html_hints(regions)
        return ProseHints(has_math=has_math, bullets=bullets, italic_spans=italics)
    if doc_format == "tex":
        bullets, italics = _extract_tex_hints(regions)
        return ProseHints(has_math=has_math, bullets=bullets, italic_spans=italics)
    return ProseHints(has_math=has_math)


def _extract_html_hints(
    regions: tuple[Region, ...],
) -> tuple[tuple[BulletHint, ...], tuple[ItalicHint, ...]]:
    bullets: list[BulletHint] = []
    italics: list[ItalicHint] = []
    li_stack: list[_HtmlItemState] = []
    em_stack: list[_HtmlItalicState] = []

    for region in regions:
        if region.reason == "html_tag":
            for tm in _HTML_TAG_TOKEN_RE.finditer(region.text):
                closing = bool(tm.group(1))
                tag = tm.group(2).lower()
                self_closing = bool(tm.group(3))
                if self_closing:
                    continue
                tag_line = region.line + region.text.count("\n", 0, tm.start())
                if tag == "li":
                    if not closing:
                        li_stack.append(_HtmlItemState(line=tag_line, block=region.block))
                    elif li_stack:
                        item = li_stack.pop()
                        assert item.parts is not None
                        excerpt = " ".join("".join(item.parts).split())[:60]
                        bullets.append(
                            BulletHint(
                                line=item.line,
                                block=item.block,
                                is_bold_leadin=item.bold_done and item.has_trailing,
                                excerpt=excerpt,
                            )
                        )
                elif tag in ("strong", "b") and li_stack:
                    top_li = li_stack[-1]
                    if not closing and not top_li.first_seen:
                        top_li.first_seen = True
                        top_li.in_bold = True
                    elif closing and top_li.in_bold:
                        top_li.in_bold = False
                        top_li.bold_done = True
                elif tag in ("em", "i"):
                    if not closing:
                        em_stack.append(_HtmlItalicState(line=tag_line, block=region.block))
                    elif em_stack:
                        em = em_stack.pop()
                        assert em.parts is not None
                        inner = " ".join("".join(em.parts).split())
                        wc = len(_HINT_WORD_RE.findall(inner))
                        if wc > 0:
                            italics.append(
                                ItalicHint(
                                    line=em.line,
                                    block=em.block,
                                    excerpt=inner,
                                    word_count=wc,
                                )
                            )
            continue

        is_prose = region.kind is ZoneKind.PROSE and region.reason not in (
            "html_comment",
            "md_callout_hr",
        )
        if li_stack:
            top_li = li_stack[-1]
            if is_prose and region.text.strip():
                assert top_li.parts is not None
                if top_li.in_bold:
                    top_li.parts.append(region.text)
                elif top_li.bold_done:
                    top_li.has_trailing = True
                    top_li.parts.append(region.text)
                else:
                    top_li.first_seen = True
            elif top_li.bold_done and region.kind is ZoneKind.MATH:
                top_li.has_trailing = True

        if em_stack and is_prose:
            top_em = em_stack[-1]
            assert top_em.parts is not None
            top_em.parts.append(region.text)

    return tuple(bullets), tuple(italics)


def _extract_tex_hints(
    regions: tuple[Region, ...],
) -> tuple[tuple[BulletHint, ...], tuple[ItalicHint, ...]]:
    bullets: list[BulletHint] = []
    italics: list[ItalicHint] = []
    item: _TexItemState | None = None
    em_await_brace = False
    em_depth = 0
    em_line = 1
    em_block = 1
    em_parts: list[str] = []

    def flush_item() -> None:
        nonlocal item
        if item is None:
            return
        assert item.parts is not None
        excerpt = " ".join("".join(item.parts).split())[:60]
        bullets.append(
            BulletHint(
                line=item.line,
                block=item.block,
                is_bold_leadin=item.bold_done and item.has_trailing,
                excerpt=excerpt,
            )
        )
        item = None

    for region in regions:
        if region.reason == "latex_command":
            for tm in _TEX_TOKEN_RE.finditer(region.text):
                cmd = tm.group(0)
                tok_line = region.line + region.text.count("\n", 0, tm.start())
                if cmd == "\\item":
                    flush_item()
                    item = _TexItemState(line=tok_line, block=region.block)
                    continue
                if cmd in ("\\end{itemize}", "\\end{enumerate}", "\\end{description}"):
                    flush_item()
                    continue
                if cmd in ("\\emph", "\\textit") and em_depth == 0:
                    em_await_brace = True
                    em_line = tok_line
                    em_block = region.block
                    em_parts = []
                    continue
                if cmd == "\\textbf" and item is not None and not item.first_seen:
                    item.first_seen = True
                    item.await_bold_brace = True
                    continue
                if cmd == "{":
                    if em_await_brace:
                        em_await_brace = False
                        em_depth = 1
                    elif em_depth > 0:
                        em_depth += 1
                    if item is not None:
                        if item.await_bold_brace:
                            item.await_bold_brace = False
                            item.bold_depth = 1
                        elif item.bold_depth > 0:
                            item.bold_depth += 1
                    continue
                if cmd == "}":
                    if em_depth > 0:
                        em_depth -= 1
                        if em_depth == 0:
                            inner = " ".join("".join(em_parts).split())
                            wc = len(_HINT_WORD_RE.findall(inner))
                            if wc > 0:
                                italics.append(
                                    ItalicHint(
                                        line=em_line,
                                        block=em_block,
                                        excerpt=inner,
                                        word_count=wc,
                                    )
                                )
                    if item is not None and item.bold_depth > 0:
                        item.bold_depth -= 1
                        if item.bold_depth == 0:
                            item.bold_done = True
                    continue
            continue

        if item is not None:
            if region.kind is ZoneKind.PROSE and region.text.strip():
                assert item.parts is not None
                if item.bold_depth > 0:
                    item.parts.append(region.text)
                elif item.bold_done:
                    item.has_trailing = True
                    item.parts.append(region.text)
                else:
                    item.first_seen = True
            elif item.bold_done and region.kind is ZoneKind.MATH:
                item.has_trailing = True

        if em_depth > 0 and region.kind is ZoneKind.PROSE:
            em_parts.append(region.text)

    flush_item()
    return tuple(bullets), tuple(italics)
