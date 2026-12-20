# Documentation tooling

One converter and one style checker serve the GitBook and Mintlify repositories in the Web3 Association organisation. Topics using the original layout keep its GitBook source, generated Mintlify files and publishing configuration on `main`. The GitHub Action only checks files. It never writes to a topic's branch.

## Generic Markdown topics

For a topic with `navigation.md` and `content/`, run the pinned version of
`python3.11 /path/to/docs-tooling/build_sites.py build` in the topic root.
Use a fresh output path. The command validates navigation and local links,
stages GitBook and Mintlify together for the existing checks and exports
separate `gitbook/` and `mintlify/` trees. The topic workflow retains them as
an artifact. Keep source edits on the topic branch.

The GitBook settings preserve root or space redirects. In
`publishing/gitbook/layout.json`, `fragments` preserves section anchors,
`images` records width, left alignment and attached labels by filename,
`cards` and `embeds` list standalone link targets and `spaceBefore` maps
page paths to paragraph prefixes needing extra spacing. All are optional.
The Mintlify template supplies branding and redirects. Navigation comes
from the Markdown table of contents.

Only the trusted main-branch publishing job should run `bash tools/publish.sh build`.
It checks the remote main revision, skips unchanged outputs and pushes both
updated trees atomically. Review unexpected branch tips before retrying.
During migration seed both branches from a checked artifact and switch the
services before merging the source change.

## Original layout

Use Python 3.11 and Git. All scripts use only the Python standard library. Clone this repository once alongside the topic checkouts.

```sh
git clone https://github.com/web3association/docs-tooling.git
cd economy2-tax
python3 ../docs-tooling/check.py
```

Edit Markdown in the directory mapped by `gitbook-docs.yaml`. Update `SUMMARY.md` when changing navigation. Run these commands from the topic checkout.

```sh
python3 ../docs-tooling/sync_to_mintlify.py
python3 ../docs-tooling/check.py
git status --short
git diff
```

Review new files as well as changes and commit the source and output together. Both commands accept the topic directory as a positional argument if the checkouts live elsewhere. To check generated files alone without writing, run `python3 ../docs-tooling/sync_to_mintlify.py --check`.

Generation updates MDX, images and the navigation in the existing `docs.json`. Keep the site settings in that file. GitBook drops empty lines when it imports Markdown, so write a spacer paragraph as a `<br>` line with one empty line on each side. GitBook stores it as a paragraph holding a line break and writes it back as `<br>`, so the source stays the same whether a page changes here or in the GitBook editor. Generation turns spacers and repeated empty lines into one empty line outside code blocks, because `section-spacing.css` adds the visible gap in Mintlify. Old MDX files in the managed directories listed in [sites.py](sites.py) are removed. Most sites also remove stale files directly under `images/`. Contributors and Web3 Association copy all source assets and retain separately maintained images.

## Verification

The [action](action.yml) runs on Ubuntu after the topic's workflow checks out the topic. Each workflow pins the action to a full commit SHA. Use that revision locally to reproduce a specific check.

- A difference in generated files fails the check. Regenerate locally and review the diff.
- The check also reads the GitBook source. Repeated empty lines and spacers written other than as `<br>`, or without an empty line on each side, are errors. A heading or bold label with no spacer before it is a warning. A GitBook export can bring back repeated empty lines: replace them with `<br>` before regenerating.
- Style errors fail the check. Warnings are advisory. To check individual MDX pages or directories and see advisory warnings, run `python3 ../docs-tooling/mintlify_check.py --warn path/to/page.mdx`.
- Web3 Association has a separate policy for existing style issues. For pull requests, each edited Markdown page must have no more errors than its base version. New pages must have none. Run `python3 ../docs-tooling/check.py --base origin/main` locally with the base revision available. Pushes without a base revision check synchronisation only.

## Change the tools

Run `python3 -m unittest -v` from this repository. Before updating a topic's pin, run the new version against its checkout and review any output differences. Changing this repository alone leaves deployed topics on their existing versions.

The site definitions match the title and content directory in the single-space GitBook configuration. This distinguishes the two Governance sites. If the mapping changes, update the definition and tests together. Only list generated page directories as managed roots.
