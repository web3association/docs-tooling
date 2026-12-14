"""Check generated MDX pages against the shared publishing rules."""

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit


# The page linking each topic to its related topics. Its earlier title is still accepted.
CONNECTIONS = ("Connections to related topics", "Connections to related resources")
STRUCTURAL = {
    "Overview", "Foreword and disclaimers", *CONNECTIONS, "Glossary", "Sources and further reading",
}
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
RETIRED_DOMAINS = ("treasuries.io", "web3economy.io")
APPROVED_DOMAINS = ("economy2.org", "politics2.org", "web3treasuries.org")
APPROVED_HOSTS = ("docs.nationalism.io", "docs.contributionism.io", "docs.contributors.org")
RESOURCE_DOMAINS = (
    *APPROVED_DOMAINS,
    "nationalism.io",
    "contributionism.io",
    "contributors.org",
)
LINK = re.compile(r'\]\((https?://[^)\s]+)\)|href="(https?://[^"]+)"')
SPACER = re.compile(r"&nbsp;|&#x20;|&#160;|[\u200b\u200c\ufeff\u00a0]|^\s*\u200d+\s*$")
BOLD_LINK = re.compile(r"\[(\*\*|__)(?=\S)(?:(?:(?!\1).)*?\S)?\1\]\([^)\s]+\)")
BOLD_SPAN = re.compile(r"(\*\*|__)(?=\S)(?:(?:(?!\1).)*?\S)?\1")


@dataclass(frozen=True)
class Issue:
    line: int
    message: str
    warning: bool = False


def host_matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def url_issue(url: str) -> str | None:
    """Return an error message if a resource URL targets a retired or unapproved host."""
    host = (urlsplit(url).hostname or "").lower()
    if not host:
        return None
    if host == "app.gitbook.com" or host.endswith(".gitbook.com"):
        return f"link to a retired or unpublished host: {url}"
    if any(host_matches(host, domain) for domain in RETIRED_DOMAINS):
        return f"link to a retired or unpublished host: {url}"
    if host in APPROVED_HOSTS or any(host_matches(host, domain) for domain in APPROVED_DOMAINS):
        return None
    if any(host_matches(host, domain) for domain in RESOURCE_DOMAINS):
        return f"link outside the approved resource domains: {url}"
    return None


def is_bold_label(line: str) -> bool:
    """Return True when a top-level line is a standalone bold label or linked bold source title."""
    s = line.strip()
    if not s or ("**" not in s and "__" not in s):
        return False
    pos = 0
    n = len(s)
    has_bold = False
    while pos < n:
        while pos < n and s[pos].isspace():
            pos += 1
        if pos >= n:
            break
        match = BOLD_LINK.match(s, pos) or BOLD_SPAN.match(s, pos)
        if match:
            has_bold = True
            pos = match.end()
            continue
        if s[pos:] == ":" and has_bold:
            return True
        return False
    return has_bold


def check_prose_style(line_no: int, text: str, issues: list[Issue]) -> None:
    if re.search("[‘’“”]", text):
        issues.append(Issue(line_no, "curly quote or apostrophe; use straight ' and \""))
    if re.search(r"\S - \S", text):
        issues.append(Issue(line_no, "spaced hyphen used as a dash; use a comma, colon or unspaced em-dash", True))
    dash_text = re.sub(r"(?<=\|)[ \t]+—[ \t]+(?=\|)", " ", text)
    if re.search(r" — |\S —\S|\S— \S", dash_text):
        issues.append(Issue(line_no, "spaced em-dash; use an unspaced em-dash", True))


def metadata(text: str, issues: list[Issue]) -> tuple[str, int]:
    """Return the title and the zero-based index of the first line after frontmatter."""
    match = FRONTMATTER.match(text)
    if not match:
        issues.append(Issue(1, "no frontmatter (title and description belong in it)"))
        return "", 0
    header = match[1]

    def field(key: str) -> tuple[str, int]:
        found = re.search(rf'^{key}:[ \t]*"?(.*?)"?[ \t]*$', header, re.M)
        if not found:
            return "", 0
        line_no = header[:found.start()].count("\n") + 2
        return found[1], line_no

    title, title_line = field("title")
    description, desc_line = field("description")
    url, url_line = field("url")
    if not title:
        issues.append(Issue(1, "frontmatter has no title"))
    else:
        check_prose_style(title_line, title, issues)
    if description:
        check_prose_style(desc_line, description, issues)
    if url:
        reason = url_issue(url)
        if reason:
            issues.append(Issue(url_line, reason))
    if title and not url:
        if title in STRUCTURAL:
            if description:
                issues.append(Issue(desc_line or 2, f'"{title}" is a structural page and takes no description'))
        elif not description:
            issues.append(Issue(2, "missing description"))
        elif not description.endswith("."):
            issues.append(Issue(desc_line or 2, "description must end with a full stop"))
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
        if re.match(r"^#{3,6}\s+", line):
            issues.append(Issue(n, "use plain H2 headings instead of H3-H6"))
        if re.match(r"^##\s+\*\*", line):
            issues.append(Issue(n, "bold H2 heading"))
        label = not line.startswith((" ", "\t")) and is_bold_label(line)
        if (line.startswith("## ") or label) and i > start and lines[i - 1]:
            kind = "bold label" if label else "H2"
            issues.append(Issue(n, f"{kind} needs an empty line before it"))

        prose = re.sub(r"`[^`]*`", "", line)
        prose = re.sub(r"\]\([^)]*\)", "]()", prose)
        prose = re.sub(r"<[^>]*>", "", prose)
        check_prose_style(n, prose, issues)
        if re.search(r"\b(?:this|the) resource\b", prose, re.I):
            issues.append(Issue(n, '"this resource" / "the resource": write about the subject directly', True))
        if title not in CONNECTIONS and re.search(r"\b(?:Politics2|Economy2)\b", prose):
            issues.append(Issue(n, 'Politics2/Economy2 named outside "Connections to related topics"'))

        for match in LINK.finditer(line):
            url = match[1] or match[2]
            reason = url_issue(url)
            if reason:
                issues.append(Issue(n, reason))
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
