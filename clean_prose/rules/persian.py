"""Persian Surface Normalization stage submodule (Ticket 02)."""

from __future__ import annotations

import re

from clean_prose.types import Format, Region

_ZWNJ = "\u200c"

# Persian base letters (after Kaf/Yeh/Alef Maksura unification) and word-internal diacritics.
_FA_LETTER = (
    r"\u0621-\u0628\u0629\u062a-\u063a\u0641-\u0642\u0644-\u0648"
    r"\u067e\u0686\u0698\u06a9\u06af\u06cc"
)
_FA_WORD_CHAR = _FA_LETTER + r"\u064b-\u0652\u0670"

# Single-character unifications: Arabic Kaf/Yeh/Alef Maksura -> Persian,
# precomposed ezafe-heh (U+06C0) -> bare heh,
# Persian & Arabic-Indic digits + decimal/thousands separators -> uniform ASCII.
# Persian percent (٪) is handled separately so `.tex` escapes it as `\%`.
_CHAR_TRANSLATION = str.maketrans(
    {
        "\u0643": "\u06a9",  # ك -> ک
        "\u064a": "\u06cc",  # ي -> ی
        "\u0649": "\u06cc",  # ى -> ی
        "\u06c0": "\u0647",  # ۀ -> ه (bare-heh ezafe)
        "\u06f0": "0",
        "\u06f1": "1",
        "\u06f2": "2",
        "\u06f3": "3",
        "\u06f4": "4",
        "\u06f5": "5",
        "\u06f6": "6",
        "\u06f7": "7",
        "\u06f8": "8",
        "\u06f9": "9",
        "\u0660": "0",
        "\u0661": "1",
        "\u0662": "2",
        "\u0663": "3",
        "\u0664": "4",
        "\u0665": "5",
        "\u0666": "6",
        "\u0667": "7",
        "\u0668": "8",
        "\u0669": "9",
        "\u066b": ".",  # ٫ -> .
        "\u066c": ",",  # ٬ -> ,
    }
)
_TEX_PERCENT_RE = re.compile(r"\\(?:\\|\u066a)|\u066a")

# Function words ending in heh that never take ezafe or indefinite -ei.
_HEH_NON_EZAFE_WORDS = frozenset({"به", "که", "چه", "نه"})

# Bound affix ZWNJ rules on spaced forms (never splitting unspaced root words).
_PREFIX_MI_RE = re.compile(
    rf"(?<![{_FA_WORD_CHAR}{_ZWNJ}])(ن?می)[ \t{_ZWNJ}]+(?=[{_FA_LETTER}][{_FA_WORD_CHAR}]*[{_FA_LETTER}])"
)
_SUFFIX_TAR_RE = re.compile(
    rf"(?<=[{_FA_WORD_CHAR}]{{2}})[ \t{_ZWNJ}]+(تر(?:ی|ین)?)(?![{_FA_WORD_CHAR}{_ZWNJ}])"
)
_SUFFIX_HA_RE = re.compile(
    rf"(?<=[{_FA_WORD_CHAR}]{{2}})[ \t{_ZWNJ}]+(ها(?:ی|یی|یم|یت|یش|یمان|یتان|یشان)?)(?![{_FA_WORD_CHAR}{_ZWNJ}])"
)
_HEH_ZWNJ_AST_RE = re.compile(
    rf"(?<=[{_FA_WORD_CHAR}])ه[ \t]*{_ZWNJ}+[ \t]*(است)(?![{_FA_WORD_CHAR}{_ZWNJ}])"
)
_DUP_ZWNJ_RE = re.compile(rf"{_ZWNJ}{{2,}}")
_STRAY_ZWNJ_AFTER_NONJOINER_RE = re.compile(rf"(?<=[ادذرزژوآأإؤ]){_ZWNJ}+")

# Silent-heh post-token normalization:
# - Indefinite `ه ای` -> `ه‌ای` (existing `ه‌ای` preserved intact)
# - Bare-heh ezafe `ه‌ی` and standalone spaced `ه ی` -> `ه`
_HEH_POST_TOKEN_RE = re.compile(
    rf"(?<![{_FA_WORD_CHAR}{_ZWNJ}])([{_FA_WORD_CHAR}{_ZWNJ}]*[{_FA_WORD_CHAR}]ه)[ \t{_ZWNJ}]+(ای|ی)(?![{_FA_WORD_CHAR}{_ZWNJ}])"
)

# Prose punctuation conversion (outside HTML entities, backslash escapes, and numeric 1,000).
_PERSIAN_PUNCT_RE = re.compile(
    r"(?P<entity>&(?:#[0-9]+|#[xX][0-9A-Fa-f]+|[A-Za-z][A-Za-z0-9]{1,31});)"
    r"|(?P<escaped>\\(?:\\|[,;?]))"
    r"|(?P<num_comma>(?<=\d),(?=\d))"
    r"|(?P<punct>[,;?])"
)
_PUNCT_MAP = {",": "،", ";": "؛", "?": "؟"}

