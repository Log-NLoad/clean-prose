"""Math Span LaTeX canonicalization and structural markup hygiene stage (Ticket 03)."""

from __future__ import annotations

from collections.abc import Sequence
import re

from clean_prose.types import Format, Region, ZoneKind

# ---------------------------------------------------------------------------
# Math Span LaTeX canonicalization patterns & tables
# ---------------------------------------------------------------------------

_LEADING_HSPACE_RE = re.compile(r"^[ \t]*")
_TEX_CMD_NAME_RE = re.compile(r"[A-Za-z@]+")
_INVERSE_TRIG_EXP_RE = re.compile(r"[ \t]*\^[ \t]*\{[ \t]*-[ \t]*1[ \t]*\}")
_RM_DIFF_D_RE = re.compile(r"\{[ \t]*\\rm[ \t]+d[ \t]*\}")
_INTEGRAL_CMD_RE = re.compile(
    r"(?<!\\)(?:\\\\)*\\(?:i{1,3}nt|oint|idotsint)(?![A-Za-z@])"
)
_THIN_DIFF_RE = re.compile(
    r"[ \t]*d("
    r"[A-Za-z](?![A-Za-z])"
    r"|\\(?:alpha|beta|gamma|delta|epsilon|varepsilon|zeta|eta|theta|vartheta"
    r"|iota|kappa|lambda|mu|nu|xi|pi|varpi|rho|varrho|sigma|varsigma|tau"
    r"|upsilon|phi|varphi|chi|psi|omega|Gamma|Delta|Theta|Lambda|Xi|Pi|Sigma"
    r"|Upsilon|Phi|Psi|Omega|mathbf|vec|boldsymbol)(?![A-Za-z@])"
    r")"
)
_BARE_ALIGN_STAR_RE = re.compile(
    r"\A\\begin\{align\*\}(.*)\\end\{align\*\}\Z", re.DOTALL
)
_SCRIPT_POS_RE = re.compile(r"[_^][ \t]*\{?[ \t]*$")
_TEX_SPACING_SUFFIX_RE = re.compile(r"(?:\\[,;: ]|\\qquad|\\quad|~)[ \t]*$")
_UNIT_CONTEXT_PREV_RE = re.compile(
    r"(?:[0-9]|/|\\cdot|\\times)(?:[ \t]*(?:\\[,;: ]|~))?[ \t]*$"
)
_UNIT_CONTEXT_NEXT_RE = re.compile(r"^[ \t]*(?:/|\^|\\cdot)")
_UNIT_ATOM_RE = re.compile(r"^([A-Za-z]+)(?:\^(?:-?\d+|\{-?\d+\}))?$")
_COMPOUND_UNIT_SPLIT_RE = re.compile(r"(?:[ \t]*(?:/|\\cdot|·)[ \t]*)")
_PERSIAN_PROSE_LETTER_RE = re.compile(
    r"[\u0621-\u065F\u0670-\u06D3\u06D5\u06EE-\u06EF\u06FA-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]"
)
_ASCII_WORD_RE = re.compile(r"[A-Za-z]{2,}")
_MATH_OP_CHARS_RE = re.compile(r"[=+*/^_\\<>|·°µμΩ]")

_SINGLE_LETTER_UNITS = frozenset(
    {"m", "s", "g", "N", "J", "W", "V", "A", "K", "C", "F", "H", "T", "L", "S", "B"}
)
_MULTI_CHAR_UNITS = frozenset(
    {
        "Hz", "kHz", "MHz", "GHz", "THz",
        "cm", "mm", "km", "um", "nm", "fm",
        "ms", "us", "ns", "fs",
        "kg", "mg", "ug", "ng",
        "Pa", "kPa", "MPa", "GPa",
        "kJ", "MJ", "GJ",
        "mW", "kW", "MW", "GW",
        "mV", "kV", "MV",
        "mA", "uA", "nA", "pA", "kA",
        "mF", "uF", "nF", "pF",
        "mH", "uH", "nH",
        "kN", "MN",
        "mol", "mmol", "kmol",
        "rad", "mrad", "sr", "deg",
        "dB", "dBm", "dBi", "dBW",
        "eV", "keV", "MeV", "GeV", "TeV",
        "bar", "mbar", "atm",
        "rpm", "bps", "kbps", "Mbps", "Gbps",
        "KB", "MB", "GB", "TB", "KiB", "MiB", "GiB",
        "mL", "dL", "Wb", "lm", "lx", "Bq", "Gy", "Sv", "cd",
        "kWh", "Wh", "Ah", "mAh",
    }
)
_COMPOUND_ONLY_UNIT_ATOMS = frozenset({"h", "hr"})
_PROSE_WORDS_IN_MATH = frozenset(
    {
        "if", "else", "otherwise", "for", "and", "or", "not", "where", "when",
        "while", "with", "without", "then", "since", "because", "therefore",
        "thus", "hence", "unless", "until", "given", "provided", "assuming",
        "whenever", "every", "all", "some", "none", "both", "either", "neither",
        "true", "false", "even", "odd", "valid", "invalid", "exists", "unique",
        "between", "from", "into", "about", "after", "before", "during",
        "constant", "zero", "positive", "negative", "integer", "integers",
        "finite", "infinite", "bounded", "continuous", "smooth", "linear",
        "nonlinear", "independent", "dependent", "symmetric", "orthogonal",
    }
)

