"""Verify generated files and apply the documentation's MDX style policy."""

import argparse
from pathlib import Path
import subprocess
import sys

from gitbook_spacing import check_sources, spacing_issues
from mintlify_check import check_pages, lint, report
from sync_to_mintlify import Converter, identify_site


def errors_in(issues) -> int:
    return sum(not issue.warning for issue in issues)


def check_edits(converter: Converter, base: str) -> bool:
    """Web3 Association permits existing issues, with no increases per edited page."""
    root = converter.root
    source = converter.site.source
    revision = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", base + "^{commit}"],
        cwd=root, text=True,
    ).strip()
    paths = subprocess.check_output(
        ["git", "diff", "--name-only", "-z", "--diff-filter=ACMR", revision,
         "--", source + "/"], cwd=root, text=True,
    ).split("\0")
    changed = [
        p for p in paths if p.endswith(".md") and Path(p).name != "SUMMARY.md"
    ]
    if not changed:
        print("No edited Web3 Association Markdown pages to lint.")
        return True
    success = True

    def previous(rel):
        old = subprocess.run(
            ["git", "show", f"{revision}:{rel}"], cwd=root, capture_output=True, encoding="utf-8"
        )
        return old.stdout if old.returncode == 0 else None

    for path in changed:
        rel = converter.md_rel_to_mdx_rel(path.removeprefix(source + "/"), {})
        for shown, checker, text in (
            (rel, lint, (root / rel).read_text(encoding="utf-8")),
            (path, spacing_issues, (root / path).read_text(encoding="utf-8")),
        ):
            issues = checker(text)
            report(Path(shown), issues, warn=True)
            old = previous(shown)
            added = errors_in(issues) - (errors_in(checker(old)) if old is not None else 0)
            if added > 0:
                print(f"{shown} has {added} new style errors.")
                success = False
    return success


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path.cwd())
    parser.add_argument("--base", help="Compare Web3 Association edits with this Git revision")
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        converter = Converter(root, identify_site(root))
        if not converter.sync(check=True):
            return 1
        if converter.site.association:
            if args.base:
                return 0 if check_edits(converter, args.base) else 1
            print("Web3 Association sync only. Supply --base to lint edited pages.")
            return 0
        sources_ok = check_sources(root, converter.site.source)
        return int(check_pages([root]) or not sources_ok)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
