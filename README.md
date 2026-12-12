# Documentation tooling

One converter and one style checker serve the GitBook and Mintlify repositories in the Web3 Association organisation. Each resource keeps its GitBook source, generated Mintlify files and publishing configuration on `main`. The GitHub Action only checks files. It never writes to a resource branch.

## Work locally

Use Python 3.11 and Git. All scripts use only the Python standard library. Clone this repository once alongside the resource checkouts.

```sh
git clone https://github.com/web3association/docs-tooling.git
cd tax
python3 ../docs-tooling/check.py
```

Edit Markdown in the directory mapped by `gitbook-docs.yaml`. Update `SUMMARY.md` when changing navigation. Run these commands from the resource checkout.

```sh
python3 ../docs-tooling/sync_to_mintlify.py
python3 ../docs-tooling/check.py
git status --short
git diff
```

Review new files as well as changes and commit the source and output together. Both commands accept the resource directory as a positional argument if the checkouts live elsewhere. To check generated files alone without writing, run `python3 ../docs-tooling/sync_to_mintlify.py --check`.

Generation updates MDX, images and the navigation in the existing `docs.json`. Keep the site settings in that file. GitBook saves each spacer paragraph as three empty lines. Generation reduces these to one empty line outside code blocks, because `section-spacing.css` adds the visible gap in Mintlify, and the check rejects repeated empty lines. Old MDX files in the managed directories listed in [sites.py](sites.py) are removed. Most sites also remove stale files directly under `images/`. Contributors and Web3 Association copy all source assets and retain separately maintained images.

## Verification

The [action](action.yml) runs on Ubuntu after the resource workflow checks out the resource. Each workflow pins the action to a full commit SHA. Use that revision locally to reproduce a specific check.

- A difference in generated files fails the check. Regenerate locally and review the diff.
- Style errors fail the check. Warnings are advisory. To check individual MDX pages or directories and see advisory warnings, run `python3 ../docs-tooling/mintlify_check.py --warn path/to/page.mdx`.
- Web3 Association has a separate policy for existing style issues. For pull requests, each edited Markdown page must have no more errors than its base version. New pages must have none. Run `python3 ../docs-tooling/check.py --base origin/main` locally with the base revision available. Pushes without a base revision check synchronisation only.

## Change the tools

Run `python3 -m unittest -v` from this repository. Before updating a resource's pin, run the new version against its checkout and review any output differences. Changing this repository alone leaves deployed resources on their existing versions.

The site definitions match the title and content directory in the single-space GitBook configuration. This distinguishes the two Governance sites. If the mapping changes, update the definition and tests together. Only list generated page directories as managed roots.
