"""Verify generated files and apply the resource's MDX style policy."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from sync_to_mintlify import Converter, identify_site

LINTER = Path(__file__).resolve().with_name("mintlify_check.pl")


def error_count(path: Path, *, report: bool) -> int:
    result = subprocess.run(
        ["perl", str(LINTER), "--warn", str(path)], capture_output=True, text=True
    )
    errors = sum(line.startswith("  ERROR ") for line in result.stdout.splitlines())
    if result.returncode != int(errors > 0) or not result.stdout:
        raise ValueError(f"Could not lint {path} {result.stderr or result.stdout}")
    if report:
        print(result.stdout, end="")
    return errors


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
    with tempfile.TemporaryDirectory() as tmp:
        previous = Path(tmp) / "previous.mdx"
        for path in changed:
            rel = converter.md_rel_to_mdx_rel(path.removeprefix(source + "/"), {})
            current_errors = error_count(root / rel, report=True)
            old = subprocess.run(
                ["git", "show", f"{revision}:{rel}"], cwd=root, capture_output=True
            )
            base_errors = 0
            if old.returncode == 0:
                previous.write_bytes(old.stdout)
                base_errors = error_count(previous, report=False)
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
        return subprocess.call(["perl", str(LINTER), "--warn", "."], cwd=root)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