# ---------------------------------------------------------------------------
# Structural markup hygiene patterns
# ---------------------------------------------------------------------------

_MD_HR_DASH_RE = re.compile(r"^[ \t]{0,3}-(?:[ \t]*-){2,}[ \t]*$")
_MD_HR_ANY_RE = re.compile(
    r"^[ \t]{0,3}(?:-(?:[ \t]*-){2,}|\*(?:[ \t]*\*){2,}|_(?:[ \t]*_){2,})[ \t]*$"
)
_MD_ATX_HEADING_LINE_RE = re.compile(r"^[ \t]{0,3}(#{1,6})(?:[ \t]+|$)")
_MD_ATX_HEADING_OPEN_RE = re.compile(r"^[ \t]{0,3}(#{1,6})([ \t]+)")
_MD_BULLET_LINE_RE = re.compile(r"^([ \t]*)([*+-])([ \t]+)(.*)$")
_CSS_COMMENT_RE = re.compile(
    r"(?:(?<=^)|(?<=[\s;}>]))/\*(?![/.]).*?\*/(?=$|[\s;,.:!?<)])", re.DOTALL
)


# ---------------------------------------------------------------------------
# Math Span LaTeX canonicalization
# ---------------------------------------------------------------------------


def _strip_inline_math_padding(inner: str) -> str:
    """Trim leading/trailing horizontal padding inside `$...$` without breaking `\\ `."""
    trimmed = inner.lstrip(" \t")
    end = len(trimmed)
    while end > 0 and trimmed[end - 1] in (" ", "\t"):
        bs = 0
        cursor = end - 2
        while cursor >= 0 and trimmed[cursor] == "\\":
            bs += 1
            cursor -= 1
        if bs % 2 == 1:
            break
        end -= 1
    return trimmed[:end]


def _split_math_delimiters(
    text: str, *, region: Region
) -> tuple[str, str, str, str]:
    """Return `(leading_ws, open_delim, body, close_delim)` for a Math Span."""
    if region.reason in ("html_tex", "html_tex_block"):
        return "", "", text, ""

    m_ws = _LEADING_HSPACE_RE.match(text)
    leading_ws = m_ws.group(0) if m_ws else ""
    core = text[len(leading_ws) :]

    if core.startswith("\\(") and core.endswith("\\)") and len(core) >= 4:
        return leading_ws, "\\(", core[2:-2], "\\)"
    if core.startswith("\\[") and core.endswith("\\]") and len(core) >= 4:
        return leading_ws, "\\[", core[2:-2], "\\]"
    if core.startswith("$$") and core.endswith("$$") and len(core) >= 4:
        return leading_ws, "$$", core[2:-2], "$$"
    if core.startswith("$") and core.endswith("$") and len(core) >= 2:
        return leading_ws, "$", core[1:-1], "$"
    return leading_ws, "", core, ""


def _consume_braced_arg(text: str, start: int) -> tuple[str, int] | None:
    """Read a balanced `{...}` group starting at `start`, returning `(inner, end_index)`."""
    n = len(text)
    if start >= n or text[start] != "{":
        return None
    depth = 1
    pos = start + 1
    while pos < n and depth > 0:
        ch = text[pos]
        if ch == "\\" and pos + 1 < n:
            pos += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        pos += 1
    if depth != 0:
        return None
    return text[start + 1 : pos - 1], pos


def _is_compound_unit(stripped: str) -> bool:
    if not any(sep in stripped for sep in ("/", "\\cdot", "·", "^")):
        return False
    parts = _COMPOUND_UNIT_SPLIT_RE.split(stripped)
    if not parts:
        return False
    allowed = _SINGLE_LETTER_UNITS | _MULTI_CHAR_UNITS | _COMPOUND_ONLY_UNIT_ATOMS
    for part in parts:
        if not part:
            return False
        m = _UNIT_ATOM_RE.match(part)
        if not m or m.group(1) not in allowed:
            return False
    return True


