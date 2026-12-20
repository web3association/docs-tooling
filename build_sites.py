"""Export a generic Markdown topic to two complete publishing trees."""

import argparse
from html import escape
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import unquote

from gitbook_spacing import FENCE, spacing_issues
from sync_to_mintlify import Converter, identify_site


def summary(text, pages, fragments):
    remaining = set(pages)
    result = []
    for line in text.splitlines():
        entry = re.fullmatch(r"(\s*[*-]) \[(.+?)\]\(content/(.+\.md)\)", line)
        if entry:
            bullet, title, path = entry.groups()
            if path not in remaining:
                raise ValueError(f"Missing or duplicate page: {path}")
            remaining.remove(path)
            if f"# {title}" not in pages[path].splitlines():
                raise ValueError(f"Navigation title differs from {path}")
            target = "README.md" if path == "overview.md" else path
            line = f"{bullet[:-1]}* [{title}]({target})"
        elif line.startswith("## "):
            fragment = fragments.get(line[3:])
            if fragment:
                line += f' <a href="#{fragment}" id="{fragment}"></a>'
        elif re.fullmatch(r"\s*[-*] \[.+\]\(https?://.+\)", line):
            line = line.replace("- [", "* [", 1)
        elif line and not line.startswith("# "):
            raise ValueError(f"Unexpected navigation line: {line}")
        result.append(line)
    if remaining:
        raise ValueError(f"Missing from navigation: {sorted(remaining)}")
    return "\n".join(result) + "\n"


def gitbook_page(root, path, pages, layout):
    content = root / "content"
    parent = (content / path).parent
    text = pages[path]
    lines = text.splitlines(keepends=True)
    # Reuse the checker so fences and nested blocks have the same spacing rules.
    before = tuple(layout.get("spaceBefore", {}).get(path, []))
    positions = {i for i, line in enumerate(lines) if line.startswith(before)}
    for issue in spacing_issues(text):
        if not issue.warning:
            continue
        index = issue.line - 1
        # Keep a standalone label together with its preceding illustration.
        if index >= 2 and lines[index].startswith("**") and lines[index - 2].startswith("!["):
            name = unquote(lines[index - 2].strip().rsplit("/", 1)[-1].removesuffix(")"))
            if layout.get("images", {}).get(name, {}).get("attachLabel"):
                index -= 2
        positions.add(index)
    for i in sorted(positions, reverse=True):
        lines.insert(i, "<br>\n\n")

    def link(match):
        image, label, target = match.groups()
        if target.startswith(("https://", "http://", "mailto:", "#")):
            return match[0]
        file, separator, anchor = target.partition("#")
        dest = (parent / unquote(file)).resolve()
        if image:
            name = dest.relative_to(root / "assets/images").as_posix()
            if not dest.is_file() or "/" in name:
                raise ValueError(f"Invalid image in {path}: {target}")
            options = layout.get("images", {}).get(name, {})
            prefix = "../" * (len(Path(path).parts) - 1)
            width = f' width="{int(options["width"])}"' if "width" in options else ""
            figure = (f'<figure><img src="{prefix}.gitbook/assets/{escape(name)}" '
                      f'alt="{escape(label)}"{width}><figcaption></figcaption></figure>')
            return f'<div align="left">{figure}</div>' if options.get("left") else figure
        if dest.is_dir():
            dest /= "README.md"
        if dest.relative_to(content).as_posix() not in pages:
            raise ValueError(f"Broken link in {path}: {target}")
        if dest == content / "overview.md":
            return f'[{label}]({file.removesuffix("overview.md")}README.md{separator}{anchor})'
        return match[0]

    fence = ""
    result = []
    for line in lines:
        marker = FENCE.match(line)
        if marker:
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence):
                fence = ""
        elif not fence:
            line = re.sub(r"(!?)\[([^\]]*)\]\(([^)]+)\)", link, line)
            standalone = re.fullmatch(r"\[.+?\]\(([^)]+)\)\n?", line)
            if standalone:
                url = standalone[1]
                if url in layout.get("cards", []):
                    line = f'{{% content-ref url="{url}" %}}\n{line.rstrip()}\n{{% endcontent-ref %}}\n'
                elif url in layout.get("embeds", []):
                    line = f'{{% embed url="{url}" %}}\n'
        result.append(line)
    return "".join(result)


def build(root, output):
    if output.exists():
        raise ValueError("Choose a new output directory")
    content = root / "content"
    settings = root / "publishing"
    config = settings / "gitbook"
    layout = json.loads((config / "layout.json").read_text())
    pages = {p.relative_to(content).as_posix(): p.read_text() for p in content.rglob("*.md")}
    if "overview.md" not in pages or {"README.md", "SUMMARY.md"} & pages.keys():
        raise ValueError("Use overview.md and reserve README.md and SUMMARY.md for GitBook")
    with TemporaryDirectory() as temp:
        site = Path(temp).resolve()
        shutil.copy(config / "gitbook-docs.yaml", site)
        definition = identify_site(site)
        book = site / definition.source
        book.mkdir()
        for folder, dest in [(config, site), (config / "space", book)]:
            if (folder / ".gitbook.yaml").exists():
                shutil.copy(folder / ".gitbook.yaml", dest)
        nav = summary((root / "navigation.md").read_text(), pages, layout.get("fragments", {}))
        (book / "SUMMARY.md").write_text(nav)
        for path in pages:
            page = book / ("README.md" if path == "overview.md" else path)
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(gitbook_page(root, path, pages, layout))
        if (root / "assets/images").exists():
            shutil.copytree(root / "assets/images", book / ".gitbook/assets")

        # Stage the usual combined checkout for the shared converter and checks.
        gitbook_files = list(site.iterdir())
        shutil.copytree(settings / "mintlify", site, dirs_exist_ok=True)
        Converter(site, definition).sync(check=False)
        subprocess.run([sys.executable, Path(__file__).with_name("check.py"), site], check=True)
        for item in site.iterdir():
            target = output / ("gitbook" if item in gitbook_files else "mintlify")
            target.mkdir(parents=True, exist_ok=True)
            shutil.move(item, target / item.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    build(args.root.resolve(), args.output.resolve())
