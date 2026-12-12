"""Verify generated files and apply the resource's MDX style policy."""

import argparse
from pathlib import Path
import subprocess
import sys

from mintlify_check import check_pages, lint, report
from sync_to_mintlify import Converter, identify_site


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
    for path in changed:
        rel = converter.md_rel_to_mdx_rel(path.removeprefix(source + "/"), {})
        issues = lint((root / rel).read_text(encoding="utf-8"))
        report(Path(rel), issues, warn=True)
        current_errors = sum(not issue.warning for issue in issues)
        old = subprocess.run(
            ["git", "show", f"{revision}:{rel}"], cwd=root, capture_output=True, encoding="utf-8"
        )
        previous = lint(old.stdout) if old.returncode == 0 else []
        base_errors = sum(not issue.warning for issue in previous)
        if current_errors > base_errors:
            print(f"{rel} has {current_errors - base_errors} new style errors.")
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
        return check_pages([root])
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