def _is_standard_unit(raw: str, *, prev_out: str, next_text: str) -> bool:
    stripped = raw.strip(" \t")
    if not stripped or "\n" in stripped or "$" in stripped:
        return False
    if stripped in _MULTI_CHAR_UNITS or _is_compound_unit(stripped):
        return True
    if stripped in _SINGLE_LETTER_UNITS:
        return bool(
            _UNIT_CONTEXT_PREV_RE.search(prev_out)
            or _UNIT_CONTEXT_NEXT_RE.match(next_text)
        )
    return False


def _is_math_prose_word(raw: str) -> bool:
    stripped = raw.strip(" \t")
    if not stripped or "$" in stripped or _MATH_OP_CHARS_RE.search(stripped):
        return False
    if stripped in _MULTI_CHAR_UNITS or _is_compound_unit(stripped):
        return False
    if _PERSIAN_PROSE_LETTER_RE.search(stripped):
        return True
    if " " in stripped or "\t" in stripped:
        return bool(_ASCII_WORD_RE.search(stripped))
    return stripped.lower() in _PROSE_WORDS_IN_MATH


def _leading_unit_sep(inner: str, prev_tail: str) -> str:
    if inner != inner.lstrip(" \t") and not _TEX_SPACING_SUFFIX_RE.search(prev_tail):
        return "\\,"
    return ""


def _normalize_math_body(body: str, *, convert_align_star: bool) -> str:
    """Apply conservative, ambiguity-free micro-macro rewrites inside a math expression."""
    has_integral = bool(_INTEGRAL_CMD_RE.search(body))
    n = len(body)
    pos = 0
    out: list[str] = []

    def prev_tail(limit: int = 16) -> str:
        chunks: list[str] = []
        total = 0
        for piece in reversed(out):
            chunks.append(piece)
            total += len(piece)
            if total >= limit:
                break
        return "".join(reversed(chunks))

    while pos < n:
        ch = body[pos]

        # `{\rm d}` -> `\mathrm{d}`
        if ch == "{":
            m_rm = _RM_DIFF_D_RE.match(body, pos)
            if m_rm:
                out.append("\\mathrm{d}")
                pos = m_rm.end()
                continue
            out.append(ch)
            pos += 1
            continue

        if ch != "\\":
            out.append(ch)
            pos += 1
            continue

        if pos + 1 >= n:
            out.append(ch)
            pos += 1
            continue

        nxt = body[pos + 1]

        # Escaped backslash / line break `\\` — emit verbatim so following letters are not commands
        if nxt == "\\":
            out.append("\\\\")
            pos += 2
            continue

        # Clearly marked integral differential `\,dx` / `\,d\theta` -> `\,\mathrm{d}x`
        if nxt == "," and has_integral:
            m_diff = _THIN_DIFF_RE.match(body, pos + 2)
            if m_diff:
                out.append(f"\\,\\mathrm{{d}}{m_diff.group(1)}")
                pos = m_diff.end()
                continue
            out.append("\\,")
            pos += 2
            continue

        cmd_m = _TEX_CMD_NAME_RE.match(body, pos + 1)
        if not cmd_m:
            out.append(body[pos : pos + 2])
            pos += 2
            continue

        cmd = cmd_m.group(0)
        cmd_end = cmd_m.end()

        # 1. `\simeq` -> `\approx`
        if cmd == "simeq":
            out.append("\\approx")
            pos = cmd_end
            continue

        # 2. `\tan^{-1}`, `\sin^{-1}`, `\cos^{-1}` -> `\arctan`, `\arcsin`, `\arccos`
        if cmd in ("tan", "sin", "cos"):
            m_exp = _INVERSE_TRIG_EXP_RE.match(body, cmd_end)
            if m_exp:
                after = m_exp.end()
                sep = " " if after < n and body[after].isalpha() else ""
                out.append(f"\\arc{cmd}{sep}")
                pos = after
                continue

        # 3. `align*` -> `aligned` when inside `$$...$$`, `\[...\]`, `.tex-block`, or MD bare align*
        if convert_align_star and cmd in ("begin", "end"):
            braced = _consume_braced_arg(body, cmd_end)
            if braced is not None and braced[0].strip() == "align*":
                out.append(f"\\{cmd}{{aligned}}")
                pos = braced[1]
                continue

        # 4. `\mathrm{}` for units & upright differential `d`; `\text{}` for prose words
        if cmd in ("text", "mathrm", "textrm", "mbox"):
            braced = _consume_braced_arg(body, cmd_end)
            if braced is not None:
                inner, brace_end = braced
                tail = prev_tail()
                stripped = inner.strip(" \t")

                # 4a. Explicitly marked upright differential `d`
                if cmd in ("text", "textrm", "mbox") and stripped == "d":
                    out.append(f"{_leading_unit_sep(inner, tail)}\\mathrm{{d}}")
                    pos = brace_end
                    continue

                # 4b. Standard physical units
                if cmd in ("text", "textrm", "mbox") and _is_standard_unit(
                    inner, prev_out=tail, next_text=body[brace_end:]
                ):
                    out.append(f"{_leading_unit_sep(inner, tail)}\\mathrm{{{stripped}}}")
                    pos = brace_end
                    continue

                # 4c. Prose words inside math -> `\text{...}` (skip `\mathrm` subscripts/superscripts)
                if cmd in ("mathrm", "textrm", "mbox"):
                    in_script = cmd == "mathrm" and bool(_SCRIPT_POS_RE.search(tail))
                    if not in_script and _is_math_prose_word(inner):
                        out.append(f"\\text{{{inner}}}")
                        pos = brace_end
                        continue

                # Leave untouched (advance past macro without mutating inner text)
                out.append(body[pos:brace_end])
                pos = brace_end
                continue

        out.append(body[pos:cmd_end])
        pos = cmd_end

    return "".join(out)


