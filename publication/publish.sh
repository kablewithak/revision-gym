#!/usr/bin/env bash
set -euo pipefail
# Explicitly bind this workflow to the approved destination, not an arbitrary URL.
[[ "${HF_SPACE_ID:-}" == 'KaboKableMolefe/revision-observatory' ]] || { echo 'STOP: HF_SPACE_ID is missing or does not match the approved Space'; exit 1; }
[[ -n "${HF_TOKEN:-}" ]] || { echo 'STOP: HF_TOKEN is missing'; exit 1; }
root="$(cd "$(dirname "$0")" && pwd)"
expected='f532dadcb953738136457db6af2034802433215d763feb33f0222f47608242ae'
[[ "$(sha256sum "$root/index.html" | cut -d' ' -f1)" == "$expected" ]] || { echo 'STOP: release candidate hash mismatch'; exit 1; }
grep -qx 'sdk: static' "$root/README.md"
grep -qx 'app_file: index.html' "$root/README.md"
if grep -q 'app_build_command' "$root/README.md"; then echo 'STOP: unexpected HF build command'; exit 1; fi
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cat > "$work/askpass" <<'ASK'
#!/usr/bin/env bash
case "$1" in
  *Username*) printf '%s\n' 'KaboKableMolefe' ;;
  *Password*) printf '%s\n' "$HF_TOKEN" ;;
  *) exit 1 ;;
esac
ASK
chmod 700 "$work/askpass"
export GIT_ASKPASS="$work/askpass" GIT_TERMINAL_PROMPT=0
# Do not put a token in the remote URL or persist credentials.
export GIT_CONFIG_NOSYSTEM=1
export GIT_CONFIG_GLOBAL=/dev/null
export LC_ALL=C
remote="https://huggingface.co/spaces/$HF_SPACE_ID"
target="$work/space"
git -c credential.helper= clone --branch main --single-branch "$remote" "$target"
git -C "$target" config core.autocrlf false
git -C "$target" config user.name 'REVISION publication CI'
git -C "$target" config user.email 'github-actions[bot]@users.noreply.github.com'
# Fail rather than silently replace/delete files in a different or nonblank Space.
while IFS= read -r -d '' path; do
  case "$path" in README.md|index.html|.gitattributes) ;; *) echo "STOP: unexpected existing Space file: $path"; exit 1 ;; esac
done < <(git -C "$target" ls-files -z)
cp "$root/index.html" "$target/index.html"
cp "$root/README.md" "$target/README.md"
# Preserve existing HF attributes and append an explicit byte-preservation rule.
touch "$target/.gitattributes"
if ! grep -qxF 'index.html -text' "$target/.gitattributes"; then printf '\nindex.html -text\n' >> "$target/.gitattributes"; fi
git -C "$target" add -- .gitattributes README.md index.html
[[ "$(git -C "$target" show :index.html | sha256sum | cut -d' ' -f1)" == "$expected" ]] || { echo 'STOP: staging changed approved bytes'; exit 1; }
if ! git -C "$target" diff --cached --quiet; then
  git -C "$target" commit -m "Publish REVISION Observatory (${GITHUB_SHA:-manual})"
  git -C "$target" -c credential.helper= push origin HEAD:main
else
  echo 'Approved publication already present.'
fi
head="$(git -C "$target" rev-parse HEAD)"
remote_head="$(git -C "$target" -c credential.helper= ls-remote origin refs/heads/main | cut -f1)"
[[ "$head" == "$remote_head" ]] || { echo 'STOP: remote commit mismatch'; exit 1; }
[[ "$(git -C "$target" show HEAD:index.html | sha256sum | cut -d' ' -f1)" == "$expected" ]] || { echo 'STOP: committed HTML hash mismatch'; exit 1; }
echo "PASS: HF main commit $head; approved HTML SHA256 $expected"
echo "Space: https://huggingface.co/spaces/$HF_SPACE_ID"
