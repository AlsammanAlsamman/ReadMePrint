from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pypandoc
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

MATH_KEYWORDS_PATTERN = re.compile(r"\b(?:beta|chi|logit|log|exp|stat|se)\b")
KEYCAP_DIGIT_PATTERN = re.compile(r"([0-9])\uFE0F?\u20E3")
EMOJI_PATTERN = re.compile(
    "["
    "\U0001F300-\U0001F5FF"
    "\U0001F600-\U0001F64F"
    "\U0001F680-\U0001F6FF"
    "\U0001F700-\U0001F77F"
    "\U0001F780-\U0001F7FF"
    "\U0001F800-\U0001F8FF"
    "\U0001F900-\U0001F9FF"
    "\U0001FA00-\U0001FAFF"
    "]",
    flags=re.UNICODE,
)

SYMBOL_REPLACEMENTS = {
    "✅": "OK",
    "→": "->",
    "×": "\\times",
    "│": "|",
    "▼": "v",
    "├──": "|-",
    "└──": "`-",
}

# Tracks which input files have been converted so we can skip them on re-runs.
MANIFEST_FILENAME = ".converted_manifest.json"


def looks_like_math(expr: str) -> bool:
    text = expr.strip()
    if not text:
        return False

    # Reject code / paths / URLs / glob patterns up front
    if "`" in text:                          # inline code
        return False
    if "://" in text:                        # URLs
        return False
    if "/" in text or "\\\\" in text:       # file paths
        return False
    if text.startswith(("**/", "./", "../", "/")):
        return False
    # Reject if it looks like a file name (has a known code extension)
    if re.search(r"\.[a-z]{1,4}$", text.split()[-1], re.IGNORECASE):
        return False

    if any(marker in text for marker in ("\\", "_", "^", "{", "}", "β", "χ", "×")):
        return True

    lowered = text.lower()
    if MATH_KEYWORDS_PATTERN.search(lowered):
        return True

    if re.search(r"[A-Za-z]\s*[=+\-*/><]\s*[A-Za-z0-9]", text):
        return True

    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\s+[A-Za-z0-9_{}\\^]+)*", text):
        return " " not in text or "_" in text

    return False


def replace_inline_math(line: str) -> str:
    # Skip lines that already contain inline math delimiters
    if re.search(r"\$[^$\n]+\$", line):
        return line

    pattern = re.compile(r"(?<!\])\(([^()\n]+)\)")

    def repl(match: re.Match[str]) -> str:
        expr = match.group(1)
        if looks_like_math(expr):
            return f"${expr.strip()}$"
        return match.group(0)

    return pattern.sub(repl, line)


def _fix_empty_links(line: str) -> str:
    """Replace [](url) empty-text links with a readable filename label.

    Pandoc renders `[](url)` as an invisible hyperlink, so content like
    'Read [](file:///path/to/file.py#10-50), lines 10 to 50' becomes
    'Read , lines 10 to 50' in the Word output.  We turn them into
    '`filename.py`' code spans instead.
    """
    def repl(m: re.Match[str]) -> str:
        url = m.group(1)
        # Strip any line/anchor fragment (e.g. #10-1)
        path_part = re.sub(r"#.*$", "", url)
        # Extract the final filename component
        filename = path_part.rstrip("/").rsplit("/", 1)[-1]
        if not filename:
            return url  # fallback: show raw URL
        return f"`{filename}`"

    return re.sub(r"\[\]\(([^)]+)\)", repl, line)


def normalize_non_text(line: str) -> str:
    normalized = KEYCAP_DIGIT_PATTERN.sub(r"\1.", line)

    for source, target in SYMBOL_REPLACEMENTS.items():
        normalized = normalized.replace(source, target)

    normalized = _fix_empty_links(normalized)
    normalized = EMOJI_PATTERN.sub("", normalized)
    normalized = re.sub(r"\s{2,}", " ", normalized)
    return normalized.rstrip()


def convert_text(content: str) -> str:
    lines = content.splitlines()
    output: list[str] = []
    index = 0
    in_display_math = False   # inside an existing $$…$$ block
    in_code_fence = False     # inside a ```…``` code block

    while index < len(lines):
        current = normalize_non_text(lines[index])

        # Track code fences — never touch content inside them
        if re.match(r"^\s*```", current):
            in_code_fence = not in_code_fence
            output.append(current)
            index += 1
            continue

        if in_code_fence:
            output.append(current)
            index += 1
            continue

        # Track existing $$…$$ display math blocks
        if current.strip() == "$$":
            in_display_math = not in_display_math
            output.append(current)
            index += 1
            continue

        if in_display_math:
            # Inside a display math block — pass through unchanged
            output.append(current)
            index += 1
            continue

        # Custom [  …  ] block → $$ … $$
        if current.strip() == "[":
            block: list[str] = []
            index += 1

            while index < len(lines) and lines[index].strip() != "]":
                line = normalize_non_text(lines[index])
                if re.fullmatch(r"\s*=+\s*", line):
                    block.append("=")
                else:
                    block.append(line)
                index += 1

            if index < len(lines) and lines[index].strip() == "]":
                output.append("$$")
                output.extend(block)
                output.append("$$")
                index += 1
                continue

            output.append(current)
            output.extend(block)
            continue

        output.append(replace_inline_math(current))
        index += 1

    return "\n".join(output) + ("\n" if content.endswith("\n") else "")