def normalize_math_span(text: str, *, region: Region, doc_format: Format) -> str:
    """Apply deterministic LaTeX delimiter and conservative micro-macro rewrites.

    Called exclusively on Math Spans (`region.kind is ZoneKind.MATH`).
    """
    if not text:
        return text

    leading_ws, open_delim, body, close_delim = _split_math_delimiters(
        text, region=region
    )

    # Bare `\begin{align*}...\end{align*}` in Markdown -> `$$` wrapping `\begin{aligned}...\end{aligned}`
    if (
        doc_format == "md"
        and open_delim == ""
        and region.reason == "latex_math_env"
        and _BARE_ALIGN_STAR_RE.match(body)
    ):
        normalized_body = _normalize_math_body(body, convert_align_star=True)
        if region.in_callout:
            pfx = region.callout_prefix or "> "
            return f"{leading_ws}$$\n{pfx}{normalized_body}\n{pfx}$$"
        return f"{leading_ws}$$\n{leading_ws}{normalized_body}\n{leading_ws}$$"

    if doc_format == "md":
        if open_delim == "\\(" and close_delim == "\\)":
            stripped = _strip_inline_math_padding(body)
            if not stripped:
                return text
            open_delim, close_delim, body = "$", "$", stripped
        elif open_delim == "\\[" and close_delim == "\\]":
            open_delim, close_delim = "$$", "$$"

    convert_align_star = (
        open_delim in ("$$", "\\[")
        or region.reason in ("html_tex", "html_tex_block")
    )
    normalized_body = _normalize_math_body(body, convert_align_star=convert_align_star)
    return f"{leading_ws}{open_delim}{normalized_body}{close_delim}"


# ---------------------------------------------------------------------------
# Structural markup hygiene (Markdown & HTML)
# ---------------------------------------------------------------------------


