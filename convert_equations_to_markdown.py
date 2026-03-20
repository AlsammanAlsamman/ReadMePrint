from __future__ import annotations

import argparse
import re
from pathlib import Path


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


def looks_like_math(expr: str) -> bool:
    text = expr.strip()
    if not text:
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
    pattern = re.compile(r"(?<!\])\(([^()\n]+)\)")

    def repl(match: re.Match[str]) -> str:
        expr = match.group(1)
        if looks_like_math(expr):
            return f"${expr.strip()}$"
        return match.group(0)

    return pattern.sub(repl, line)


def normalize_non_text(line: str) -> str:
    normalized = KEYCAP_DIGIT_PATTERN.sub(r"\1.", line)

    for source, target in SYMBOL_REPLACEMENTS.items():
        normalized = normalized.replace(source, target)

    normalized = EMOJI_PATTERN.sub("", normalized)
    normalized = re.sub(r"\s{2,}", " ", normalized)
    return normalized.rstrip()


def convert_text(content: str) -> str:
    lines = content.splitlines()
    output: list[str] = []
    index = 0

    while index < len(lines):
        current = normalize_non_text(lines[index])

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


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert custom equation markers in Markdown to standard math delimiters."
    )
    parser.add_argument("input", type=Path, help="Input Markdown file path")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Output Markdown path (default: overwrite input if --inplace is used)",
    )
    parser.add_argument(
        "--inplace",
        action="store_true",
        help="Overwrite the input file",
    )
    args = parser.parse_args()

    input_path = args.input
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    if args.inplace and args.output is not None:
        raise ValueError("Use either --inplace or --output, not both.")

    if not args.inplace and args.output is None:
        args.output = input_path.with_name(f"{input_path.stem}.converted{input_path.suffix}")

    destination = input_path if args.inplace else args.output
    if destination is None:
        raise ValueError("Output path could not be determined.")

    converted = convert_text(input_path.read_text(encoding="utf-8"))
    destination.write_text(converted, encoding="utf-8")

    print(f"Converted file written to: {destination}")


if __name__ == "__main__":
    main()
