"""Check generated MDX pages against the shared publishing rules."""

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import re
import sys


CONNECTIONS = "Connections to related resources"
STRUCTURAL = {
    "Overview", "Foreword and disclaimers", CONNECTIONS, "Glossary", "Sources and further reading",
}
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
RETIRED = re.compile(
    r"(?:^|[/.])(?:treasuries\.io|contributors\.org|web3economy\.io)(?:[/:)\s]|$)"
    r"|app\.gitbook\.com/"
)
APPROVED = re.compile(
    r"^https?://(?:[a-z0-9-]+\.)*(?:economy2\.org|politics2\.org|web3treasuries\.org)(?:[/:?#]|$)"
    r"|^https?://docs\.(?:nationalism\.io|contributionism\.io)(?:[/:?#]|$)"
)
RELATED = re.compile(
    r"economy2|politics2|web3treasuries|treasuries\.io|nationalism\.io|contributionism\.io"
    r"|contributors\.org|web3economy|gitbook"
)
LINK = re.compile(r'\]\((https?://[^)\s]+)\)|href="(https?://[^"]+)"')
SPACER = re.compile(r"&nbsp;|&#x20;|&#160;|[\u200b\u200c\ufeff\u00a0]|^\s*\u200d+\s*$")


@dataclass(frozen=True)
class Issue:
    line: int
    message: str
    warning: bool = False


def metadata(text: str, issues: list[Issue]) -> tuple[str, int]:
    """Return the title and the zero-based index of the first line after frontmatter."""
    match = FRONTMATTER.match(text)
    if not match:
        issues.append(Issue(1, "no frontmatter (title and description belong in it)"))
        return "", 0
    header = match[1]

    def field(key: str) -> str:
        found = re.search(rf'^{key}:[ \t]*"?(.*?)"?[ \t]*$', header, re.M)
        return found[1] if found else ""

    title = field("title")
    description = field("description")
    if not title:
        issues.append(Issue(1, "frontmatter has no title"))
    if title and not field("url"):
        if title in STRUCTURAL:
            if description:
                issues.append(Issue(2, f'"{title}" is a structural page and takes no description'))
        elif not description:
            issues.append(Issue(2, "missing description"))
        elif not description.endswith("."):
            issues.append(Issue(2, "description must end with a full stop"))
    return title, match[0].count("\n")


def lint(text: str) -> list[Issue]:
    """Report page issues in source order, ignoring fenced code blocks."""
    issues = []
    title, start = metadata(text, issues)
    lines = text.removesuffix("\n").split("\n") if text else []
    if lines and not lines[-1].strip():
        issues.append(Issue(len(lines), "page ends with an empty line"))
    if start and len(lines) > start + 1 and not lines[start + 1]:
        issues.append(Issue(start + 2, "body starts with more than one empty line"))

    in_code = False
    for i in range(start, len(lines)):
        line = lines[i]
        n = i + 1
        if re.match(r"^\s*(```|~~~)", line):
            in_code = not in_code
            continue
        if in_code:
            continue

        if not line and i > start + 1 and not lines[i - 1] and lines[i - 2]:
            issues.append(Issue(n, "more than one empty line in a row"))
        if re.fullmatch(r"[ \t]+", line):
            issues.append(Issue(n, "blank line holds spaces or tabs"))
        if SPACER.search(line):
            issues.append(Issue(n, "spacer entity or character (&nbsp; &#x20; zero-width) "
                                  "instead of a truly empty line"))
        if re.fullmatch(r"\s*<br\s*/?>\s*", line, re.I):
            issues.append(Issue(n, "<br> used as a spacer"))
        if line.startswith("# "):
            issues.append(Issue(n, "H1 in the body; the page title belongs in frontmatter"))
        if re.match(r"^##\s+\*\*", line):
            issues.append(Issue(n, "bold H2 heading"))
        label = re.match(r"^\*\*[^*].*\*\*:?\s*$", line) and not re.match(
            r"^\*\*[^*]*\*\*[^*\s]", line
        )
        if (line.startswith("## ") or label) and i > start and lines[i - 1]:
            kind = "bold label" if label else "H2"
            issues.append(Issue(n, f"{kind} needs an empty line before it"))

        prose = re.sub(r"`[^`]*`", "", line)
        prose = re.sub(r"\]\([^)]*\)", "]()", prose)
        prose = re.sub(r"<[^>]*>", "", prose)
        if re.search("[‘’“”]", prose):
            issues.append(Issue(n, "curly quote or apostrophe; use straight ' and \""))
        if re.search(r"\S - \S", prose):
            issues.append(Issue(n, "spaced hyphen used as a dash; use a comma, colon or unspaced em-dash", True))
        if re.search(r" — |\S —\S|\S— \S", prose):
            issues.append(Issue(n, "spaced em-dash; use an unspaced em-dash", True))
        if re.search(r"\b(?:this|the) resource\b", prose, re.I):
            issues.append(Issue(n, '"this resource" / "the resource": write about the subject directly', True))
        if title != CONNECTIONS and re.search(r"\b(?:Politics2|Economy2)\b", prose):
            issues.append(Issue(n, 'Politics2/Economy2 named outside "Connections to related resources"'))

        for match in LINK.finditer(line):
            url = match[1] or match[2]
            if RETIRED.search(url):
                issues.append(Issue(n, f"link to a retired or unpublished host: {url}"))
            elif RELATED.search(url) and not APPROVED.match(url):
                issues.append(Issue(n, f"link outside the approved resource domains: {url}"))
        if "{%" in line or ".gitbook/assets" in line:
            issues.append(Issue(n, "GitBook syntax left in an MDX page"))
        if re.search(r"\]\((?!https?:)[^)]*\.mdx?(?:#[^)]*)?\)", line):
            issues.append(Issue(n, "relative .md link; use a root-relative route such as /group/page"))
    return issues


def raise_walk_error(error: OSError) -> None:
    raise error


def pages(targets: list[Path]) -> list[Path]:
    files = set()
    for target in targets:
        if not target.is_dir():
            files.add(target)
            continue
        for base, dirs, names in os.walk(target, onerror=raise_walk_error):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {"images", "node_modules"}]
            files.update(Path(base) / f for f in names if f.endswith(".mdx"))
    return sorted(files, key=str)


def report(path: Path, issues: list[Issue], warn: bool) -> None:
    visible = [issue for issue in issues if warn or not issue.warning]
    if visible:
        print(path)
        for issue in visible:
            level = "warn " if issue.warning else "ERROR"
            print(f"  {level} line {issue.line}: {issue.message}")


def check_pages(targets: list[Path], *, warn: bool = True) -> int:
    files = pages(targets)
    errors = warnings = 0
    for path in files:
        issues = lint(path.read_text(encoding="utf-8"))
        report(path, issues, warn)
        count = sum(issue.warning for issue in issues)
        warnings += count
        errors += len(issues) - count
    suffix = f", {warnings} warning(s)" if warn else ""
    print(f"{len(files)} file(s) checked: {errors} error(s){suffix}")
    return int(errors > 0)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--warn", action="store_true", help="Also show advisory warnings")
    parser.add_argument("targets", nargs="*", type=Path, default=[Path(".")])
    args = parser.parse_args()
    try:
        return check_pages(args.targets, warn=args.warn)
    except (OSError, UnicodeError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