class _RegionBuffer:
    """Mutable region-text buffer with zone-safe neighbor inspection helpers."""

    def __init__(self, regions: Sequence[Region]) -> None:
        self.regions = regions
        self.texts = [r.text for r in regions]

    def __len__(self) -> int:
        return len(self.regions)

    def is_editable_prose(self, idx: int, *, allow_callout: bool = True) -> bool:
        if idx < 0 or idx >= len(self.regions):
            return False
        region = self.regions[idx]
        if region.kind is not ZoneKind.PROSE:
            return False
        if not allow_callout and region.in_callout:
            return False
        return True

    def prev_nonempty(self, idx: int) -> int:
        j = idx - 1
        while j >= 0 and self.texts[j] == "":
            j -= 1
        return j

    def next_nonempty(self, idx: int) -> int:
        j = idx + 1
        n = len(self.texts)
        while j < n and self.texts[j] == "":
            j += 1
        return j

    def starts_at_logical_line_start(self, idx: int) -> bool:
        prev_i = self.prev_nonempty(idx)
        if prev_i < 0:
            return True
        if self.regions[idx].in_callout and self.regions[prev_i].reason == "md_callout_marker":
            return True
        return self.texts[prev_i].endswith("\n")

    def next_starts_new_line_or_eof(self, idx: int) -> bool:
        next_i = self.next_nonempty(idx)
        if next_i >= len(self.texts):
            return True
        return self.texts[next_i].startswith(("\n", "\r\n"))

    def is_line_empty_before(self, idx: int) -> bool:
        """Return True iff only horizontal whitespace precedes `idx` on the current line."""
        j = idx - 1
        while j >= 0:
            chunk = self.texts[j]
            if chunk == "":
                j -= 1
                continue
            nl = chunk.rfind("\n")
            if nl != -1:
                return not chunk[nl + 1 :].strip(" \t")
            if chunk.strip(" \t"):
                return False
            j -= 1
        return True

    def preceding_line_text_before(self, idx: int) -> tuple[bool, str]:
        """Collect text of the line ending just before `idx` (assuming `idx` starts a new line).

        Returns `(hit_non_prose_block, line_text)`.
        """
        parts: list[str] = []
        j = idx - 1
        skipped_ending_nl = False
        while j >= 0:
            chunk = self.texts[j]
            if chunk == "":
                j -= 1
                continue
            region = self.regions[j]
            if not skipped_ending_nl:
                if region.kind is not ZoneKind.PROSE or region.in_callout:
                    return True, ""
                if chunk.endswith("\r\n"):
                    chunk = chunk[:-2]
                elif chunk.endswith("\n"):
                    chunk = chunk[:-1]
                skipped_ending_nl = True
            nl = chunk.rfind("\n")
            if nl != -1:
                parts.append(chunk[nl + 1 :])
                break
            parts.append(chunk)
            j -= 1
        return False, "".join(reversed(parts))

    def is_preceding_line_block_break(
        self,
        region_idx: int,
        line_idx: int,
        new_lines: Sequence[str],
        *,
        at_line_start: bool,
    ) -> bool:
        """Return True iff the line immediately before `line_idx` cannot take a Setext underline."""
        if line_idx == 0:
            if self.prev_nonempty(region_idx) < 0:
                return True
            non_prose, prev_line = self.preceding_line_text_before(region_idx)
            if non_prose:
                return True
            return (not prev_line.strip()) or bool(_MD_ATX_HEADING_LINE_RE.match(prev_line))

        if new_lines:
            # If line 0 did not start at column 0 (e.g., `\n` right after `$x^2$`),
            # the preceding line had earlier inline content on the same line!
            if len(new_lines) == 1 and not at_line_start:
                line_prefix = self._same_line_prefix_before(region_idx)
                full_prev_line = line_prefix + new_lines[0]
                return (not full_prev_line.strip()) or bool(
                    _MD_ATX_HEADING_LINE_RE.match(full_prev_line)
                )
            prev_line = new_lines[-1]
            return (not prev_line.strip()) or bool(_MD_ATX_HEADING_LINE_RE.match(prev_line))

        return True

    def _same_line_prefix_before(self, idx: int) -> str:
        parts: list[str] = []
        j = idx - 1
        while j >= 0:
            chunk = self.texts[j]
            if chunk == "":
                j -= 1
                continue
            nl = chunk.rfind("\n")
            if nl != -1:
                parts.append(chunk[nl + 1 :])
                break
            parts.append(chunk)
            j -= 1
        return "".join(reversed(parts))

    def collapse_inline_space(self, prev_i: int, next_i: int) -> None:
        if (
            self.is_editable_prose(prev_i)
            and self.is_editable_prose(next_i)
            and self.texts[prev_i].endswith((" ", "\t"))
            and self.texts[next_i].startswith((" ", "\t"))
        ):
            self.texts[next_i] = self.texts[next_i][1:]
        elif (
            self.is_editable_prose(prev_i)
            and self.texts[prev_i].endswith((" ", "\t"))
            and (
                next_i >= len(self.texts)
                or self.texts[next_i].startswith(("\n", "\r\n"))
            )
        ):
            self.texts[prev_i] = self.texts[prev_i].rstrip(" \t")

    def collapse_md_blank_around(self, idx: int) -> None:
        prev_i = self.prev_nonempty(idx)
        next_i = self.next_nonempty(idx)
        if next_i >= len(self.texts):
            if self.is_editable_prose(prev_i, allow_callout=False):
                self.texts[prev_i] = re.sub(
                    r"(?:\r?\n[ \t]*){2,}\Z", "\n", self.texts[prev_i]
                )
        elif (
            (prev_i < 0 or self.texts[prev_i].endswith("\n\n"))
            and self.is_editable_prose(next_i, allow_callout=False)
            and re.match(r"^[ \t]*\r?\n", self.texts[next_i])
        ):
            self.texts[next_i] = re.sub(r"\A(?:[ \t]*\r?\n)+", "", self.texts[next_i])


