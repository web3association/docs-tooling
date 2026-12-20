#!/usr/bin/env bash
# Publish the two validated trees together. Never merge output back into main.
set -euo pipefail

output=$(cd "$1" && pwd)
commit=$(git rev-parse HEAD)
remote=$(git ls-remote --heads origin refs/heads/main 'refs/heads/publish/*')
tip() {
    awk -v ref="refs/heads/$1" '$2 == ref { print $1 }' <<< "$remote"
}
if [[ $(tip main) != "$commit" ]]; then
    echo "main has moved. Skipping this build."
    exit 0
fi

export GIT_AUTHOR_NAME='github-actions[bot]'
export GIT_AUTHOR_EMAIL='41898282+github-actions[bot]@users.noreply.github.com'
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
refs=()
for site in gitbook mintlify; do
    branch="publish/$site"
    parent=$(tip "$branch")
    if [[ -n "$parent" ]]; then
        git fetch --no-tags origin "refs/heads/$branch"
        [[ $(git rev-parse FETCH_HEAD) == "$parent" ]] || exit 1
        if [[ $(git show -s --format=%s "$parent") != "Generate $site from "* ]]; then
            echo "Unexpected edit on $branch. Review before publishing." >&2
            exit 1
        fi
    fi
    export GIT_INDEX_FILE="$output/$site.index"
    git read-tree --empty
    git --work-tree="$output/$site" add --force --all -- .
    tree=$(git write-tree)
    if [[ -n "$parent" && $(git rev-parse "$parent^{tree}") == "$tree" ]]; then
        continue
    fi
    next=$(git commit-tree "$tree" ${parent:+-p "$parent"} -m "Generate $site from $commit")
    refs+=("$next:refs/heads/$branch")
done

if (( ${#refs[@]} )); then
    git push --atomic origin "${refs[@]}"
fi
