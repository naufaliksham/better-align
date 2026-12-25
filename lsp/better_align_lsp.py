#!/usr/bin/env python3
"""Better Align Language Server for Zed.

Implements LSP over stdio providing code actions and range formatting to
vertically align operators, delimiters, columns, and trailing comments.
"""

from __future__ import annotations

import copy
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_SETTINGS: Dict[str, Any] = {
    "surroundSpace": {
        "colon": [0, 1],
        "assignment": [1, 1],
        "arrow": [1, 1],
        "comment": 2,
        "from": [1, 1],
        "comma": [0, 1],
    },
    "operatorPadding": "right",
    "indentBase": "firstline",
    "alignFirstWord": False,
    "alignComments": True,
    "enableRangeFormatting": True,
    "enableDocumentFormatting": False,
    "tabSize": 4,
}

# Map Zed / LSP languageId (lowercased) to single-line comment prefixes.
LANGUAGE_COMMENTS: Dict[str, Tuple[str, ...]] = {
    "c": ("//",),
    "cpp": ("//",),
    "c++": ("//",),
    "csharp": ("//",),
    "c#": ("//",),
    "java": ("//",),
    "javascript": ("//",),
    "javascriptreact": ("//",),
    "typescript": ("//",),
    "typescriptreact": ("//",),
    "tsx": ("//",),
    "jsx": ("//",),
    "go": ("//",),
    "rust": ("//",),
    "swift": ("//",),
    "kotlin": ("//",),
    "dart": ("//",),
    "scala": ("//",),
    "php": ("//", "#"),
    "zig": ("//",),
    "jsonc": ("//",),
    "scss": ("//",),
    "less": ("//",),
    "groovy": ("//",),
    "solidity": ("//",),
    "proto": ("//",),
    "protobuf": ("//",),
    "glsl": ("//",),
    "wgsl": ("//",),
    "gleam": ("//",),
    "prisma": ("//",),
    "blade": ("//", "#"),
    "python": ("#",),
    "ruby": ("#",),
    "perl": ("#",),
    "shellscript": ("#",),
    "shell script": ("#",),
    "bash": ("#",),
    "sh": ("#",),
    "zsh": ("#",),
    "fish": ("#",),
    "yaml": ("#",),
    "toml": ("#",),
    "makefile": ("#",),
    "dockerfile": ("#",),
    "r": ("#",),
    "elixir": ("#",),
    "powershell": ("#",),
    "nix": ("#",),
    "julia": ("#",),
    "ini": ("#", ";"),
    "graphql": ("#",),
    "terraform": ("#", "//"),
    "hcl": ("#", "//"),
    "cmake": ("#",),
    "lua": ("--",),
    "luau": ("--",),
    "sql": ("--",),
    "haskell": ("--",),
    "elm": ("--",),
    "vhdl": ("--",),
    "ada": ("--",),
    "purescript": ("--",),
    "clojure": (";",),
    "scheme": (";",),
    "lisp": (";",),
    "racket": (";",),
    "latex": ("%",),
    "tex": ("%",),
    "erlang": ("%",),
    "matlab": ("%",),
}

FALLBACK_COMMENTS: Tuple[str, ...] = ("//", "#", "--", ";", "%")

ASSIGNMENT_OPS: Tuple[str, ...] = (
    ">>>=",
    "<<=",
    ">>=",
    "**=",
    "??=",
    "||=",
    "&&=",
    "+=",
    "-=",
    "*=",
    "/=",
    "%=",
    "&=",
    "|=",
    "^=",
    ":=",
    ".=",
    "=",
)

ARROW_OPS: Tuple[str, ...] = ("=>", "->", "<-")

# Tokens that start with '=' or contain '=' / ':' that are NOT assignment/colon operators.
NON_ASSIGNMENT_EQ = ("===", "==", "!==", "!=", "<=", ">=", "=>")