def _strip_css_comments_in_text(
    text: str, *, starts_at_line_start: bool, in_callout: bool, doc_format: Format
) -> tuple[str, bool]:
    """Strip stray `/* ... */` CSS comments from a single prose region."""
    if "/*" not in text:
        return text, False

    out_parts: list[str] = []
    pos = 0
    changed = False
    n = len(text)

    for m in _CSS_COMMENT_RE.finditer(text):
        start, end = m.start(), m.end()
        changed = True
        out_parts.append(text[pos:start])

        built_before = "".join(out_parts)
        last_nl = built_before.rfind("\n")
        if last_nl != -1:
            line_before = built_before[last_nl + 1 :]
            at_line_start = not line_before.strip(" \t")
        else:
            line_before = built_before
            at_line_start = starts_at_line_start and not line_before.strip(" \t")

        after_m = re.match(r"[ \t]*(?:\r?\n|\Z)", text[end:])
        if not in_callout and at_line_start and after_m is not None:
            if line_before:
                trim = len(line_before)
                while trim > 0 and out_parts:
                    last = out_parts.pop()
                    if len(last) > trim:
                        out_parts.append(last[:-trim])
                        trim = 0
                    else:
                        trim -= len(last)
            pos = end + after_m.end()
            if doc_format == "md":
                trailing_before = "".join(out_parts)
                if (not trailing_before or trailing_before.endswith("\n\n")) and pos < n:
                    m_blank = re.match(r"[ \t]*\r?\n", text[pos:])
                    if m_blank:
                        pos += m_blank.end()
        else:
            before_so_far = "".join(out_parts)
            if (
                before_so_far
                and before_so_far[-1] in (" ", "\t")
                and end < n
                and text[end] in (" ", "\t")
            ):
                pos = end + 1
            elif (
                before_so_far
                and before_so_far[-1] in (" ", "\t")
                and (end >= n or text[end] in ("\n", "\r"))
            ):
                out_parts[-1] = out_parts[-1].rstrip(" \t")
                pos = end
            else:
                pos = end

    if not changed:
        return text, False
    out_parts.append(text[pos:])
    return "".join(out_parts), True


def _strip_boilerplate_comments(buf: _RegionBuffer, *, doc_format: Format) -> None:
    """Strip stray boilerplate HTML (`<!-- ... -->`) and CSS (`/* ... */`) comments outside Protected Zones."""
    if doc_format not in ("md", "html"):
        return

    stripped_standalone_at: list[int] = []

    for idx, region in enumerate(buf.regions):
        if region.kind is not ZoneKind.PROSE:
            continue

        if region.reason == "html_comment":
            buf.texts[idx] = ""
            prev_i = buf.prev_nonempty(idx)
            next_i = buf.next_nonempty(idx)

            if region.in_callout:
                buf.collapse_inline_space(prev_i, next_i)
                continue

            at_line_start = buf.is_line_empty_before(idx)
            next_nl_m = (
                re.match(r"^[ \t]*\r?\n", buf.texts[next_i])
                if next_i < len(buf)
                else None
            )
            at_line_end = next_i >= len(buf) or next_nl_m is not None

            if at_line_start and at_line_end:
                if buf.is_editable_prose(prev_i, allow_callout=False):
                    buf.texts[prev_i] = re.sub(r"[ \t]+\Z", "", buf.texts[prev_i])
                if (
                    next_nl_m is not None
                    and buf.is_editable_prose(next_i, allow_callout=False)
                ):
                    buf.texts[next_i] = buf.texts[next_i][next_nl_m.end() :]
                stripped_standalone_at.append(idx)
            else:
                buf.collapse_inline_space(prev_i, next_i)
            continue

        if "/*" in buf.texts[idx]:
            starts_col0 = buf.is_line_empty_before(idx)
            updated, css_changed = _strip_css_comments_in_text(
                buf.texts[idx],
                starts_at_line_start=starts_col0,
                in_callout=region.in_callout,
                doc_format=doc_format,
            )
            if css_changed:
                buf.texts[idx] = updated
                if updated == "" and not region.in_callout:
                    stripped_standalone_at.append(idx)

    if doc_format == "md":
        for idx in stripped_standalone_at:
            buf.collapse_md_blank_around(idx)


def _strip_markdown_horizontal_rules(buf: _RegionBuffer) -> None:
    """Strip standalone decorative `---` horizontal rules in Markdown prose and callouts."""
    stripped_any_at: list[int] = []

    for idx, region in enumerate(buf.regions):
        if region.kind is not ZoneKind.PROSE or region.reason == "html_comment":
            continue

        if region.reason == "md_callout_hr":
            buf.texts[idx] = ""
            continue

        if region.in_callout or not buf.texts[idx]:
            continue

        at_line_start = buf.starts_at_logical_line_start(idx)
        lines = buf.texts[idx].splitlines(keepends=True)
        new_lines: list[str] = []
        region_stripped = False
        i = 0
        while i < len(lines):
            line = lines[i]
            line_starts_col0 = at_line_start if i == 0 else True
            line_spans_full = line.endswith("\n") or (
                i == len(lines) - 1 and buf.next_starts_new_line_or_eof(idx)
            )
            content = line.rstrip("\r\n")
            if (
                line_starts_col0
                and line_spans_full
                and _MD_HR_DASH_RE.match(content)
                and buf.is_preceding_line_block_break(
                    idx, i, new_lines, at_line_start=at_line_start
                )
            ):
                region_stripped = True
                if i + 1 < len(lines) and not lines[i + 1].strip():
                    i += 2
                else:
                    i += 1
                continue
            new_lines.append(line)
            i += 1

        if region_stripped:
            buf.texts[idx] = "".join(new_lines)
            stripped_any_at.append(idx)

    for idx in stripped_any_at:
        if buf.texts[idx] == "":
            buf.collapse_md_blank_around(idx)


