"""Small offline fixtures for the publishing command and the GitHub check."""

import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from check import check_edits
from gitbook_spacing import check_sources
from mintlify_check import lint
from sites import SITES, identify_site
from sync_to_mintlify import Converter


class TestSync(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def fixture(self, repo):
        site = next(s for s in SITES if s.repository == repo)
        (self.root / "gitbook-docs.yaml").write_text(
            f"site:\n  title: {site.title}\n  structure:\n    - type: space\n"
            f"      content:\n        directory: ./{site.source}\n"
        )
        (self.root / "docs.json").write_text('{"theme":"mint","redirects":[]}')
        src = self.root / site.source
        src.mkdir(exist_ok=True)
        (src / "README.md").write_text("# Overview\n\nFirst paragraph.\n")
        (src / "SUMMARY.md").write_text("## About\n\n* [Overview](README.md)\n")
        converter = Converter(self.root, identify_site(self.root))
        self.assertEqual(converter.site.repository, repo)
        return converter

    def test_networks_and_organisations_share_the_gitbook_directory(self):
        networks = self.fixture("economy2-networks")
        self.assertIn("how-transfers-work", networks.site.managed_roots)
        self.assertEqual(networks.site.spreadsheet_label, "Open the comparison spreadsheet")
        organisations = self.fixture("economy2-organisations")
        self.assertEqual(networks.source, organisations.source)
        self.assertIn("ownership-and-control", organisations.site.managed_roots)
        self.assertFalse(organisations.site.spreadsheet_label)

    def test_profiles_and_home_pages(self):
        for site in SITES:
            with self.subTest(repo=site.repository):
                c = self.fixture(site.repository)
                text, _ = c.build_desired_outputs()
                self.assertIn(site.home + ".mdx", text)
                if not site.association:
                    self.assertEqual(site.home, "overview")

    def test_gitbook_spacers_become_single_empty_lines(self):
        c = self.fixture("economy2-tax")
        (c.source / "README.md").write_text(
            "# Overview\n\nFirst.\n\n\n\n## Section\n\nText.\n\n\n\n**Label**\n\n"
            "```\ncode\n\n\nmore\n```\n"
        )
        text, _ = c.build_desired_outputs()
        page = text["overview.mdx"]
        self.assertIn("First.\n\n## Section\n\nText.\n\n**Label**", page)
        self.assertIn("code\n\n\nmore", page)
        self.assertEqual(lint(page), [])

    def test_br_spacers_match_empty_lines(self):
        c = self.fixture("economy2-tax")
        outputs = []
        for gap in ("\n\n", "<br>\n\n"):
            (c.source / "README.md").write_text(
                f"# Overview\n\nFirst.\n\n{gap}## Section\n\nText with a<br>break.\n"
            )
            outputs.append(c.build_desired_outputs()[0]["overview.mdx"])
        self.assertEqual(outputs[0], outputs[1])
        self.assertIn("a<br />break", outputs[1])

    def test_source_spacing_check(self):
        c = self.fixture("economy2-tax")
        (c.source / "README.md").write_text("# Overview\n\nFirst.\n\n\n\n## Section\n")
        self.assertFalse(check_sources(c.root, c.site.source))
        (c.source / "README.md").write_text("# Overview\n\nFirst.\n\n<br>\n\n## Section\n")
        self.assertTrue(check_sources(c.root, c.site.source))

    def test_unknown_site(self):
        (self.root / "gitbook-docs.yaml").write_text("site: {}")
        with self.assertRaises(ValueError):
            identify_site(self.root)

    def test_sync_check_and_cleanup(self):
        c = self.fixture("economy2-tax")
        (c.source / "SUMMARY.md").write_text(
            '* [Overview](README.md)\n## Details <a id="background"></a>\n* [Detail](old.md)\n'
        )
        (c.source / "old.md").write_text("# Detail\n\n[Home](README.md)\n")
        self.assertFalse(c.sync(check=True))
        self.assertFalse((self.root / "overview.mdx").exists())
        c.sync(check=False)
        self.assertTrue(c.sync(check=True))
        cfg = json.loads((self.root / "docs.json").read_text())
        self.assertEqual(cfg["theme"], "mint")
        self.assertEqual(
            cfg["navigation"],
            {"pages": ["overview", {"group": "Details", "pages": ["background/old"]}]},
        )
        page = self.root / "background/old.mdx"
        self.assertIn("[Home](/overview)", page.read_text())
        stale = page.with_name("stale.mdx")
        stale.write_text("old")
        page.write_text("wrong")
        self.assertFalse(c.sync(check=True))
        self.assertTrue(stale.exists())
        self.assertEqual(page.read_text(), "wrong")
        c.sync(check=False)
        self.assertFalse(stale.exists())
        self.assertTrue(c.sync(check=True))

    def test_asset_names_and_bytes(self):
        c = self.fixture("economy2-tax")
        c.assets.mkdir(parents=True)
        (c.assets / "A B.PNG").write_bytes(b"image")
        (c.source / "README.md").write_text(
            '# Overview\n\n<figure><img src=".gitbook/assets/A%20B.PNG" alt="Test">'
            '<figcaption></figcaption></figure>\n'
        )
        c.sync(check=False)
        image = self.root / "images/A-B.png"
        self.assertEqual(image.read_bytes(), b"image")
        image.write_bytes(b"changed")
        self.assertFalse(c.sync(check=True))

    def test_contributors_keeps_static_assets(self):
        c = self.fixture("web3treasuries-contributors")
        favicon = self.root / "images/favicon.png"
        favicon.parent.mkdir()
        favicon.write_bytes(b"icon")
        c.sync(check=False)
        self.assertEqual(favicon.read_bytes(), b"icon")

    def test_outside_route_rejected_before_writes(self):
        c = self.fixture("economy2-tax")
        (c.source / "SUMMARY.md").write_text('## Group <a id="../escape"></a>\n* [Page](p.md)\n')
        (c.source / "p.md").write_text("# Page\n")
        with self.assertRaises(ValueError):
            c.sync(check=False)
        self.assertFalse((self.root / "overview.mdx").exists())

    def test_association_compares_each_edited_page(self):
        c = self.fixture("web3association")
        c.sync(check=False)

        def git(*args):
            subprocess.run(["git", *args], cwd=self.root, check=True)

        git("init", "-q")
        git("add", ".")
        git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "Base")
        for body, expected in [("New paragraph.", True), ("## **Bold**", False)]:
            (c.source / "README.md").write_text(f"# Overview\n\n{body}\n")
            c.sync(check=False)
            self.assertEqual(check_edits(c, "HEAD"), expected)


if __name__ == "__main__":
    unittest.main()