@dataclass
class OpMatch:
    start: int
    end: int
    text: str
    category: str


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def normalize_settings(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return copy.deepcopy(DEFAULT_SETTINGS)
    # Support nested {"betterAlign": {...}} or {"better-align-lsp": {...}} or flat dict.
    candidate = raw
    for wrapper_key in ("better-align-lsp", "betterAlign"):
        if isinstance(candidate.get(wrapper_key), dict):
            candidate = candidate[wrapper_key]
            break
    return deep_merge(DEFAULT_SETTINGS, candidate)


def char_visual_width(ch: str, col: int, tab_size: int = 4) -> int:
    if ch == "\t":
        return max(1, tab_size - (col % max(1, tab_size)))
    if unicodedata.combining(ch) or unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    return 1


def visual_width(text: str, tab_size: int = 4, start_col: int = 0) -> int:
    col = start_col
    for ch in text:
        col += char_visual_width(ch, col, tab_size)
    return col - start_col


def leading_indent(line: str) -> str:
    idx = 0
    while idx < len(line) and line[idx] in (" ", "\t"):
        idx += 1
    return line[:idx]


def utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def utf16_col_to_index(line: str, utf16_col: int) -> int:
    if utf16_col <= 0:
        return 0
    units = 0
    for idx, ch in enumerate(line):
        if units >= utf16_col:
            return idx
        units += 2 if ord(ch) > 0xFFFF else 1
    return len(line)


def position_to_offset(text: str, line_num: int, utf16_col: int) -> int:
    lines = text.splitlines(keepends=True)
    if line_num <= 0:
        first = lines[0] if lines else ""
        return utf16_col_to_index(first.rstrip("\r\n"), utf16_col)
    if line_num >= len(lines):
        return len(text)
    offset = sum(len(lines[i]) for i in range(line_num))
    target_line = lines[line_num].rstrip("\r\n")
    return offset + utf16_col_to_index(target_line, utf16_col)


def apply_content_change(text: str, change: Dict[str, Any]) -> str:
    if "range" not in change or change["range"] is None:
        return change.get("text", "")
    rng = change["range"]
    start = position_to_offset(text, rng["start"]["line"], rng["start"]["character"])
    end = position_to_offset(text, rng["end"]["line"], rng["end"]["character"])
    return text[:start] + change.get("text", "") + text[end:]


def has_closing_quote(line: str, start_idx: int, quote: str) -> bool:
    idx = start_idx + 1
    escaped = False
    while idx < len(line):
        ch = line[idx]
        if escaped:
            escaped = False
        elif ch == "\\" and quote != "`":
            escaped = True
        elif ch == quote:
            return True
        idx += 1
    return False


def quote_aware_positions(line: str) -> List[bool]:
    """Return a boolean mask where True means character index is outside quoted strings."""
    outside = [True] * len(line)
    idx = 0
    n = len(line)
    while idx < n:
        ch = line[idx]
        if ch in ('"', "'", "`"):
            # Only enter single-quote string mode if closed on the same line (avoids Rust 'a lifetimes).
            if ch == "'" and not has_closing_quote(line, idx, "'"):
                idx += 1
                continue
            outside[idx] = False
            idx += 1
            escaped = False
            while idx < n:
                cur = line[idx]
                outside[idx] = False
                if escaped:
                    escaped = False
                elif cur == "\\" and ch != "`":
                    escaped = True
                elif cur == ch:
                    idx += 1
                    break
                idx += 1
        else:
            idx += 1
    return outside


def comment_prefixes_for_language(language_id: str, allow_fallback: bool = False) -> Tuple[str, ...]:
    key = (language_id or "").strip().lower()
    if key in LANGUAGE_COMMENTS:
        return LANGUAGE_COMMENTS[key]
    if allow_fallback:
        return FALLBACK_COMMENTS
    return ()


def split_code_and_comment(
    line: str, language_id: str, allow_fallback_comments: bool = False
) -> Tuple[str, str]:
    """Split line into (code_part_without_trailing_ws, comment_part)."""
    prefixes = comment_prefixes_for_language(language_id, allow_fallback=allow_fallback_comments)
    outside = quote_aware_positions(line)

    comment_idx: Optional[int] = None
    for idx in range(len(line)):
        if not outside[idx]:
            continue
        for prefix in prefixes:
            if line.startswith(prefix, idx):
                # Avoid splitting URL schemes like http:// if unquoted (e.g. in markdown/text)
                if prefix == "//" and idx > 0 and line[idx - 1] == ":":
                    continue
                # For '#' in CSS/HTML hex colors or preprocessor, require whitespace or start unless python/etc.
                comment_idx = idx
                break
        if comment_idx is not None:
            break
        # Inline /* ... */ trailing comment
        if line.startswith("/*", idx):
            close_idx = line.find("*/", idx + 2)
            if close_idx != -1 and close_idx + 2 == len(line.rstrip()):
                comment_idx = idx
                break

    if comment_idx is None:
        return line.rstrip(), ""

    code_part = line[:comment_idx].rstrip()
    comment_part = line[comment_idx:].rstrip()
    return code_part, comment_part


def find_operators_in_body(body: str, language_id: str) -> List[OpMatch]:
    """Find candidate alignment operators in a stripped line body (outside quotes)."""
    outside = quote_aware_positions(body)
    matches: List[OpMatch] = []
    n = len(body)
    idx = 0
    while idx < n:
        if not outside[idx]:
            idx += 1
            continue

        # Check arrows first (=>, ->, <-)
        matched_arrow = False
        for arrow in ARROW_OPS:
            if body.startswith(arrow, idx):
                matches.append(OpMatch(idx, idx + len(arrow), arrow, "arrow"))
                idx += len(arrow)
                matched_arrow = True
                break
        if matched_arrow:
            continue

        # Check assignment operators
        matched_assign = False
        for non_assign in NON_ASSIGNMENT_EQ:
            if body.startswith(non_assign, idx):
                idx += len(non_assign)
                matched_assign = True
                break
        if matched_assign:
            continue

        for op in ASSIGNMENT_OPS:
            if body.startswith(op, idx):
                # Make sure '=' is not preceded by '!', '<', '>', '='
                if op == "=" and idx > 0 and body[idx - 1] in ("!", "<", ">", "="):
                    break
                matches.append(OpMatch(idx, idx + len(op), op, "assignment"))
                idx += len(op)
                matched_assign = True
                break
        if matched_assign:
            continue

        # Check single ':' (skip '::' and ':=')
        if body[idx] == ":":
            prev_ch = body[idx - 1] if idx > 0 else ""
            next_ch = body[idx + 1] if idx + 1 < n else ""
            if prev_ch != ":" and next_ch not in (":", "="):
                matches.append(OpMatch(idx, idx + 1, ":", "colon"))
                idx += 1
                continue

        # Check 'from' keyword in JS/TS/Python imports
        if body.startswith("from", idx):
            prev_ok = idx == 0 or not (body[idx - 1].isalnum() or body[idx - 1] == "_")
            end_idx = idx + 4
            next_ok = end_idx == n or not (body[end_idx].isalnum() or body[end_idx] == "_")
            if prev_ok and next_ok and (
                body.lstrip().startswith("import") or body.lstrip().startswith("export")
            ):
                matches.append(OpMatch(idx, end_idx, "from", "from"))
                idx = end_idx
                continue

        # Check comma
        if body[idx] == ",":
            matches.append(OpMatch(idx, idx + 1, ",", "comma"))
            idx += 1
            continue

        idx += 1

    return matches


def find_literal_delimiter_in_body(body: str, delimiter: str) -> Optional[OpMatch]:
    if not delimiter:
        return None
    outside = quote_aware_positions(body)
    dlen = len(delimiter)
    for idx in range(len(body) - dlen + 1):
        if not outside[idx]:
            continue
        if body.startswith(delimiter, idx):
            # Avoid matching '==' when delimiter is '=', or '::' when ':'
            if delimiter == "=":
                prev_ch = body[idx - 1] if idx > 0 else ""
                next_ch = body[idx + 1] if idx + 1 < len(body) else ""
                if prev_ch in ("!", "<", ">", "=", "+", "-", "*", "/", "%", "&", "|", "^", ":", "."):
                    continue
                if next_ch in ("=", ">"):
                    continue
            elif delimiter == ":":
                prev_ch = body[idx - 1] if idx > 0 else ""
                next_ch = body[idx + 1] if idx + 1 < len(body) else ""
                if prev_ch == ":" or next_ch in (":", "="):
                    continue
            category = delimiter_to_category(delimiter)
            return OpMatch(idx, idx + dlen, delimiter, category)
    return None


def find_all_literal_delimiters(body: str, delimiter: str) -> List[OpMatch]:
    if not delimiter:
        return []
    outside = quote_aware_positions(body)
    dlen = len(delimiter)
    cat = delimiter_to_category(delimiter)
    results: List[OpMatch] = []
    idx = 0
    while idx <= len(body) - dlen:
        if outside[idx] and body.startswith(delimiter, idx):
            results.append(OpMatch(idx, idx + dlen, delimiter, cat))
            idx += dlen
        else:
            idx += 1
    return results


def delimiter_to_category(delimiter: str) -> str:
    if delimiter in ARROW_OPS:
        return "arrow"
    if delimiter in ASSIGNMENT_OPS:
        return "assignment"
    if delimiter == ":":
        return "colon"
    if delimiter == "from":
        return "from"
    if delimiter == ",":
        return "comma"
    return f"custom:{delimiter}"


def pick_primary_category(
    lines: List[str], cursor_rel_idx: int, language_id: str
) -> Optional[str]:
    """Choose the best operator category for a block/cursor line."""
    cursor_line = lines[cursor_rel_idx]
    code_part, _ = split_code_and_comment(cursor_line, language_id, allow_fallback_comments=True)
    body = code_part[len(leading_indent(code_part)) :].rstrip()
    ops = find_operators_in_body(body, language_id)

    # Prefer non-comma operators first
    categories_on_cursor: List[str] = []
    for op in ops:
        if op.category not in categories_on_cursor:
            categories_on_cursor.append(op.category)

    non_comma = [c for c in categories_on_cursor if c != "comma"]
    if non_comma:
        # If both 'colon' and 'assignment' appear (e.g., `const x: number = 1`),
        # prefer 'assignment' when adjacent lines also have 'assignment', else first category.
        if "assignment" in non_comma and "colon" in non_comma:
            assign_count = count_lines_with_category(lines, language_id, "assignment")
            colon_count = count_lines_with_category(lines, language_id, "colon")
            if assign_count >= colon_count:
                return "assignment"
            return "colon"
        # Pick the category that matches the most lines around cursor, tie-breaking by order on line
        best_cat = non_comma[0]
        best_count = -1
        for cat in non_comma:
            cnt = count_lines_with_category(lines, language_id, cat)
            if cnt > best_count:
                best_count = cnt
                best_cat = cat
        return best_cat

    if "comma" in categories_on_cursor:
        return "comma"

    # If cursor line didn't have an operator (e.g., multi-line selection), pick dominant category
    for cat in ("assignment", "arrow", "colon", "from", "comma"):
        if count_lines_with_category(lines, language_id, cat) >= 2:
            return cat
    for cat in ("assignment", "arrow", "colon", "from", "comma"):
        if count_lines_with_category(lines, language_id, cat) >= 1:
            return cat
    return None


def count_lines_with_category(lines: List[str], language_id: str, category: str) -> int:
    count = 0
    for line in lines:
        code_part, _ = split_code_and_comment(line, language_id, allow_fallback_comments=True)
        body = code_part[len(leading_indent(code_part)) :].rstrip()
        if any(op.category == category for op in find_operators_in_body(body, language_id)):
            count += 1
    return count


def is_scope_boundary_line(body: str) -> bool:
    stripped = body.strip()
    return stripped in ("{", "}", "(", ")", "[", "]", "};", "],", "),", "},")


def detect_block_range(
    all_lines: List[str],
    cursor_line: int,
    language_id: str,
    settings: Dict[str, Any],
    mode: str = "auto",
    delimiter: Optional[str] = None,
) -> Tuple[int, int]:
    """Detect contiguous block around cursor_line when no multi-line selection is provided."""
    if not all_lines:
        return 0, 0
    cursor_line = max(0, min(cursor_line, len(all_lines) - 1))
    indent_base = settings.get("indentBase", "firstline")
    cursor_indent = leading_indent(all_lines[cursor_line])

    def line_matches_comment(line: str) -> bool:
        if not line.strip():
            return False
        code_part, comment_part = split_code_and_comment(
            line, language_id, allow_fallback_comments=True
        )
        return bool(comment_part) and bool(code_part.strip())

    if mode == "comments":
        if not line_matches_comment(all_lines[cursor_line]):
            return cursor_line, cursor_line
        start = cursor_line
        while start > 0 and line_matches_comment(all_lines[start - 1]):
            if indent_base == "dontchange" and leading_indent(all_lines[start - 1]) != cursor_indent:
                break
            start -= 1
        end = cursor_line
        while end + 1 < len(all_lines) and line_matches_comment(all_lines[end + 1]):
            if indent_base == "dontchange" and leading_indent(all_lines[end + 1]) != cursor_indent:
                break
            end += 1
        return start, end

    # Determine target category / delimiter from cursor line + immediate neighbors
    window_start = max(0, cursor_line - 5)
    window_end = min(len(all_lines) - 1, cursor_line + 5)
    target_category: Optional[str] = None
    if delimiter is None:
        target_category = pick_primary_category(
            all_lines[window_start : window_end + 1],
            cursor_line - window_start,
            language_id,
        )

    def line_matches(line: str) -> bool:
        if not line.strip():
            return False
        if indent_base == "dontchange" and leading_indent(line) != cursor_indent:
            return False
        code_part, comment_part = split_code_and_comment(
            line, language_id, allow_fallback_comments=True
        )
        body = code_part[len(leading_indent(code_part)) :].rstrip()
        if not body or is_scope_boundary_line(body):
            return False
        if delimiter is not None:
            return find_literal_delimiter_in_body(body, delimiter) is not None
        if target_category is not None:
            return any(
                op.category == target_category
                for op in find_operators_in_body(body, language_id)
            )
        return bool(comment_part)

    if not line_matches(all_lines[cursor_line]):
        # If cursor line has a trailing comment, fall back to comment block
        if settings.get("alignComments", True) and line_matches_comment(all_lines[cursor_line]):
            return detect_block_range(all_lines, cursor_line, language_id, settings, mode="comments")
        return cursor_line, cursor_line

    start = cursor_line
    while start > 0 and line_matches(all_lines[start - 1]):
        start -= 1
    end = cursor_line
    while end + 1 < len(all_lines) and line_matches(all_lines[end + 1]):
        end += 1
    return start, end


def align_first_word_in_left(lefts: List[Optional[str]], tab_size: int) -> List[Optional[str]]:
    """Optionally align the second word/identifier in simple declarations."""
    parsed: List[Optional[Tuple[str, str]]] = []
    max_first_w = 0
    matched_count = 0
    for left in lefts:
        if left is None:
            parsed.append(None)
            continue
        m = re.match(r"^(\S+)\s+(.+)$", left)
        if m:
            first, rest = m.group(1), m.group(2).lstrip()
            parsed.append((first, rest))
            max_first_w = max(max_first_w, visual_width(first, tab_size))
            matched_count += 1
        else:
            parsed.append(None)

    if matched_count < 2:
        return lefts

    out: List[Optional[str]] = []
    for orig, parts in zip(lefts, parsed):
        if parts is None:
            out.append(orig)
        else:
            first, rest = parts
            pad = max_first_w - visual_width(first, tab_size) + 1
            out.append(first + (" " * pad) + rest)
    return out


def align_trailing_comments(
    code_lines: List[str],
    comments: List[str],
    settings: Dict[str, Any],
    tab_size: int,
) -> List[str]:
    comment_space = int(settings.get("surroundSpace", {}).get("comment", 2))
    comment_space = max(0, comment_space)

    max_code_w = 0
    has_any = False
    for code, comment in zip(code_lines, comments):
        if comment and code.strip():
            has_any = True
            max_code_w = max(max_code_w, visual_width(code, tab_size))

    if not has_any:
        return [
            (code + (" " + comment if comment else "")).rstrip()
            for code, comment in zip(code_lines, comments)
        ]

    result: List[str] = []
    for code, comment in zip(code_lines, comments):
        if not comment:
            result.append(code)
        elif not code.strip():
            # Comment-only line: preserve original indentation + comment
            result.append(leading_indent(code) + comment if code else comment)
        else:
            pad = (max_code_w - visual_width(code, tab_size)) + comment_space
            result.append(code + (" " * pad) + comment)
    return result


def align_multi_column_delimiter(
    lines: List[str],
    delimiter: str,
    language_id: str,
    settings: Dict[str, Any],
    cursor_rel_idx: int = 0,
    tab_size: int = 4,
) -> List[str]:
    """Align every column separated by `delimiter` (e.g. ',' or '|')."""
    indent_base = settings.get("indentBase", "firstline")
    surround_space = settings.get("surroundSpace", {})
    cat = delimiter_to_category(delimiter)
    raw_sp = surround_space.get(cat, [0, 1] if delimiter == "," else [1, 1])
    left_sp = int(raw_sp[0]) if isinstance(raw_sp, list) and len(raw_sp) >= 1 else 0
    right_sp = int(raw_sp[1]) if isinstance(raw_sp, list) and len(raw_sp) >= 2 else 1

    base_indent = ""
    if indent_base == "firstline" and lines:
        base_indent = leading_indent(lines[0])
    elif indent_base == "activeline" and lines:
        base_indent = leading_indent(lines[max(0, min(cursor_rel_idx, len(lines) - 1))])

    split_rows: List[Tuple[str, List[str], str]] = []
    max_cols = 0
    for line in lines:
        code_part, comment_part = split_code_and_comment(
            line, language_id, allow_fallback_comments=True
        )
        if not line.strip():
            split_rows.append(("", [], ""))
            continue
        orig_indent = leading_indent(code_part)
        line_indent = orig_indent if indent_base == "dontchange" else base_indent
        body = code_part[len(orig_indent) :].rstrip()
        matches = find_all_literal_delimiters(body, delimiter)
        if not matches:
            split_rows.append((line_indent, [body], comment_part))
            continue
        parts: List[str] = []
        pos = 0
        for m in matches:
            parts.append(body[pos : m.start].strip())
            pos = m.end
        parts.append(body[pos:].strip())
        max_cols = max(max_cols, len(parts))
        split_rows.append((line_indent, parts, comment_part))

    if max_cols < 2:
        return lines

    # Compute max visual width of each cell column (except the last trailing column)
    col_widths = [0] * max_cols
    for _, parts, _ in split_rows:
        if len(parts) < 2:
            continue
        for ci, cell in enumerate(parts):
            col_widths[ci] = max(col_widths[ci], visual_width(cell, tab_size))

    code_lines: List[str] = []
    comments: List[str] = []
    for line_indent, parts, comment_part in split_rows:
        comments.append(comment_part)
        if not parts:
            code_lines.append("")
            continue
        if len(parts) < 2:
            code_lines.append(line_indent + parts[0])
            continue

        buf: List[str] = []
        num_delims = len(parts) - 1
        for ci in range(num_delims):
            cell = parts[ci]
            has_next = any(p != "" for p in parts[ci + 1 :])
            if ci == 0 and cell == "":
                # Leading delimiter at start of row (e.g. Markdown table '| ...')
                buf.append(delimiter + (" " * right_sp if has_next else ""))
            elif left_sp < 0 or (delimiter == "," and left_sp == 0):
                pre = " " * max(0, abs(left_sp) - 1) if left_sp < 0 else ""
                pad_after = (col_widths[ci] - visual_width(cell, tab_size)) + right_sp
                buf.append(cell + pre + delimiter + (" " * pad_after if has_next else ""))
            else:
                pad_before = (col_widths[ci] - visual_width(cell, tab_size)) + left_sp
                buf.append(
                    cell
                    + (" " * pad_before)
                    + delimiter
                    + (" " * right_sp if has_next else "")
                )
        if parts[-1]:
            buf.append(parts[-1])
        code_lines.append(line_indent + "".join(buf).rstrip())

    if settings.get("alignComments", True):
        return align_trailing_comments(code_lines, comments, settings, tab_size)
    return [
        (code + (" " + c if c else "")).rstrip()
        for code, c in zip(code_lines, comments)
    ]


def align_lines(
    lines: List[str],
    language_id: str,
    settings: Dict[str, Any],
    mode: str = "auto",
    delimiter: Optional[str] = None,
    cursor_rel_idx: int = 0,
    tab_size: Optional[int] = None,
) -> List[str]:
    """Align a list of lines (without trailing newlines)."""
    if not lines:
        return lines

    eff_tab = int(tab_size or settings.get("tabSize", 4))
    surround_space = settings.get("surroundSpace", {})
    operator_padding = settings.get("operatorPadding", "right")
    indent_base = settings.get("indentBase", "firstline")
    align_first_word = bool(settings.get("alignFirstWord", False))
    align_comments = bool(settings.get("alignComments", True))

    if mode == "comments":
        code_lines: List[str] = []
        comments: List[str] = []
        for line in lines:
            if not line.strip():
                code_lines.append("")
                comments.append("")
                continue
            code_part, comment_part = split_code_and_comment(
                line, language_id, allow_fallback_comments=True
            )
            if not code_part.strip() and comment_part:
                code_lines.append(leading_indent(line))
                comments.append(comment_part)
            else:
                code_lines.append(code_part)
                comments.append(comment_part)
        return align_trailing_comments(code_lines, comments, settings, eff_tab)

    if delimiter in (",", "|"):
        return align_multi_column_delimiter(
            lines, delimiter, language_id, settings, cursor_rel_idx, eff_tab
        )

    target_category: Optional[str] = None
    if delimiter is None:
        target_category = pick_primary_category(lines, cursor_rel_idx, language_id)
        if target_category == "comma":
            return align_multi_column_delimiter(
                lines, ",", language_id, settings, cursor_rel_idx, eff_tab
            )
        if target_category is None:
            if align_comments:
                return align_lines(
                    lines,
                    language_id,
                    settings,
                    mode="comments",
                    cursor_rel_idx=cursor_rel_idx,
                    tab_size=eff_tab,
                )
            return lines

    base_indent = ""
    if indent_base == "firstline":
        for line in lines:
            if line.strip():
                base_indent = leading_indent(line)
                break
    elif indent_base == "activeline":
        active = lines[max(0, min(cursor_rel_idx, len(lines) - 1))]
        base_indent = leading_indent(active)

    parsed_rows: List[Tuple[str, Optional[str], Optional[OpMatch], Optional[str], str]] = []
    # Each entry: (line_indent, left_text_or_raw_body, op_match_or_none, right_text_or_none, comment_part)
    matched_categories: List[str] = []

    for line in lines:
        if not line.strip():
            parsed_rows.append(("", None, None, None, ""))
            continue
        code_part, comment_part = split_code_and_comment(
            line, language_id, allow_fallback_comments=True
        )
        orig_indent = leading_indent(code_part if code_part.strip() else line)
        line_indent = orig_indent if indent_base == "dontchange" else base_indent
        if not code_part.strip() and comment_part:
            parsed_rows.append((orig_indent, "", None, None, comment_part))
            continue

        body = code_part[len(orig_indent) :].rstrip()
        op_match: Optional[OpMatch] = None
        if delimiter is not None:
            op_match = find_literal_delimiter_in_body(body, delimiter)
        else:
            for op in find_operators_in_body(body, language_id):
                if op.category == target_category:
                    op_match = op
                    break

        if op_match is None:
            parsed_rows.append((line_indent, body, None, None, comment_part))
        else:
            left = body[: op_match.start].rstrip()
            right = body[op_match.end :].lstrip()
            matched_categories.append(op_match.category)
            parsed_rows.append((line_indent, left, op_match, right, comment_part))

    if not matched_categories:
        if align_comments and delimiter is None:
            return align_lines(
                lines,
                language_id,
                settings,
                mode="comments",
                cursor_rel_idx=cursor_rel_idx,
                tab_size=eff_tab,
            )
        return lines

    # Optional alignFirstWord
    if align_first_word:
        matched_lefts = [
            left if op is not None else None for _, left, op, _, _ in parsed_rows
        ]
        updated_lefts = align_first_word_in_left(matched_lefts, eff_tab)
        parsed_rows = [
            (ind, new_l if op is not None else old_l, op, right, cmt)
            for (ind, old_l, op, right, cmt), new_l in zip(parsed_rows, updated_lefts)
        ]

    max_left_w = 0
    max_op_w = 0
    for _, left, op, _, _ in parsed_rows:
        if op is not None and left is not None:
            max_left_w = max(max_left_w, visual_width(left, eff_tab))
            max_op_w = max(max_op_w, visual_width(op.text, eff_tab))

    eff_category = target_category or (
        delimiter_to_category(delimiter) if delimiter else matched_categories[0]
    )
    raw_sp = surround_space.get(eff_category, [1, 1])
    if isinstance(raw_sp, list) and len(raw_sp) >= 2:
        left_sp, right_sp = int(raw_sp[0]), int(raw_sp[1])
    elif isinstance(raw_sp, (int, float)):
        left_sp, right_sp = int(raw_sp), int(raw_sp)
    else:
        left_sp, right_sp = 1, 1

    code_lines_out: List[str] = []
    comments_out: List[str] = []

    for line_indent, left, op, right, comment_part in parsed_rows:
        comments_out.append(comment_part)
        if left is None:
            code_lines_out.append("")
            continue
        if op is None:
            code_lines_out.append(line_indent + left if left else line_indent)
            continue

        left_w = visual_width(left, eff_tab)
        op_w = visual_width(op.text, eff_tab)
        right_str = right or ""

        if left_sp < 0:
            pre_op = " " * max(0, abs(left_sp) - 1)
            gap_after = (max_left_w - left_w) + (max_op_w - op_w) + right_sp
            if right_str or comment_part:
                # If trailing comment exists with empty right_str, keep space tidy
                if right_str:
                    aligned = f"{left}{pre_op}{op.text}{' ' * max(0, gap_after)}{right_str}"
                else:
                    aligned = f"{left}{pre_op}{op.text}"
            else:
                aligned = f"{left}{pre_op}{op.text}"
        else:
            pad_left = max_left_w - left_w
            if operator_padding == "left":
                op_pad_left = max_op_w - op_w
                op_pad_right = 0
            else:
                op_pad_left = 0
                op_pad_right = max_op_w - op_w
            before_op = " " * max(0, pad_left + left_sp + op_pad_left)
            after_op = " " * max(0, op_pad_right + right_sp)
            if right_str:
                aligned = f"{left}{before_op}{op.text}{after_op}{right_str}"
            else:
                aligned = f"{left}{before_op}{op.text}"

        code_lines_out.append(line_indent + aligned)

    if align_comments:
        return align_trailing_comments(code_lines_out, comments_out, settings, eff_tab)
    return [
        (code + (" " + c if c else "")).rstrip()
        for code, c in zip(code_lines_out, comments_out)
    ]


def collect_available_delimiters(
    lines: List[str], language_id: str
) -> List[str]:
    """Discover operators/delimiters present in the lines for targeted Code Actions."""
    found: List[str] = []
    for line in lines:
        code_part, _ = split_code_and_comment(line, language_id, allow_fallback_comments=True)
        body = code_part[len(leading_indent(code_part)) :].rstrip()
        for op in find_operators_in_body(body, language_id):
            if op.text not in found:
                found.append(op.text)
        # Also detect '|' if used for markdown tables / union types / pipes
        outside = quote_aware_positions(body)
        for idx, ch in enumerate(body):
            if outside[idx] and ch == "|":
                prev_ch = body[idx - 1] if idx > 0 else ""
                next_ch = body[idx + 1] if idx + 1 < len(body) else ""
                if prev_ch != "|" and next_ch not in ("|", "="):
                    if "|" not in found:
                        found.append("|")
                    break
    return found


def compute_alignment_edit(
    text: str,
    language_id: str,
    rng: Dict[str, Any],
    settings: Dict[str, Any],
    mode: str = "auto",
    delimiter: Optional[str] = None,
    tab_size: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """Compute an LSP TextEdit for the given text and range, or None if unchanged."""
    line_sep = "\r\n" if "\r\n" in text else "\n"
    raw_lines = text.splitlines()
    if not raw_lines:
        return None

    start_line = rng["start"]["line"]
    end_line = rng["end"]["line"]
    start_char = rng["start"]["character"]
    end_char = rng["end"]["character"]

    # If selection ends at column 0 of a subsequent line, don't include that trailing line
    if end_line > start_line and end_char == 0:
        end_line -= 1

    start_line = max(0, min(start_line, len(raw_lines) - 1))
    end_line = max(start_line, min(end_line, len(raw_lines) - 1))

    is_empty_selection = start_line == end_line and start_char == end_char
    if is_empty_selection or start_line == end_line:
        blk_start, blk_end = detect_block_range(
            raw_lines,
            start_line,
            language_id,
            settings,
            mode=mode,
            delimiter=delimiter,
        )
        cursor_rel_idx = start_line - blk_start
    else:
        blk_start, blk_end = start_line, end_line
        cursor_rel_idx = 0

    block = raw_lines[blk_start : blk_end + 1]
    aligned = align_lines(
        block,
        language_id,
        settings,
        mode=mode,
        delimiter=delimiter,
        cursor_rel_idx=cursor_rel_idx,
        tab_size=tab_size,
    )

    if aligned == block:
        return None

    return {
        "range": {
            "start": {"line": blk_start, "character": 0},
            "end": {"line": blk_end, "character": utf16_len(raw_lines[blk_end])},
        },
        "newText": line_sep.join(aligned),
    }


def has_trailing_comments_in_range(
    text: str, language_id: str, rng: Dict[str, Any], settings: Dict[str, Any]
) -> bool:
    raw_lines = text.splitlines()
    if not raw_lines:
        return False
    start_line = max(0, min(rng["start"]["line"], len(raw_lines) - 1))
    end_line = max(start_line, min(rng["end"]["line"], len(raw_lines) - 1))
    if end_line > start_line and rng["end"]["character"] == 0:
        end_line -= 1
    if start_line == end_line:
        start_line, end_line = detect_block_range(
            raw_lines, start_line, language_id, settings, mode="comments"
        )
    count = 0
    for line in raw_lines[start_line : end_line + 1]:
        code_part, comment_part = split_code_and_comment(
            line, language_id, allow_fallback_comments=True
        )
        if comment_part and code_part.strip():
            count += 1
    return count >= 2


class BetterAlignLanguageServer:
    def __init__(self) -> None:
        self.documents: Dict[str, Dict[str, Any]] = {}
        self.settings: Dict[str, Any] = copy.deepcopy(DEFAULT_SETTINGS)

    def handle_request(self, msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        method = msg.get("method")
        msg_id = msg.get("id")
        params = msg.get("params") or {}

        if method == "initialize":
            init_opts = params.get("initializationOptions")
            if init_opts:
                self.settings = normalize_settings(init_opts)
            return self._ok(
                msg_id,
                {
                    "capabilities": {
                        "textDocumentSync": {
                            "openClose": True,
                            "change": 2,  # Incremental
                        },
                        "codeActionProvider": True,
                        "documentRangeFormattingProvider": bool(
                            self.settings.get("enableRangeFormatting", True)
                        ),
                        "documentFormattingProvider": bool(
                            self.settings.get("enableDocumentFormatting", False)
                        ),
                    },
                    "serverInfo": {
                        "name": "better-align-lsp",
                        "version": "0.1.0",
                    },
                },
            )

        if method == "initialized":
            return None

        if method == "shutdown":
            return self._ok(msg_id, None)

        if method == "exit":
            sys.exit(0)

        if method == "workspace/didChangeConfiguration":
            if "settings" in params:
                self.settings = normalize_settings(params.get("settings"))
            return None

        if method == "textDocument/didOpen":
            doc = params.get("textDocument") or {}
            uri = doc.get("uri")
            if uri:
                self.documents[uri] = {
                    "text": doc.get("text", ""),
                    "languageId": doc.get("languageId", ""),
                    "version": doc.get("version", 0),
                }
            return None

        if method == "textDocument/didChange":
            doc = params.get("textDocument") or {}
            uri = doc.get("uri")
            if uri and uri in self.documents:
                text = self.documents[uri]["text"]
                for change in params.get("contentChanges") or []:
                    text = apply_content_change(text, change)
                self.documents[uri]["text"] = text
                if "version" in doc:
                    self.documents[uri]["version"] = doc["version"]
            return None

        if method == "textDocument/didClose":
            doc = params.get("textDocument") or {}
            uri = doc.get("uri")
            if uri:
                self.documents.pop(uri, None)
            return None

        if method == "textDocument/codeAction":
            return self._ok(msg_id, self._handle_code_action(params))

        if method == "textDocument/rangeFormatting":
            return self._ok(msg_id, self._handle_range_formatting(params))

        if method == "textDocument/formatting":
            return self._ok(msg_id, self._handle_document_formatting(params))

        if msg_id is not None:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        return None

    def _ok(self, msg_id: Any, result: Any) -> Optional[Dict[str, Any]]:
        if msg_id is None:
            return None
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    def _make_action(
        self, title: str, kind: str, uri: str, edit: Dict[str, Any]
    ) -> Dict[str, Any]:
        return {
            "title": title,
            "kind": kind,
            "edit": {"changes": {uri: [edit]}},
        }

    def _handle_code_action(self, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        doc = params.get("textDocument") or {}
        uri = doc.get("uri")
        rng = params.get("range")
        if not uri or uri not in self.documents or not rng:
            return []

        entry = self.documents[uri]
        text = entry["text"]
        language_id = entry.get("languageId", "")
        only = (params.get("context") or {}).get("only")
        action_kind = "refactor.rewrite"
        if isinstance(only, list) and only:
            if "refactor.rewrite" in only:
                action_kind = "refactor.rewrite"
            elif "refactor" in only:
                action_kind = "refactor"
            elif "quickfix" in only:
                action_kind = "quickfix"
        actions: List[Dict[str, Any]] = []

        auto_edit = compute_alignment_edit(
            text, language_id, rng, self.settings, mode="auto"
        )
        if auto_edit is not None:
            actions.append(
                self._make_action(
                    "Better Align: Align", action_kind, uri, auto_edit
                )
            )

        if has_trailing_comments_in_range(text, language_id, rng, self.settings):
            cmt_edit = compute_alignment_edit(
                text, language_id, rng, self.settings, mode="comments"
            )
            if cmt_edit is not None:
                actions.append(
                    self._make_action(
                        "Better Align: Align Comments Only",
                        action_kind,
                        uri,
                        cmt_edit,
                    )
                )

        # Offer explicit per-delimiter actions for delimiters found in the active lines
        raw_lines = text.splitlines()
        if raw_lines:
            s_line = max(0, min(rng["start"]["line"], len(raw_lines) - 1))
            e_line = max(s_line, min(rng["end"]["line"], len(raw_lines) - 1))
            if e_line > s_line and rng["end"]["character"] == 0:
                e_line -= 1
            sample_start = max(0, s_line - 2)
            sample_end = min(len(raw_lines) - 1, e_line + 2)
            delims = collect_available_delimiters(
                raw_lines[sample_start : sample_end + 1], language_id
            )
            for delim in delims[:5]:
                delim_edit = compute_alignment_edit(
                    text,
                    language_id,
                    rng,
                    self.settings,
                    mode="delimiter",
                    delimiter=delim,
                )
                if delim_edit is not None and delim_edit != auto_edit:
                    actions.append(
                        self._make_action(
                            f"Better Align: Align by '{delim}'",
                            action_kind,
                            uri,
                            delim_edit,
                        )
                    )

        return actions

    def _handle_range_formatting(self, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not self.settings.get("enableRangeFormatting", True):
            return []
        doc = params.get("textDocument") or {}
        uri = doc.get("uri")
        rng = params.get("range")
        if not uri or uri not in self.documents or not rng:
            return []
        options = params.get("options") or {}
        tab_size = options.get("tabSize")
        entry = self.documents[uri]
        edit = compute_alignment_edit(
            entry["text"],
            entry.get("languageId", ""),
            rng,
            self.settings,
            mode="auto",
            tab_size=tab_size,
        )
        return [edit] if edit is not None else []

    def _handle_document_formatting(self, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not self.settings.get("enableDocumentFormatting", False):
            return []
        doc = params.get("textDocument") or {}
        uri = doc.get("uri")
        if not uri or uri not in self.documents:
            return []
        entry = self.documents[uri]
        raw_lines = entry["text"].splitlines()
        if not raw_lines:
            return []
        options = params.get("options") or {}
        tab_size = options.get("tabSize")
        rng = {
            "start": {"line": 0, "character": 0},
            "end": {
                "line": len(raw_lines) - 1,
                "character": utf16_len(raw_lines[-1]),
            },
        }
        edit = compute_alignment_edit(
            entry["text"],
            entry.get("languageId", ""),
            rng,
            self.settings,
            mode="auto",
            tab_size=tab_size,
        )
        return [edit] if edit is not None else []


def read_lsp_message(stream: Any) -> Optional[Dict[str, Any]]:
    headers: Dict[str, str] = {}
    while True:
        line_bytes = stream.readline()
        if not line_bytes:
            return None
        line = line_bytes.decode("ascii", errors="replace").strip()
        if line == "":
            break
        if ":" in line:
            key, val = line.split(":", 1)
            headers[key.strip().lower()] = val.strip()

    content_length = int(headers.get("content-length", "0"))
    if content_length <= 0:
        return None
    body = stream.read(content_length)
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def write_lsp_message(stream: Any, payload: Dict[str, Any]) -> None:
    encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii")
    stream.write(header)
    stream.write(encoded)
    stream.flush()


def main() -> None:
    server = BetterAlignLanguageServer()
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    while True:
        try:
            msg = read_lsp_message(stdin)
            if msg is None:
                break
            response = server.handle_request(msg)
            if response is not None:
                write_lsp_message(stdout, response)
        except SystemExit:
            raise
        except Exception as exc:
            # Log to stderr; avoid crashing the LSP stdio loop on malformed input
            sys.stderr.write(f"[better-align-lsp] error: {exc}\n")
            sys.stderr.flush()


if __name__ == "__main__":
    main()
