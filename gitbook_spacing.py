"""Check spacer paragraphs in GitBook source pages.

GitBook drops empty lines when it imports Markdown, so a spacer paragraph is written as a `<br>` line
with one empty line before and after it. GitBook stores that as a paragraph holding a line break and
writes it back out as `<br>`, so the source stays the same in both directions.
"""

from pathlib import Path
import re

from mintlify_check import Issue, is_bold_label, report

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
BREAK = re.compile(r"\s*<br\s*/?>\s*", re.I)
HEADING = re.compile(r"#{1,6}\s")
OPEN_BLOCK = re.compile(r"\{%\s*(hint|tabs|tab|stepper|step|columns|column|expandable|code|updates|update)\b")
CLOSE_BLOCK = re.compile(r"\{%\s*end")


def spacing_issues(text: str) -> list[Issue]:
    """Report empty-line runs, malformed spacers and headings or labels without a spacer."""
    lines = text.removesuffix("\n").split("\n") if text else []
    start = 0
    if lines and lines[0] == "---" and "---" in lines[1:]:
        start = lines.index("---", 1) + 1
    issues: list[Issue] = []
    fence = ""
    gap = 0
    nested = 0
    titled = seen = spaced = False
    last_break = 0
    for i in range(start, len(lines)):
        line, n = lines[i], i + 1
        if fence:
            opening = FENCE.match(line)
            if opening and opening[1][0] == fence[0] and len(opening[1]) >= len(fence):
                fence = ""
            continue
        if not line.strip():
            gap += 1
            continue
        if gap > 1:
            issues.append(Issue(n - gap, f"{gap} empty lines in a row: GitBook drops them, "
                                         "so write a spacer as a <br> line"))
        before, gap = gap, 0
        stripped = line.strip()
        if BREAK.fullmatch(line):
            if stripped != "<br>":
                issues.append(Issue(n, "write the spacer as <br>, the form GitBook writes back"))
            if not seen:
                issues.append(Issue(n, "leading <br> spacer at the start of the body"))
            elif spaced:
                issues.append(Issue(n, "repeated <br> spacer; use at most one"))
            elif not before or (i + 1 < len(lines) and lines[i + 1].strip()):
                issues.append(Issue(n, "a <br> spacer needs one empty line before and after it"))
            spaced = True
            last_break = n
            continue
        if CLOSE_BLOCK.match(stripped):
            nested = max(nested - 1, 0)
        top = not nested and not line.startswith((" ", "\t"))
        if top and not titled and line.startswith("# "):
            titled, seen, spaced = True, False, False
            continue
        if top and seen and not spaced and (HEADING.match(line) or is_bold_label(line)):
            kind = "heading" if HEADING.match(line) else "bold label"
            issues.append(Issue(n, f"{kind} has no <br> spacer before it", True))
        if OPEN_BLOCK.match(stripped) and not CLOSE_BLOCK.search(stripped[2:]):
            nested += 1
        opening = FENCE.match(line)
        if opening:
            fence = opening[1]
        seen, spaced = True, False
    if spaced:
        issues.append(Issue(last_break, "trailing <br> spacer at the end of the page"))
    elif gap > 1:
        issues.append(Issue(len(lines) - gap + 1, f"{gap} empty lines in a row at the end of the page"))
    return issues


def source_pages(root: Path, source: str) -> list[Path]:
    return sorted(p for p in (root / source).rglob("*.md") if p.name != "SUMMARY.md")


def check_sources(root: Path, source: str, pages: list[Path] | None = None) -> bool:
    """Print issues for each GitBook source page. Return False when any page has an error."""
    errors = warnings = 0
    checked = pages if pages is not None else source_pages(root, source)
    for page in checked:
        issues = spacing_issues(page.read_text(encoding="utf-8"))
        report(page.relative_to(root), issues, warn=True)
        count = sum(issue.warning for issue in issues)
        warnings += count
        errors += len(issues) - count
    print(f"{len(checked)} GitBook source page(s) checked: {errors} error(s), {warnings} warning(s)")
    return errors == 0
