"""Advisory Prose Lint and Persian First-Mention Gloss coverage stage (Ticket 04)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import re

from clean_prose.types import (
    DEFAULT_LINT_CONFIG,
    DEFAULT_PROSE_HINTS,
    BlockLang,
    Diagnostic,
    Format,
    GlossSummary,
    LangMode,
    LintConfig,
    ProseHints,
    Region,
)

# Neutral non-word sentinel separating Prose Regions that flank a Protected Zone
# or Math Span so cross-gap patterns never merge adjacent words or read protected text.
_ZONE_GAP_SENTINEL = " \u25cc "

# Curated high-signal English AI lexical clichés.
_EN_CLICHE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("in the realm of", re.compile(r"\bin\s+the\s+realm\s+of\b", re.IGNORECASE)),
    ("rich tapestry", re.compile(r"\brich\s+tapestry\b", re.IGNORECASE)),
    ("at the forefront", re.compile(r"\bat\s+the\s+forefront\b", re.IGNORECASE)),
    ("paradigm shift", re.compile(r"\bparadigm\s+shift\b", re.IGNORECASE)),
    ("a testament to", re.compile(r"\ba\s+testament\s+to\b", re.IGNORECASE)),
    ("delve", re.compile(r"\bdelv(?:e|es|ed|ing)\b", re.IGNORECASE)),
    ("underscore", re.compile(r"\bunderscor(?:e|es|ed|ing)\b", re.IGNORECASE)),
    ("tapestry", re.compile(r"\btapestr(?:y|ies)\b", re.IGNORECASE)),
    ("showcase", re.compile(r"\bshowcas(?:e|es|ed|ing)\b", re.IGNORECASE)),
    ("pivotal", re.compile(r"\bpivotal\b", re.IGNORECASE)),
    ("meticulous", re.compile(r"\bmeticulous(?:ly)?\b", re.IGNORECASE)),
    ("commendable", re.compile(r"\bcommendable\b", re.IGNORECASE)),
    ("intricate", re.compile(r"\bintricate(?:ly)?\b", re.IGNORECASE)),
    ("realm", re.compile(r"\brealms?\b", re.IGNORECASE)),
    ("multifaceted", re.compile(r"\bmultifaceted\b", re.IGNORECASE)),
    ("ever-evolving", re.compile(r"\bever-evolving\b", re.IGNORECASE)),
    ("game-changer", re.compile(r"\bgame-chang(?:er|ing)\b", re.IGNORECASE)),
    ("unleash", re.compile(r"\bunleash(?:es|ed|ing)?\b", re.IGNORECASE)),
    ("embark", re.compile(r"\bembark(?:s|ed|ing)?\s+on\b", re.IGNORECASE)),
    ("foster", re.compile(r"\bfoster(?:s|ed|ing)?\b", re.IGNORECASE)),
    ("seamless", re.compile(r"\bseamless(?:ly)?\b", re.IGNORECASE)),
    ("groundbreaking", re.compile(r"\bgroundbreaking\b", re.IGNORECASE)),
    ("transformative", re.compile(r"\btransformative\b", re.IGNORECASE)),
    ("paramount", re.compile(r"\bparamount\b", re.IGNORECASE)),
    ("cornerstone", re.compile(r"\bcornerstone\b", re.IGNORECASE)),
    ("beacon", re.compile(r"\bbeacon\b", re.IGNORECASE)),
    ("bolster", re.compile(r"\bbolster(?:s|ed|ing)?\b", re.IGNORECASE)),
    ("spearhead", re.compile(r"\bspearhead(?:s|ed|ing)?\b", re.IGNORECASE)),
    ("synergy", re.compile(r"\bsynerg(?:y|ies)\b", re.IGNORECASE)),
    ("nuanced", re.compile(r"\bnuanced\b", re.IGNORECASE)),
)

# Formulaic English meta-signposting phrases and clause-initial discourse markers.
_EN_META_SIGNPOST_RE = re.compile(
    r"(?:"
    r"\b(?:it\s+is\s+(?:worth|important)\s+noting(?:\s+that)?|"
    r"in\s+this\s+section\s*,\s*we\s+will|"
    r"in\s+the\s+following\s+section|"
    r"as\s+(?:mentioned|noted|discussed)\s+(?:earlier|above)|"
    r"first\s+and\s+foremost|"
    r"last\s+but\s+not\s+least|"
    r"needless\s+to\s+say|"
    r"with\s+that\s+in\s+mind|"
    r"having\s+established\s+that|"
    r"turning\s+now\s+to|"
    r"moving\s+forward|"
    r"taken\s+together|"
    r"in\s+summary|"
    r"in\s+conclusion|"
    r"to\s+summarize|"
    r"to\s+sum\s+up|"
    r"all\s+in\s+all)\b"
    r"|"
    r"\b(?:additionally|furthermore|notably|crucially|importantly|"
    r"interestingly|remarkably|ultimately|collectively|subsequently|overall)\s*,"
    r")",
    re.IGNORECASE,
)

# Contrast-framing crutches (allowing soft line wraps within a single prose paragraph)
_EN_CONTRAST_CRUTCH_RE = re.compile(
    r"(?:"
    r"\bnot\s+(?:just|only|merely|simply)\s+[^.!?;]{1,140}?"
    r"(?:,\s*but\b|[;,]\s*it(?:['’]s|\s+is)\b|\s*[—–]\s*(?:but\b|it(?:['’]s|\s+is)\b))"
    r"|"
    r"\bit(?:['’]s|\s+is)\s+not\s+(?:(?:just|only|merely|simply|about)\s+)?[^.!?;]{1,100}?"
    r"(?:[;,—–]\s*it(?:['’]s|\s+is)\b|,\s*but\b)"
    r")",
    re.IGNORECASE,
)
_EN_RATHER_THAN_RE = re.compile(r"\brather\s+than\b", re.IGNORECASE)
_EN_POSTPOSED_NOT_RE = re.compile(
    r"\b(?P<lead>[A-Za-z0-9][A-Za-z0-9'-]*)[ \t]*,[ \t\n]+not[ \t\n]+"
    r"(?!(?:only|just|merely|simply|least|surprisingly|unexpectedly|necessarily|"
    r"all|even|yet|to\s+mention|that|because|if|when|while|unless|until|though|"
    r"although|since|so|for|as|without|everyone|everybody|everything|every|"
    r"many|much|always|often|usually)\b)"
    r"(?P<foil>[A-Za-z0-9'-]+(?:\s+[A-Za-z0-9'-]+){0,3})"
    r"(?=[ \t]*(?:[.!?;,—–)]|$))",
    re.IGNORECASE,
)
_SENTENCE_ADVERBS: frozenset[str] = frozenset(
    {
        "however",
        "therefore",
        "thus",
        "still",
        "yet",
        "instead",
        "indeed",
        "fortunately",
        "unfortunately",
        "surprisingly",
        "notably",
        "importantly",
        "clearly",
        "obviously",
        "naturally",
        "actually",
        "generally",
        "typically",
        "usually",
        "sometimes",
        "often",
        "here",
        "now",
        "first",
        "second",
        "third",
        "finally",
        "overall",
        "meanwhile",
        "otherwise",
        "consequently",
        "nevertheless",
        "nonetheless",
        "furthermore",
        "moreover",
        "additionally",
        "conversely",
        "similarly",
        "interestingly",
        "remarkably",
        "ultimately",
        "crucially",
        "essentially",
        "fundamentally",
    }
)

_EM_DASH_PATTERNS: dict[Format, re.Pattern[str]] = {
    "md": re.compile(r"\u2014"),
    "txt": re.compile(r"\u2014"),
    "html": re.compile(r"\u2014|&mdash;|&#8212;|&#[xX]2014;"),
    "tex": re.compile(r"\u2014|(?<!-)---(?!-)"),
}

# Persian agentive-passive calques (`توسط ... شدن` / `گردیدن`, including ZWNJ perfects & `بشود`)
_FA_WORD_L = r"(?<![\u0621-\u06FF\u200C])"
_FA_WORD_R = r"(?![\u0621-\u06FF\u200C])"
_FA_PERFECT_AUX = r"(?:[\s\u200C]+(?:است|اند|ام|ای|ایم|اید|بود|بودند|باشد|باشند))"
_FA_SHODAN_VERB = (
    r"(?:"
    rf"(?:(?:می|نمی)[\u200C ]?)?شد(?:ه{_FA_PERFECT_AUX}?|ند|م|ی|یم|ید|ن)?"
    rf"|نشد(?:ه{_FA_PERFECT_AUX}?|ند)?"
    r"|(?:(?:می|نمی)[\u200C ]?|ب)?شو(?:د|ند|م|ی|یم|ید)"
    r"|نشو(?:د|ند)"
    r"|(?:ن)?خواه(?:د|ند)\s+شد"
    rf"|(?:(?:می|نمی)[\u200C ]?)?گرد(?:ید(?:ه{_FA_PERFECT_AUX}?|ند)?|د|ند)"
    r")"
)
_FA_AGENTIVE_PASSIVE_RE = re.compile(
    rf"{_FA_WORD_L}توسط{_FA_WORD_R}"
    r"[^.!؟؛:،,]{1,140}?"
    rf"{_FA_WORD_L}{_FA_SHODAN_VERB}{_FA_WORD_R}"
)

# Markdown/plain-text structural emphasis patterns
_MD_BULLET_LINE_RE = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+(?P<body>.+)$")
_MD_BOLD_LEADIN_RE = re.compile(
    r"^(?:\*\*[^*\n]+\*\*|__[^_\n]+__)[ \t]*(?:[:：—–-]|[ \t]+\S)"
)
_MD_BOLD_SPAN_RE = re.compile(r"\*\*[^*\n]+\*\*|__[^_\n]+__")
_MD_ITALIC_STAR_RE = re.compile(r"(?<!\*)\*(?!\s|\*)([^*\n]+?)(?<!\s|\*)\*(?!\*)")
_MD_ITALIC_UNDER_RE = re.compile(
    r"(?<![\w\\])_(?!\s|_)([^_\n]+?)(?<!\s|_)_(?![\w])"
)

# Word counting & Persian First-Mention Gloss extraction
_WORD_RE = re.compile(
    r"[\u0621-\u06FF0-9A-Za-z]+(?:[\u200C'-][\u0621-\u06FF0-9A-Za-z]+)*"
)
_PAREN_CANDIDATE_RE = re.compile(r"\(([^()\n\u25cc]{2,80})\)")
_PERSIAN_CHAR_RE = re.compile(r"[\u0621-\u06FF]")
_GLOSS_ALLOWED_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\s\-/+#&',.]*$")
_GLOSS_LATIN_WORD_RE = re.compile(r"[A-Za-z]{2,}")
_GLOSS_CITATION_RE = re.compile(
    r"^(?:(?:fig|eq|sec|ch|table|ref|p|pp)\.?\s*\d+|[A-Za-z.\s]+,\s*\d{4}[a-z]?)$",
    re.IGNORECASE,
)
_NON_GLOSS_ABBREVS: frozenset[str] = frozenset(
    {
        "i",
        "ii",
        "iii",
        "iv",
        "v",
        "vi",
        "vii",
        "viii",
        "ix",
        "x",
        "xi",
        "xii",
        "eg",
        "e.g",
        "ie",
        "i.e",
        "etc",
        "vs",
        "cf",
        "et al",
        "fig",
        "eq",
        "sec",
        "pp",
        "no",
        "vol",
        "ch",
    }
)
_FA_TECHNICAL_TERM_RE = re.compile(
    rf"{_FA_WORD_L}(?:"
    r"الگوریتم|معادله|معادلات|تابع|توابع|ماتریس|گرادیان|آنتروپی|سیگنال|فیلتر|"
    r"شبکه\s+عصبی|توزیع|واریانس|مشتق|انتگرال|فرکانس|سیستم|پارامتر|بهینه[\u200C ]?سازی|"
    r"احتمال|طیف|تبدیل|همگرایی|کرنل|بردار|تخمین|رگرسیون|دسته‌بندی|دسته\s+بندی|"
    r"پیچیدگی|پروتکل|معماری|مقاومت|ولتاژ|جریان|خازن|دینامیک|ترمودینامیک|"
    r"کوانتوم|مولکول|آنزیم|قطب‌ها|قطب\s+ها|بهره|پایداری|خطی|غیرخطی|نرخ\s+یادگیری|"
    r"میدان|انرژی|شتاب|تحلیل"
    rf"){_FA_WORD_R}"
)


@dataclass(frozen=True)
class _ProseChunk:
    """One Prose Region slice placed inside a reconstructed prose block."""

    block_start: int
    block_end: int
    base_line: int
    text: str


@dataclass(frozen=True)
class _ProseBlock:
    """Contiguous logical prose block assembled exclusively from Prose Regions."""

    block_index: int
    raw_block_id: int
    lang: BlockLang
    text: str
    chunks: tuple[_ProseChunk, ...]
    first_line: int

    def line_at(self, offset: int) -> int:
        for chunk in self.chunks:
            if chunk.block_start <= offset <= chunk.block_end:
                rel = offset - chunk.block_start
                return chunk.base_line + chunk.text.count("\n", 0, rel)
        return self.first_line


@dataclass(frozen=True)
class _BulletMatch:
    line: int
    block_index: int
    lang: str
    excerpt: str


@dataclass(frozen=True)
class _ItalicMatch:
    line: int
    block_index: int
    lang: str
    excerpt: str
    word_count: int


def _build_prose_blocks(prose_regions: Sequence[Region]) -> list[_ProseBlock]:
    """Assemble logical prose blocks strictly from `ZoneKind.PROSE` regions."""
    if not prose_regions:
        return []

    grouped: dict[int, list[Region]] = {}
    group_order: list[int] = []
    for region in prose_regions:
        bid = region.block
        if bid not in grouped:
            grouped[bid] = []
            group_order.append(bid)
        grouped[bid].append(region)

    blocks: list[_ProseBlock] = []
    next_index = 1

    for bid in group_order:
        items = grouped[bid]
        pieces: list[str] = []
        chunks: list[_ProseChunk] = []
        cursor = 0
        lang: BlockLang = "neutral"
        first_line: int | None = None
        saw_prose = False

        for item in items:
            if saw_prose:
                if item.gap_before == "zone":
                    pieces.append(_ZONE_GAP_SENTINEL)
                    cursor += len(_ZONE_GAP_SENTINEL)
                elif item.gap_before == "space":
                    pieces.append(" ")
                    cursor += 1
            if first_line is None and item.text.strip():
                first_line = item.line
            if item.lang in ("fa", "en") and lang == "neutral":
                lang = item.lang
            if item.text.strip():
                saw_prose = True
            start_off = cursor
            pieces.append(item.text)
            cursor += len(item.text)
            chunks.append(
                _ProseChunk(
                    block_start=start_off,
                    block_end=cursor,
                    base_line=item.line,
                    text=item.text,
                )
            )

        combined = "".join(pieces)
        if not saw_prose or not combined.strip():
            continue

        blocks.append(
            _ProseBlock(
                block_index=next_index,
                raw_block_id=bid,
                lang=lang,
                text=combined,
                chunks=tuple(chunks),
                first_line=first_line if first_line is not None else items[0].line,
            )
        )
        next_index += 1

    return blocks


def _overlaps_any(start: int, end: int, spans: Sequence[tuple[int, int]]) -> bool:
    return any(not (end <= s or start >= e) for s, e in spans)


def _make_excerpt(text: str, start: int, end: int, *, radius: int = 28) -> str:
    """Build a single-line, sentinel-free excerpt around `[start, end)`."""
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    while lo > 0 and text[lo] not in " \t\n":
        lo -= 1
    while hi < len(text) and text[hi - 1] not in " \t\n":
        hi += 1
    snippet = text[lo:hi].replace(_ZONE_GAP_SENTINEL.strip(), " [...] ")
    snippet = " ".join(snippet.split())
    if lo > 0:
        snippet = "..." + snippet
    if hi < len(text):
        snippet = snippet + "..."
    return snippet


def _count_words(text: str) -> int:
    return len(_WORD_RE.findall(text))


def _dominant_lang(blocks: Sequence[_ProseBlock]) -> str:
    fa_words = sum(_count_words(b.text) for b in blocks if b.lang == "fa")
    en_words = sum(_count_words(b.text) for b in blocks if b.lang == "en")
    if fa_words > en_words:
        return "fa"
    if en_words > 0:
        return "en"
    return "fa" if fa_words > 0 else "en"


def _block_index_map(blocks: Sequence[_ProseBlock]) -> dict[int, tuple[int, str]]:
    return {
        b.raw_block_id: (b.block_index, b.lang if b.lang in ("fa", "en") else "en")
        for b in blocks
    }


def _check_english_cliches(blocks: Sequence[_ProseBlock]) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    for block in blocks:
        if block.lang != "en":
            continue
        matched_spans: list[tuple[int, int]] = []
        for label, pattern in _EN_CLICHE_PATTERNS:
            for m in pattern.finditer(block.text):
                start, end = m.start(), m.end()
                if _overlaps_any(start, end, matched_spans):
                    continue
                matched_spans.append((start, end))
                diagnostics.append(
                    Diagnostic(
                        code="PROSE_EN_CLICHE",
                        line=block.line_at(start),
                        block=block.block_index,
                        lang="en",
                        message=f"English AI lexical cliché '{m.group(0)}' ({label}).",
                        excerpt=_make_excerpt(block.text, start, end),
                        guidance="Replace with a concrete, domain-specific verb or adjective.",
                    )
                )
    return diagnostics


def _check_meta_signposting_bursts(
    blocks: Sequence[_ProseBlock],
    config: LintConfig,
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    en_blocks = [b for b in blocks if b.lang == "en"]
    if not en_blocks:
        return diagnostics

    flagged_blocks: set[int] = set()
    all_hits: list[tuple[_ProseBlock, re.Match[str]]] = []

    for block in en_blocks:
        hits = list(_EN_META_SIGNPOST_RE.finditer(block.text))
        for hit in hits:
            all_hits.append((block, hit))
        if len(hits) >= config.meta_signpost_block_min:
            flagged_blocks.add(block.block_index)
            matched_terms = ", ".join(h.group(0).rstrip(",") for h in hits[:5])
            diagnostics.append(
                Diagnostic(
                    code="PROSE_EN_META_SIGNPOST",
                    line=block.line_at(hits[0].start()),
                    block=block.block_index,
                    lang="en",
                    message=(
                        f"Formulaic meta-signposting burst ({len(hits)} signposts in one block)."
                    ),
                    excerpt=matched_terms,
                    guidance="Trim stacked meta-signposting transitions and let the core claim lead directly.",
                )
            )

    total_en_words = sum(_count_words(b.text) for b in en_blocks)
    if (
        len(all_hits) >= config.meta_signpost_doc_min
        and total_en_words > 0
        and not flagged_blocks
    ):
        density = (len(all_hits) / total_en_words) * 1000.0
        if density >= config.meta_signpost_doc_per_1k:
            first_block, first_hit = all_hits[0]
            matched_terms = ", ".join(h.group(0).rstrip(",") for _, h in all_hits[:5])
            diagnostics.append(
                Diagnostic(
                    code="PROSE_EN_META_SIGNPOST",
                    line=first_block.line_at(first_hit.start()),
                    block=first_block.block_index,
                    lang="en",
                    message=(
                        f"Formulaic meta-signposting burst across document "
                        f"({len(all_hits)} signposts, {density:.1f}/1k words)."
                    ),
                    excerpt=matched_terms,
                    guidance="Reduce repetitive transitional signposts across paragraphs.",
                )
            )

    return diagnostics


def _check_contrast_crutches(
    blocks: Sequence[_ProseBlock],
    config: LintConfig,
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    en_blocks = [b for b in blocks if b.lang == "en"]
    if not en_blocks:
        return diagnostics

    rather_hits: list[tuple[_ProseBlock, re.Match[str]]] = []

    for block in en_blocks:
        crutch_spans: list[tuple[int, int]] = []
        for m in _EN_CONTRAST_CRUTCH_RE.finditer(block.text):
            crutch_spans.append((m.start(), m.end()))
            diagnostics.append(
                Diagnostic(
                    code="PROSE_EN_CONTRAST_CRUTCH",
                    line=block.line_at(m.start()),
                    block=block.block_index,
                    lang="en",
                    message="Contrast-framing crutch ('not just/only X, but/it's Y').",
                    excerpt=_make_excerpt(block.text, m.start(), m.end()),
                    guidance="State the claim directly instead of relying on contrast-framing crutches.",
                )
            )

        for m in _EN_RATHER_THAN_RE.finditer(block.text):
            rather_hits.append((block, m))

        for m in _EN_POSTPOSED_NOT_RE.finditer(block.text):
            if m.group("lead").lower() in _SENTENCE_ADVERBS:
                continue
            start, end = m.start(), m.end()
            if _overlaps_any(start, end, crutch_spans):
                continue
            diagnostics.append(
                Diagnostic(
                    code="PROSE_EN_POSTPOSED_NOT",
                    line=block.line_at(start),
                    block=block.block_index,
                    lang="en",
                    message="Postposed 'X, not Y' contrast framing.",
                    excerpt=_make_excerpt(block.text, start, end),
                    guidance="State what applies directly instead of appending a ', not Y' foil unless essential.",
                )
            )

    total_en_words = sum(_count_words(b.text) for b in en_blocks)
    if len(rather_hits) >= config.rather_than_min_count and total_en_words > 0:
        density = (len(rather_hits) / total_en_words) * 1000.0
        if density >= config.rather_than_max_per_1k:
            first_block, first_hit = rather_hits[0]
            diagnostics.append(
                Diagnostic(
                    code="PROSE_EN_RATHER_THAN",
                    line=first_block.line_at(first_hit.start()),
                    block=first_block.block_index,
                    lang="en",
                    message=(
                        f"High-density 'rather than' contrast framing "
                        f"({len(rather_hits)} uses, {density:.1f}/1k words)."
                    ),
                    excerpt=_make_excerpt(
                        first_block.text, first_hit.start(), first_hit.end()
                    ),
                    guidance="Reduce repeated 'rather than' contrasts; state the chosen method directly.",
                )
            )

    return diagnostics


def _check_em_dash_overuse(
    blocks: Sequence[_ProseBlock],
    *,
    doc_format: Format,
    config: LintConfig,
) -> list[Diagnostic]:
    pattern = _EM_DASH_PATTERNS[doc_format]
    hits: list[tuple[_ProseBlock, re.Match[str]]] = []
    total_words = 0

    for block in blocks:
        total_words += _count_words(block.text)
        for m in pattern.finditer(block.text):
            hits.append((block, m))

    if len(hits) < config.em_dash_min_count or total_words == 0:
        return []

    density = (len(hits) / total_words) * 1000.0
    if density <= config.em_dash_max_per_1k:
        return []

    first_block, first_hit = hits[0]
    report_lang = first_block.lang if first_block.lang in ("en", "fa") else "en"
    return [
        Diagnostic(
            code="PROSE_EM_DASH_OVERUSE",
            line=first_block.line_at(first_hit.start()),
            block=first_block.block_index,
            lang=report_lang,
            message=(
                f"Em-dash overuse ({len(hits)} em-dashes, {density:.1f}/1k words; "
                f"limit {config.em_dash_max_per_1k:.1f}/1k)."
            ),
            excerpt=_make_excerpt(first_block.text, first_hit.start(), first_hit.end()),
            guidance="Replace excess em-dashes with commas, parentheses, colons, or separate sentences.",
        )
    ]


def _check_persian_agentive_passives(blocks: Sequence[_ProseBlock]) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    for block in blocks:
        if block.lang != "fa":
            continue
        for m in _FA_AGENTIVE_PASSIVE_RE.finditer(block.text):
            diagnostics.append(
                Diagnostic(
                    code="PROSE_FA_AGENTIVE_PASSIVE",
                    line=block.line_at(m.start()),
                    block=block.block_index,
                    lang="fa",
                    message="Persian agentive-passive calque ('توسط ... شدن').",
                    excerpt=_make_excerpt(block.text, m.start(), m.end()),
                    guidance="Rewrite with an active Persian verb (make the agent the subject) or an impersonal construction.",
                )
            )
    return diagnostics


def _collect_md_emphasis(
    blocks: Sequence[_ProseBlock],
) -> tuple[int, list[_BulletMatch], list[_ItalicMatch]]:
    total_bullets = 0
    bold_bullets: list[_BulletMatch] = []
    italic_spans: list[_ItalicMatch] = []

    for block in blocks:
        lang = block.lang if block.lang in ("fa", "en") else "en"
        offset = 0
        for raw_line in block.text.splitlines(keepends=True):
            m = _MD_BULLET_LINE_RE.match(raw_line.rstrip("\r\n"))
            if m:
                total_bullets += 1
                body = m.group("body").strip()
                if _MD_BOLD_LEADIN_RE.match(body):
                    bold_bullets.append(
                        _BulletMatch(
                            line=block.line_at(offset),
                            block_index=block.block_index,
                            lang=lang,
                            excerpt=_make_excerpt(body, 0, min(len(body), 50), radius=0),
                        )
                    )
            offset += len(raw_line)

        masked = _MD_BOLD_SPAN_RE.sub(lambda match: " " * len(match.group(0)), block.text)
        for pattern in (_MD_ITALIC_STAR_RE, _MD_ITALIC_UNDER_RE):
            for im in pattern.finditer(masked):
                inner = im.group(1).strip()
                wc = _count_words(inner)
                if wc > 0:
                    italic_spans.append(
                        _ItalicMatch(
                            line=block.line_at(im.start()),
                            block_index=block.block_index,
                            lang=lang,
                            excerpt=inner,
                            word_count=wc,
                        )
                    )

    italic_spans.sort(key=lambda s: (s.line, s.block_index))
    return total_bullets, bold_bullets, italic_spans


def _check_emphasis_density(
    blocks: Sequence[_ProseBlock],
    *,
    doc_format: Format,
    hints: ProseHints,
    config: LintConfig,
) -> list[Diagnostic]:
    bmap = _block_index_map(blocks)
    fallback_lang = _dominant_lang(blocks)

    if doc_format in ("md", "txt"):
        total_bullets, bold_bullets, italic_spans = _collect_md_emphasis(blocks)
    else:
        total_bullets = len(hints.bullets)
        bold_bullets = [
            _BulletMatch(
                line=bh.line,
                block_index=bmap.get(bh.block, (1, fallback_lang))[0],
                lang=bmap.get(bh.block, (1, fallback_lang))[1],
                excerpt=bh.excerpt,
            )
            for bh in hints.bullets
            if bh.is_bold_leadin
        ]
        italic_spans = [
            _ItalicMatch(
                line=ih.line,
                block_index=bmap.get(ih.block, (1, fallback_lang))[0],
                lang=bmap.get(ih.block, (1, fallback_lang))[1],
                excerpt=ih.excerpt,
                word_count=ih.word_count,
            )
            for ih in hints.italic_spans
        ]

    diagnostics: list[Diagnostic] = []

    if len(bold_bullets) >= config.bold_leadin_min_count and total_bullets > 0:
        ratio = len(bold_bullets) / total_bullets
        if ratio >= config.bold_leadin_max_ratio:
            first_b = bold_bullets[0]
            diagnostics.append(
                Diagnostic(
                    code="PROSE_BOLD_LEADIN_RATIO",
                    line=first_b.line,
                    block=first_b.block_index,
                    lang=first_b.lang,
                    message=(
                        f"Excessive bold-lead-in bullet ratio "
                        f"({len(bold_bullets)}/{total_bullets}, {ratio * 100:.0f}%)."
                    ),
                    excerpt=first_b.excerpt,
                    guidance="Convert repetitive bold-lead-in bullets into concise prose or plain bullets.",
                )
            )

    total_words = sum(_count_words(b.text) for b in blocks)
    if len(italic_spans) >= config.italic_min_spans and total_words > 0:
        italic_words = sum(s.word_count for s in italic_spans)
        spans_per_1k = (len(italic_spans) / total_words) * 1000.0
        word_ratio = italic_words / total_words
        if (
            spans_per_1k >= config.italic_max_per_1k
            or word_ratio >= config.italic_max_word_ratio
        ):
            first_i = italic_spans[0]
            diagnostics.append(
                Diagnostic(
                    code="PROSE_ITALIC_DENSITY",
                    line=first_i.line,
                    block=first_i.block_index,
                    lang=first_i.lang,
                    message=(
                        f"Excessive italic density ({len(italic_spans)} spans, "
                        f"{spans_per_1k:.1f}/1k words, {word_ratio * 100:.0f}% of prose words)."
                    ),
                    excerpt=", ".join(s.excerpt for s in italic_spans[:4]),
                    guidance="Reserve italics for defined terms, titles, or rare emphasis rather than routine highlighting.",
                )
            )

    return diagnostics


def _parse_english_gloss(raw: str) -> str | None:
    """Parse and normalize a parenthetical `(English Term)` gloss, or return None."""
    if _PERSIAN_CHAR_RE.search(raw):
        return None
    cleaned = " ".join(raw.split()).strip()
    if not cleaned:
        return None
    if not _GLOSS_ALLOWED_RE.match(cleaned):
        return None
    if not _GLOSS_LATIN_WORD_RE.search(cleaned):
        return None
    normalized_key = cleaned.lower().rstrip(".")
    if normalized_key in _NON_GLOSS_ABBREVS:
        return None
    if cleaned.endswith("."):
        return None
    if len(cleaned.split()) > 6:
        return None
    if _GLOSS_CITATION_RE.match(cleaned):
        return None
    return cleaned


def _analyze_persian_gloss_coverage(
    blocks: Sequence[_ProseBlock],
    *,
    hints: ProseHints,
    config: LintConfig,
) -> tuple[list[Diagnostic], GlossSummary | None]:
    fa_blocks = [b for b in blocks if b.lang == "fa"]
    if not fa_blocks:
        return [], None

    fa_word_count = sum(_count_words(b.text) for b in fa_blocks)
    if fa_word_count == 0:
        return [], None

    diagnostics: list[Diagnostic] = []
    unique_by_key: dict[str, str] = {}
    duplicates_by_key: dict[str, str] = {}
    first_gloss_loc: tuple[int, int] | None = None

    for block in fa_blocks:
        for m in _PAREN_CANDIDATE_RE.finditer(block.text):
            term = _parse_english_gloss(m.group(1))
            if term is None:
                continue
            key = term.lower()
            line = block.line_at(m.start())
            if first_gloss_loc is None:
                first_gloss_loc = (line, block.block_index)
            if key not in unique_by_key:
                unique_by_key[key] = term
            else:
                if key not in duplicates_by_key:
                    duplicates_by_key[key] = unique_by_key[key]
                diagnostics.append(
                    Diagnostic(
                        code="PROSE_FA_GLOSS_DUPLICATE",
                        line=line,
                        block=block.block_index,
                        lang="fa",
                        message=f"Repeated parenthetical English gloss '({term})'.",
                        excerpt=_make_excerpt(block.text, m.start(), m.end()),
                        guidance=(
                            "Keep the First-Mention Gloss on first introduction and omit "
                            "repeated parenthetical English on later mentions."
                        ),
                    )
                )

    unique_terms = tuple(unique_by_key.values())
    duplicate_terms = tuple(duplicates_by_key.values())
    unique_count = len(unique_terms)
    density = round((unique_count / fa_word_count) * 1000.0, 2)

    flags: list[str] = []
    if duplicate_terms:
        flags.append("duplicate_gloss")

    tech_terms: set[str] = set()
    for block in fa_blocks:
        for tm in _FA_TECHNICAL_TERM_RE.finditer(block.text):
            tech_terms.add(tm.group(0))
    is_technical = hints.has_math or len(tech_terms) >= 2

    is_low_zero = (
        is_technical
        and unique_count == 0
        and fa_word_count >= config.gloss_low_min_words_technical
    )
    is_low_sparse = (
        is_technical
        and unique_count > 0
        and density < config.gloss_low_min_per_1k
        and fa_word_count >= config.gloss_low_min_words_sparse
    )
    if is_low_zero or is_low_sparse:
        flags.append("low_gloss_coverage")
        diagnostics.append(
            Diagnostic(
                code="PROSE_FA_GLOSS_LOW_COVERAGE",
                line=fa_blocks[0].first_line,
                block=fa_blocks[0].block_index,
                lang="fa",
                message=(
                    f"Low English-term gloss coverage in technical Persian note "
                    f"({unique_count} unique gloss(es) in {fa_word_count} words, "
                    f"{density:.2f}/1k words)."
                ),
                excerpt=_make_excerpt(
                    fa_blocks[0].text, 0, min(len(fa_blocks[0].text), 50), radius=0
                ),
                guidance=(
                    "Add a First-Mention Gloss '(English Term)' on first introduction "
                    "of key technical concepts."
                ),
            )
        )

    if (
        unique_count >= config.gloss_clutter_min_count
        and density > config.gloss_clutter_max_per_1k
    ):
        flags.append("over_cluttered_glosses")
        loc_line, loc_block = (
            first_gloss_loc
            if first_gloss_loc is not None
            else (fa_blocks[0].first_line, fa_blocks[0].block_index)
        )
        diagnostics.append(
            Diagnostic(
                code="PROSE_FA_GLOSS_OVER_CLUTTER",
                line=loc_line,
                block=loc_block,
                lang="fa",
                message=(
                    f"High parenthetical English gloss density "
                    f"({unique_count} unique glosses in {fa_word_count} words, "
                    f"{density:.2f}/1k words; ceiling {config.gloss_clutter_max_per_1k:.1f}/1k)."
                ),
                excerpt=", ".join(unique_terms[:5]),
                guidance=(
                    "Remove unnecessary parenthetical English glosses on basic or settled "
                    "Persian terms; retain only core technical concepts."
                ),
            )
        )

    summary = GlossSummary(
        word_count=fa_word_count,
        unique_gloss_count=unique_count,
        density_per_1k_words=density,
        unique_terms=unique_terms,
        duplicate_terms=duplicate_terms,
        flags=tuple(flags),
    )
    return diagnostics, summary


def lint_prose(
    prose_regions: Sequence[Region],
    *,
    doc_format: Format,
    lang_mode: LangMode,
    hints: ProseHints = DEFAULT_PROSE_HINTS,
    config: LintConfig = DEFAULT_LINT_CONFIG,
) -> tuple[list[Diagnostic], GlossSummary | None]:
    """Emit non-destructive advisory Prose Lint diagnostics and gloss coverage.

    Receives exclusively Prose Regions (`region.kind is ZoneKind.PROSE`) plus
    scanner-computed structural `ProseHints`. Protected Zones and Math Spans are
    structurally excluded before invocation.
    """
    _ = lang_mode
    blocks = _build_prose_blocks(prose_regions)
    if not blocks:
        return [], None

    diagnostics: list[Diagnostic] = []
    diagnostics.extend(_check_english_cliches(blocks))
    diagnostics.extend(_check_meta_signposting_bursts(blocks, config))
    diagnostics.extend(_check_contrast_crutches(blocks, config))
    diagnostics.extend(_check_em_dash_overuse(blocks, doc_format=doc_format, config=config))
    diagnostics.extend(_check_persian_agentive_passives(blocks))
    diagnostics.extend(
        _check_emphasis_density(
            blocks, doc_format=doc_format, hints=hints, config=config
        )
    )
    gloss_diags, gloss_summary = _analyze_persian_gloss_coverage(
        blocks, hints=hints, config=config
    )
    diagnostics.extend(gloss_diags)
    diagnostics.sort(key=lambda d: (d.line, d.block, d.code, d.excerpt))
    return diagnostics, gloss_summary
