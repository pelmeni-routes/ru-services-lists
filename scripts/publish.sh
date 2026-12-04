#!/usr/bin/env bash
# usage: scripts/publish.sh DIR
# Puts the contents of DIR as the only commit of the orphan branch "release" and
# force-pushes it to origin, unless origin/release already has the same tree.
# DIR must have manifest.json and its signature manifest.json.sig.
# Then writes the time of this build to the orphan branch "status" (file last-build.txt), also when release is unchanged.
# Run from the repository checkout.
set -euo pipefail
dir=$(cd "$1" && pwd)
for f in manifest.json manifest.json.sig; do
  [ -f "$dir/$f" ] || { echo "$dir/$f is missing, not publishing" >&2; exit 1; }
done
idx=$(mktemp -u)
trap 'rm -f "$idx"' EXIT
git fetch -q origin '+refs/heads/release:refs/remotes/origin/release' 2>/dev/null || true
gitdir=$(git rev-parse --absolute-git-dir)
src=$(git rev-parse HEAD)
tree=$(cd "$dir" && GIT_DIR=$gitdir GIT_WORK_TREE=$dir GIT_INDEX_FILE=$idx git add -Af . &&
       GIT_DIR=$gitdir GIT_INDEX_FILE=$idx git write-tree)
status() {
  blob=$(printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$src" | git hash-object -w --stdin)
  st=$(printf '100644 blob %s\tlast-build.txt\n' "$blob" | git mktree)
  git push -q -f origin "$(git -c user.name=lists-bot -c user.email=lists-bot@example.invalid \
    commit-tree "$st" -m "Build from $src"):refs/heads/status"
}
old=$(git rev-parse -q --verify 'refs/remotes/origin/release^{tree}' || true)
if [ "$tree" = "$old" ]; then
  echo "release unchanged (tree $tree)"
  status
  exit 0
fi
commit=$(git -c user.name=lists-bot -c user.email=lists-bot@example.invalid \
  commit-tree "$tree" -m "Build from $src")
git push -q -f origin "$commit:refs/heads/release"
echo "published $commit (tree $tree)"
status