def _normalize_markdown_list_markers(buf: _RegionBuffer) -> None:
    """Normalize Markdown unordered bullet markers (`*`, `+`, over-spaced `-`) to `- `."""
    n = len(buf)
    for idx, region in enumerate(buf.regions):
        if (
            region.kind is not ZoneKind.PROSE
            or region.reason in ("html_comment", "md_callout_hr")
            or not buf.texts[idx]
        ):
            continue

        at_line_start = buf.starts_at_logical_line_start(idx)
        lines = buf.texts[idx].splitlines(keepends=True)
        changed = False
        new_lines: list[str] = []

        for line_i, line in enumerate(lines):
            starts_col0 = at_line_start if line_i == 0 else True
            if not starts_col0:
                new_lines.append(line)
                continue

            nl = ""
            if line.endswith("\r\n"):
                nl = "\r\n"
                content = line[:-2]
            elif line.endswith("\n"):
                nl = "\n"
                content = line[:-1]
            else:
                content = line

            if _MD_HR_ANY_RE.match(content):
                new_lines.append(line)
                continue

            m = _MD_BULLET_LINE_RE.match(content)
            if m:
                indent, marker, spacing, rest = (
                    m.group(1),
                    m.group(2),
                    m.group(3),
                    m.group(4),
                )
                has_same_line_continuation = (
                    not nl
                    and line_i == len(lines) - 1
                    and idx + 1 < n
                    and not buf.next_starts_new_line_or_eof(idx)
                )
                if rest.strip() or has_same_line_continuation:
                    if marker != "-" or spacing != " ":
                        new_lines.append(f"{indent}- {rest}{nl}")
                        changed = True
                        continue
            new_lines.append(line)

        if changed:
            buf.texts[idx] = "".join(new_lines)


def _strip_closing_atx_hashes(text: str, *, whole_line: bool) -> str:
    """Remove optional closing ATX `###` sequence and trailing horizontal whitespace."""
    trimmed = text.rstrip(" \t")
    if not whole_line and re.match(r"^[ \t]+#+[ \t]*$", text):
        return ""
    m = re.match(r"^(.*?)[ \t]+#+[ \t]*$", trimmed)
    return m.group(1).rstrip(" \t") if m else trimmed


def _count_trailing_newlines(text: str) -> int:
    count = 0
    pos = len(text) - 1
    while pos >= 0:
        if text[pos] == "\n":
            count += 1
            pos -= 1
            if pos >= 0 and text[pos] == "\r":
                pos -= 1
        elif text[pos] in (" ", "\t"):
            pos -= 1
        else:
            break
    return count