# Straight double quotes on a single line (consumed sequentially so pure-English
# quotes never cross-pair with subsequent Persian quotes) and Persian guillemet spacing.
_FA_LETTER_RE = re.compile(rf"[{_FA_LETTER}]")
_WORD_CHAR_RE = re.compile(rf"[A-Za-z0-9{_FA_WORD_CHAR}]")
_DOUBLE_QUOTE_PAIR_RE = re.compile(
    r'(?<!\\)(?!(?<=\d)"(?:[\s,.;:!?،؛؟)\]}]|$))"([^"\n]+)(?<!\\)"'
)
_PERSIAN_GUILLEMET_RE = re.compile(
    rf"«[ \t]*([^«»\n]*[{_FA_LETTER}][^«»\n]*?)[ \t]*»"
)
_CROSS_REGION_CLOSE_FOLLOWERS = frozenset(" \t,.;:!?،؛؟)]}")
_SPACE_BEFORE_GUILLEMET_CHARS = frozenset(":،؛؟)]»")
_SPACE_AFTER_GUILLEMET_CHARS = frozenset("([")


def _replace_tex_percent(match: re.Match[str]) -> str:
    return "\\\\" if match.group(0) == "\\\\" else "\\%"


def _normalize_heh_post_token(match: re.Match[str]) -> str:
    word, token = match.group(1), match.group(2)
    if word in _HEH_NON_EZAFE_WORDS:
        return match.group(0)
    if token == "ای":
        return f"{word}{_ZWNJ}ای"
    return word


def _replace_persian_punct(match: re.Match[str]) -> str:
    punct = match.group("punct")
    if punct is None:
        return match.group(0)
    return _PUNCT_MAP[punct]


def _replace_persian_double_quote(match: re.Match[str]) -> str:
    inner = match.group(1)
    if not _FA_LETTER_RE.search(inner):
        return match.group(0)
    return f"«{inner.strip(' \t')}»"


def _format_persian_guillemet(match: re.Match[str]) -> str:
    src = match.string
    start, end = match.start(), match.end()
    inner = match.group(1).strip(" \t")
    before_ch = src[start - 1] if start > 0 else ""
    after_ch = src[end] if end < len(src) else ""
    need_before = bool(before_ch) and (
        before_ch in _SPACE_BEFORE_GUILLEMET_CHARS or bool(_WORD_CHAR_RE.match(before_ch))
    )
    need_after = bool(after_ch) and (
        after_ch in _SPACE_AFTER_GUILLEMET_CHARS or bool(_WORD_CHAR_RE.match(after_ch))
    )
    prefix = " " if need_before else ""
    suffix = " " if need_after else ""
    return f"{prefix}«{inner}»{suffix}"


def _normalize_persian_quotes(text: str, *, region_start: int) -> str:
    # A leading quote in a mid-document region followed by space/closing punct
    # is closing an earlier quote that spanned an inline Math Span or HTML tag.
    if (
        region_start > 0
        and text.startswith('"')
        and (len(text) == 1 or text[1] in _CROSS_REGION_CLOSE_FOLLOWERS)
    ):
        out = '"' + _DOUBLE_QUOTE_PAIR_RE.sub(_replace_persian_double_quote, text[1:])
    else:
        out = _DOUBLE_QUOTE_PAIR_RE.sub(_replace_persian_double_quote, text)
    return _PERSIAN_GUILLEMET_RE.sub(_format_persian_guillemet, out)


def normalize_persian_prose(text: str, *, region: Region, doc_format: Format) -> str:
    """Apply deterministic Persian Surface Normalization to a Persian Prose Region.

    Called exclusively on Prose Regions classified as Persian (`region.lang == "fa"`).
    Protected Zones, Math Spans, and English blocks never enter this stage.
    """
    if not text:
        return text

    out = text.translate(_CHAR_TRANSLATION)
    if doc_format == "tex":
        out = _TEX_PERCENT_RE.sub(_replace_tex_percent, out)
    else:
        out = out.replace("\u066a", "%")

    out = out.replace("\u0647\u0654", "\u0647")  # هٔ -> ه (bare-heh ezafe)
    out = _PREFIX_MI_RE.sub(rf"\1{_ZWNJ}", out)
    out = _SUFFIX_TAR_RE.sub(rf"{_ZWNJ}\1", out)
    out = _SUFFIX_HA_RE.sub(rf"{_ZWNJ}\1", out)
    out = _HEH_ZWNJ_AST_RE.sub(r"ه \1", out)
    out = _HEH_POST_TOKEN_RE.sub(_normalize_heh_post_token, out)
    out = _DUP_ZWNJ_RE.sub(_ZWNJ, out)
    out = _STRAY_ZWNJ_AFTER_NONJOINER_RE.sub("", out)
    out = _PERSIAN_PUNCT_RE.sub(_replace_persian_punct, out)
    out = _normalize_persian_quotes(out, region_start=region.start)
    return out