# ---------------------------------------------------------------------------
# Word (.docx) export  — uses pandoc for proper equation rendering
# ---------------------------------------------------------------------------

_PANDOC_READY: bool | None = None  # cached availability flag


def _ensure_pandoc() -> bool:
    """Return True if pandoc is available (downloading it once if needed)."""
    global _PANDOC_READY
    if _PANDOC_READY is not None:
        return _PANDOC_READY
    try:
        pypandoc.get_pandoc_version()
        _PANDOC_READY = True
    except OSError:
        print("  pandoc not found — downloading (one-time, ~100 MB)...")
        try:
            pypandoc.download_pandoc()
            _PANDOC_READY = True
        except Exception as exc:
            print(f"  WARNING: Could not download pandoc: {exc}")
            _PANDOC_READY = False
    return _PANDOC_READY


def _add_page_field(run) -> None:
    """Insert a dynamic Word PAGE field in the given run."""
    fld_char_begin = OxmlElement("w:fldChar")
    fld_char_begin.set(qn("w:fldCharType"), "begin")

    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = " PAGE "

    fld_char_end = OxmlElement("w:fldChar")
    fld_char_end.set(qn("w:fldCharType"), "end")

    run._r.append(fld_char_begin)
    run._r.append(instr_text)
    run._r.append(fld_char_end)


def _add_page_numbers_to_docx(docx_path: Path) -> None:
    """Append centered page numbers to the footer of each section."""
    doc = Document(str(docx_path))
    for section in doc.sections:
        footer = section.footer
        paragraph = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Replace any existing footer text with a dynamic page number field.
        paragraph.clear()
        paragraph.add_run("Page ")
        _add_page_field(paragraph.add_run())

    doc.save(str(docx_path))


def convert_to_docx(md_text: str, dest: Path) -> None:
    """Convert Markdown (with $…$ / $$…$$ math) to a .docx Word document.

    Uses pandoc when available so that LaTeX equations are rendered as
    native Word OMML equations rather than raw LaTeX strings.
    """
    if not _ensure_pandoc():
        raise RuntimeError(
            "pandoc is required for .docx export but could not be installed.\n"
            "Please install pandoc from https://pandoc.org/installing.html and re-run."
        )

    pypandoc.convert_text(
        md_text,
        to="docx",
        format="markdown+tex_math_dollars+tex_math_single_backslash",
        outputfile=str(dest),
        extra_args=[
            "--standalone",
        ],
    )

    # Add dynamic page numbers after pandoc writes the document.
    _add_page_numbers_to_docx(dest)


# ---------------------------------------------------------------------------
# Manifest helpers
# ---------------------------------------------------------------------------

def _load_manifest(output_dir: Path) -> set[str]:
    manifest_path = output_dir / MANIFEST_FILENAME
    if manifest_path.exists():
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return set(data.get("converted", []))
    return set()


def _save_manifest(output_dir: Path, converted: set[str]) -> None:
    manifest_path = output_dir / MANIFEST_FILENAME
    manifest_path.write_text(
        json.dumps({"converted": sorted(converted)}, indent=2),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Batch processing
# ---------------------------------------------------------------------------

def process_folder(input_dir: Path, output_dir: Path, force: bool, docx: bool) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    already_converted = _load_manifest(output_dir)
    newly_converted: set[str] = set()

    md_files = sorted(input_dir.glob("*.md"))
    if not md_files:
        print(f"No .md files found in {input_dir}")
        return

    for md_file in md_files:
        key = md_file.name

        if not force and key in already_converted:
            print(f"  SKIP (already converted): {key}")
            continue

        print(f"  Converting: {key}")
        original = md_file.read_text(encoding="utf-8")
        converted_text = convert_text(original)

        # Write converted Markdown
        md_dest = output_dir / key
        md_dest.write_text(converted_text, encoding="utf-8")
        print(f"    -> Markdown : {md_dest}")

        # Optionally write Word document
        if docx:
            docx_dest = output_dir / (md_file.stem + ".docx")
            convert_to_docx(converted_text, docx_dest)
            print(f"    -> Word     : {docx_dest}")

        newly_converted.add(key)

    all_converted = already_converted | newly_converted
    _save_manifest(output_dir, all_converted)

    print(f"\nDone. {len(newly_converted)} file(s) converted, "
          f"{len(already_converted) - (len(already_converted) - len(already_converted & newly_converted))} skipped.")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Convert all Markdown files in INPUT_DIR and write results to OUTPUT_DIR. "
            "Already-converted files are skipped unless --force is used."
        )
    )
    parser.add_argument(
        "input_dir",
        type=Path,
        nargs="?",
        default=Path("input"),
        help="Folder containing source .md files (default: ./input)",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=Path("output"),
        help="Folder for converted output files (default: ./output)",
    )
    parser.add_argument(
        "--docx",
        action="store_true",
        help="Also produce a .docx Word document for each file",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-convert files even if they were previously converted",
    )
    args = parser.parse_args()

    if not args.input_dir.exists():
        raise FileNotFoundError(f"Input directory not found: {args.input_dir}")

    process_folder(args.input_dir, args.output_dir, force=args.force, docx=args.docx)


if __name__ == "__main__":
    main()