def _normalize_markdown_headings(buf: _RegionBuffer) -> None:
    """Normalize Markdown ATX heading internal spacing, hierarchy, and blank-line spacing."""
    n = len(buf)
    heading_stack: list[tuple[int, int]] = []
    top_headings: list[tuple[int, int]] = []

    idx = 0
    while idx < n:
        region = buf.regions[idx]
        if (
            region.kind is not ZoneKind.PROSE
            or region.reason in ("html_comment", "md_callout_hr")
            or not buf.texts[idx]
            or not buf.starts_at_logical_line_start(idx)
        ):
            idx += 1
            continue

        nl_pos = buf.texts[idx].find("\n")
        first_line = buf.texts[idx][: nl_pos + 1] if nl_pos != -1 else buf.texts[idx]
        rest_of_region = buf.texts[idx][nl_pos + 1 :] if nl_pos != -1 else ""
        m_open = _MD_ATX_HEADING_OPEN_RE.match(first_line)
        if not m_open:
            idx += 1
            continue

        orig_level = len(m_open.group(1))
        if not region.in_callout:
            while heading_stack and heading_stack[-1][0] >= orig_level:
                heading_stack.pop()
            norm_level = (
                orig_level
                if not heading_stack
                else min(orig_level, heading_stack[-1][1] + 1)
            )
            heading_stack.append((orig_level, norm_level))
        else:
            norm_level = orig_level

        end_idx = idx
        while end_idx < n and "\n" not in buf.texts[end_idx]:
            if end_idx + 1 >= n:
                break
            end_idx += 1

        after_open = first_line[m_open.end() :]
        new_prefix = "#" * norm_level + " "
        if end_idx == idx:
            nl = (
                "\r\n"
                if after_open.endswith("\r\n")
                else ("\n" if after_open.endswith("\n") else "")
            )
            body_part = after_open[: len(after_open) - len(nl)] if nl else after_open
            cleaned_body = _strip_closing_atx_hashes(body_part, whole_line=True)
            buf.texts[idx] = f"{new_prefix}{cleaned_body}{nl}{rest_of_region}"
        else:
            buf.texts[idx] = f"{new_prefix}{after_open}{rest_of_region}"
            if (
                buf.regions[end_idx].kind is ZoneKind.PROSE
                and buf.regions[end_idx].reason != "html_comment"
            ):
                end_text = buf.texts[end_idx]
                end_nl_pos = end_text.find("\n")
                end_first = end_text[: end_nl_pos + 1] if end_nl_pos != -1 else end_text
                end_rest = end_text[end_nl_pos + 1 :] if end_nl_pos != -1 else ""
                nl = (
                    "\r\n"
                    if end_first.endswith("\r\n")
                    else ("\n" if end_first.endswith("\n") else "")
                )
                tail_body = end_first[: len(end_first) - len(nl)] if nl else end_first
                cleaned_tail = _strip_closing_atx_hashes(tail_body, whole_line=False)
                buf.texts[end_idx] = f"{cleaned_tail}{nl}{end_rest}"

        if not region.in_callout:
            top_headings.append((idx, end_idx))

        idx = end_idx + 1

    # Normalize vertical blank-line spacing around top-level headings
    for start_idx, end_idx in top_headings:
        anchor = start_idx - 1
        while anchor >= 0 and (
            buf.texts[anchor] == ""
            or (
                buf.is_editable_prose(anchor, allow_callout=False)
                and not buf.texts[anchor].strip()
            )
        ):
            anchor -= 1
        if anchor >= 0:
            if buf.is_editable_prose(anchor, allow_callout=False):
                blank_slot = None
                for k in range(anchor + 1, start_idx):
                    if buf.is_editable_prose(k, allow_callout=False):
                        if blank_slot is None:
                            blank_slot = k
                        else:
                            buf.texts[k] = ""
                if blank_slot is not None:
                    buf.texts[anchor] = buf.texts[anchor].rstrip(" \t\r\n") + "\n"
                    buf.texts[blank_slot] = "\n"
                else:
                    buf.texts[anchor] = buf.texts[anchor].rstrip(" \t\r\n") + "\n\n"
            else:
                need = max(0, 2 - _count_trailing_newlines(buf.texts[anchor]))
                blank_slot: int | None = None
                for k in range(anchor + 1, start_idx):
                    if buf.is_editable_prose(k, allow_callout=False):
                        if blank_slot is None:
                            blank_slot = k
                        else:
                            buf.texts[k] = ""
                if blank_slot is not None:
                    buf.texts[blank_slot] = "\n" * need
                elif need > 0:
                    buf.texts[start_idx] = ("\n" * need) + buf.texts[start_idx]

        next_nb = end_idx + 1
        while next_nb < n and (
            buf.texts[next_nb] == ""
            or (
                buf.is_editable_prose(next_nb, allow_callout=False)
                and not buf.texts[next_nb].strip()
            )
        ):
            next_nb += 1
        if next_nb < n and buf.is_editable_prose(end_idx, allow_callout=False):
            blank_slot = None
            for k in range(end_idx + 1, next_nb):
                if buf.is_editable_prose(k, allow_callout=False):
                    if blank_slot is None:
                        blank_slot = k
                    else:
                        buf.texts[k] = ""
            if blank_slot is not None:
                buf.texts[end_idx] = buf.texts[end_idx].rstrip(" \t\r\n") + "\n"
                buf.texts[blank_slot] = "\n"
            else:
                buf.texts[end_idx] = buf.texts[end_idx].rstrip(" \t\r\n") + "\n\n"


def normalize_structural_regions(
    regions: Sequence[Region], *, doc_format: Format
) -> list[str]:
    """Apply deterministic structural markup hygiene across a document's regions.

    Never mutates Protected Zones or Math Spans (returns their exact original text).
    """
    buf = _RegionBuffer(regions)
    _strip_boilerplate_comments(buf, doc_format=doc_format)
    if doc_format == "md":
        _strip_markdown_horizontal_rules(buf)
        _normalize_markdown_list_markers(buf)
        _normalize_markdown_headings(buf)
    return buf.texts


def normalize_structural_region(text: str, *, region: Region, doc_format: Format) -> str:
    """Apply deterministic structural markup hygiene to prose or removable HTML comments.

    Called on Prose Regions and non-ignore HTML comment regions only; all other
    Protected Zones and Math Spans are excluded by the pipeline.
    """
    if text != region.text:
        region = Region(
            kind=region.kind,
            start=region.start,
            end=region.end,
            text=text,
            reason=region.reason,
            lang=region.lang,
            line=region.line,
            in_callout=region.in_callout,
            callout_prefix=region.callout_prefix,
        )
    return normalize_structural_regions((region,), doc_format=doc_format)[0]
