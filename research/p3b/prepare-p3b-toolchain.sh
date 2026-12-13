#!/usr/bin/env bash
# Acquire P3b build inputs on macOS, in a disposable Linux/amd64 container.
# No SDK build, target execution, host mounts, credentials or deployment.
set -euo pipefail

SDK_COMMIT=6dfb63e80473652badecb1bbe56897a884fd0733
PLATFORM=linux/amd64
BASE_IMAGE=${BASE_IMAGE:-ubuntu:24.04}
if [[ $# -gt 1 || ${1:-} == --help || ${1:-} == -h ]]; then
    printf 'Usage: bash %s [new-output-directory]\n' "$0"
    printf 'Requires a running local Docker engine with linux/amd64 support.\n'
    exit 0
fi
command -v docker >/dev/null || { echo 'Docker CLI is required (start Docker Desktop or Colima first).' >&2; exit 1; }
# Do not send the acquisition to an accidentally selected remote Docker host.
# DOCKER_CONTEXT takes precedence over DOCKER_HOST in the Docker CLI.
if [[ -n ${DOCKER_CONTEXT:-} ]]; then
    endpoint=$(docker context inspect "$DOCKER_CONTEXT" --format '{{.Endpoints.docker.Host}}')
elif [[ -n ${DOCKER_HOST:-} ]]; then
    endpoint=$DOCKER_HOST
else
    endpoint=$(docker context inspect "$(docker context show)" --format '{{.Endpoints.docker.Host}}')
fi
case "$endpoint" in unix://*) ;; *) echo "Refusing non-local Docker endpoint: $endpoint" >&2; exit 1;; esac
docker info >/dev/null 2>&1 || { echo 'Docker daemon is unavailable.' >&2; exit 1; }

out=${1:-"$PWD/p3b-inputs-$(date -u +%Y%m%dT%H%M%SZ)"}
# Create a NEW directory; never replace an existing bundle.
mkdir -- "$out"
out=$(cd -- "$out" && pwd -P)
tmp=$(mktemp -d "$out/.work.XXXXXXXX")
container="p3b-acquire-$(basename "$tmp" | tr -cd '[:alnum:]')-$$"
imported=''
cleanup() {
    local rc=$?
    trap - EXIT
    docker rm -f "$container" >/dev/null 2>&1 || true
    if [[ -n "$imported" ]]; then docker image rm "$imported" >/dev/null 2>&1 || true; fi
    rm -rf -- "$tmp"
    if [[ $rc -ne 0 ]]; then echo "Acquisition failed (exit $rc); see $out/acquisition.log if present." >&2; fi
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "[1/4] Pulling $BASE_IMAGE for $PLATFORM"
docker pull --platform "$PLATFORM" "$BASE_IMAGE"
base_id=$(docker image inspect --format '{{.Id}}' "$BASE_IMAGE")
base_digest=$(docker image inspect --format '{{join .RepoDigests ","}}' "$BASE_IMAGE")
[[ -n "$base_digest" ]] || { echo 'Missing immutable base image digest.' >&2; exit 1; }

cat > "$tmp/acquire.sh" <<'ACQUIRE'
#!/bin/bash
set -euo pipefail
umask 022
[[ $(dpkg --print-architecture) == amd64 ]]
. /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]]
root=/opt/p3b-inputs
meta=$root/manifest
sdk=$root/sdk-source
mkdir -p "$meta"
printf '%s\n' "$BASE_ID" > "$meta/base-image-id.txt"
printf '%s\n' "$BASE_DIGEST" > "$meta/base-image-repo-digests.txt"
date -u +%FT%TZ > "$meta/acquired-utc.txt"
cp /etc/os-release "$meta/os-release"
# Ubuntu's Docker apt hook deletes downloaded archives; disable it locally
# so that all newly downloaded .deb files can be fingerprinted before install.
rm -f /etc/apt/apt.conf.d/docker-clean
apt-get update
packages=(clang-18 llvm-18 llvm-18-dev lld-18 binutils make git ca-certificates python3 file patch xz-utils)
printf '%s\n' "${packages[@]}" > "$meta/requested-packages.txt"
apt-get -y --no-install-recommends --download-only install "${packages[@]}"
(
    cd /var/cache/apt/archives
    shopt -s nullglob
    debs=(*.deb)
    ((${#debs[@]} > 0))
    sha256sum -- "${debs[@]}" | LC_ALL=C sort -k2
) > "$meta/downloaded-debs.sha256"
apt-get -y --no-install-recommends --no-download install "${packages[@]}"
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\n' | LC_ALL=C sort > "$meta/installed-packages.tsv"
apt-cache policy "${packages[@]}" > "$meta/package-policy.txt"
# Record input identities, not merely a floating major version or package tag.
for tool in /usr/bin/llvm-config-18 /usr/bin/clang-18 /usr/bin/ld.lld-18 /usr/bin/llvm-ar-18 /usr/bin/llvm-readelf-18 /usr/bin/readelf /usr/bin/make /usr/bin/git /usr/bin/python3; do
    real=$(readlink -f "$tool")
    [[ -x "$real" ]]
    printf '%s\t%s\t%s\n' "$tool" "$real" "$(sha256sum "$real" | cut -d' ' -f1)"
done > "$meta/tools.tsv"
{
    /usr/bin/llvm-config-18 --version
    /usr/bin/llvm-config-18 --bindir
    /usr/bin/clang-18 --version
    /usr/bin/ld.lld-18 --version
    /usr/bin/llvm-ar-18 --version
    /usr/bin/llvm-readelf-18 --version
    /usr/bin/readelf --version
    make --version
    git --version
    python3 --version
} > "$meta/tool-versions.txt"
[[ $(/usr/bin/llvm-config-18 --version) == 18.* ]]
[[ $(/usr/bin/clang-18 -dumpversion) == 18.* ]]
bindir=$(/usr/bin/llvm-config-18 --bindir)
for name in clang llvm-ar ld.lld llvm-readelf; do [[ -x "$bindir/$name" ]]; done

# Fetch ONLY the approved revision; do not build, run hooks, fetch submodules
# or use any prebuilt SDK archive. The Git object database remains in the bundle
# so the next agent can independently verify the commit and regenerate its archive.
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0
mkdir "$sdk"
git -C "$sdk" init --quiet
git -C "$sdk" -c credential.helper= -c core.hooksPath=/dev/null fetch --depth=1 --no-tags --no-recurse-submodules https://github.com/ps5-payload-dev/sdk.git "$SDK_COMMIT"
[[ $(git -C "$sdk" rev-parse FETCH_HEAD) == "$SDK_COMMIT" ]]
git -C "$sdk" -c core.hooksPath=/dev/null checkout --quiet --detach "$SDK_COMMIT"
[[ $(git -C "$sdk" rev-parse HEAD) == "$SDK_COMMIT" ]]
[[ -z $(git -C "$sdk" status --porcelain --untracked-files=all) ]]
git -C "$sdk" fsck --full
# Do not ship submodule placeholders or potentially proprietary target artifacts.
if git -C "$sdk" ls-tree -r HEAD | grep '^160000 ' > "$meta/submodules.txt"; then
    echo 'SDK contains submodules: review and pin before proceeding.' >&2; exit 1
fi
git -C "$sdk" ls-files -- '*.sprx' '*.self' '*.pkg' '*.elf' > "$meta/target-artifacts.txt"
[[ ! -s "$meta/target-artifacts.txt" ]] || { echo 'Unexpected tracked target artifacts; review before shipping.' >&2; exit 1; }
printf '%s\n' "$SDK_COMMIT" > "$meta/sdk-commit.txt"
git -C "$sdk" rev-parse 'HEAD^{tree}' > "$meta/sdk-tree.txt"
git -C "$sdk" archive --format=tar HEAD | sha256sum | awk '{print $1}' > "$meta/sdk-source-tar.sha256"
git -C "$sdk" ls-tree -r HEAD > "$meta/sdk-tree-list.txt"
# Preserve package metadata/licenses and verified checkout, but avoid duplicating
# all the .deb archives in the exported root filesystem.
apt-get clean
rm -rf /var/lib/apt/lists/*
# No host files are mounted; all downloads happened inside the disposable image.
echo 'Acquisition completed; SDK not built.'
ACQUIRE

cat > "$tmp/smoke.sh" <<'SMOKE'
#!/bin/bash
set -euo pipefail
export HOME=/tmp LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0 GIT_OPTIONAL_LOCKS=0
root=/opt/p3b-inputs
sdk=$root/sdk-source
meta=$root/manifest
[[ $(id -u) != 0 && $(uname -m) == x86_64 ]]
git_sdk() { git -c safe.directory="$sdk" -C "$sdk" "$@"; }
[[ $(git_sdk rev-parse HEAD) == $(cat "$meta/sdk-commit.txt") ]]
[[ -z $(git_sdk status --porcelain --untracked-files=all) ]]
[[ $(git_sdk archive --format=tar HEAD | sha256sum | awk '{print $1}') == $(cat "$meta/sdk-source-tar.sha256") ]]
while IFS=$'\t' read -r path resolved expected; do
    [[ $(readlink -f "$path") == "$resolved" ]]
    [[ $(sha256sum "$resolved" | cut -d' ' -f1) == "$expected" ]]
done < "$meta/tools.tsv"
[[ $(llvm-config-18 --version) == 18.* ]]
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
printf '%s\n' 'unsigned long long synthetic_probe(unsigned long long x) { return x + 1ULL; }' > probe.c
# Compile-only sanity check, not a P3b SDK link or a hardware test.
clang-18 --no-default-config --target=x86_64-sie-ps5 -std=c11 -ffreestanding -fno-builtin -c probe.c -o probe.o
llvm-readelf-18 -h probe.o
llvm-ar-18 rcs libprobe.a probe.o
ld.lld-18 -r -o combined.o probe.o
llvm-readelf-18 -h combined.o
printf '%s\n' 'synthetic compile-only preflight passed; SDK not built or linked; output not executed'
SMOKE

echo '[2/4] Acquiring distro tools and verified SDK source (no host mounts)'
docker run --name "$container" --platform "$PLATFORM" -i --entrypoint /usr/bin/env "$base_id" \
    -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin HOME=/root LC_ALL=C \
    DEBIAN_FRONTEND=noninteractive "BASE_ID=$base_id" "BASE_DIGEST=$base_digest" "SDK_COMMIT=$SDK_COMMIT" \
    /bin/bash -s < "$tmp/acquire.sh" 2>&1 | tee "$out/acquisition.log"

echo '[3/4] Exporting complete Ubuntu root filesystem'
archive=p3b-linux-amd64-llvm18-rootfs.tar.gz
docker export "$container" | gzip -1 > "$tmp/$archive"
# Verify the ACTUAL export in a new container, with no network or host volumes.
imported=$(docker image import --platform "$PLATFORM" "$tmp/$archive")
[[ $imported == sha256:* ]]

echo '[4/4] Testing exported toolchain offline as an unprivileged user'
docker run --rm -i --platform "$PLATFORM" --network none --user 1000:1000 \
    --cap-drop ALL --security-opt no-new-privileges --read-only \
    --tmpfs /tmp:rw,nosuid,nodev,size=128m --entrypoint /bin/bash "$imported" -s \
    < "$tmp/smoke.sh" 2>&1 | tee "$out/offline-smoke.log"
# Export text manifests separately so they can be inspected without unpacking.
docker cp "$container:/opt/p3b-inputs/manifest" "$out/manifest"
mv -- "$tmp/$archive" "$out/$archive"
(cd "$out" && shasum -a 256 "$archive" > "$archive.sha256")
printf '\nDone: %s\n' "$out/$archive"
printf 'Verify: (cd %q && shasum -a 256 -c %q)\n' "$out" "$archive.sha256"
printf 'SDK checkout: /opt/p3b-inputs/sdk-source; manifests: /opt/p3b-inputs/manifest\n'
printf 'Upload archive and checksum, or import it locally: docker image import --platform linux/amd64 %q p3b-llvm18:local\n' "$out/$archive"
