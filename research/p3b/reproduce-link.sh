#!/bin/bash
# Original synthetic P3b experiment, run manually inside the reviewed,
# network-denied Ubuntu amd64 rootfs as UID 1000, no capabilities/secrets/devices.
# Caller MUST supply isolation. Never run this script in CI or execute target output.
set -euo pipefail
umask 022
[[ $(id -u) == 1000 && $(uname -m) == x86_64 ]]
[[ $# == 1 && ( $1 == run-a || $1 == run-b ) ]]
export LC_ALL=C TZ=UTC
export LLVM_CONFIG=/usr/bin/llvm-config-18
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0 GIT_OPTIONAL_LOCKS=0
sdk=/opt/p3b-inputs/sdk-source
meta=/opt/p3b-inputs/manifest
git_sdk() { git -c safe.directory="$sdk" -C "$sdk" "$@"; }
[[ $(git_sdk rev-parse HEAD) == 6dfb63e80473652badecb1bbe56897a884fd0733 ]]
[[ $(git_sdk rev-parse 'HEAD^{tree}') == d9a19ff6f8d2ccb9adbe211a5d37dc3f9cfd88c6 ]]
[[ -z $(git_sdk status --porcelain --untracked-files=all) ]]
[[ $(git_sdk archive --format=tar HEAD | sha256sum | cut -d' ' -f1) == c81d086357516dfc891df09780b54f50c05ba0a599bafb740ccc7f818862b0e5 ]]
while IFS=$'\t' read -r path resolved expected; do
    [[ $(readlink -f "$path") == "$resolved" ]]
    [[ $(sha256sum "$resolved" | cut -d' ' -f1) == "$expected" ]]
done < "$meta/tools.tsv"
[[ $(llvm-config-18 --version) == 18.1.3 ]]
# A failed connection is a sanity check, not a replacement for a network namespace.
python3 - <<'PY'
import errno, socket
with socket.socket() as sock:
    sock.settimeout(1)
    assert sock.connect_ex(("192.0.2.1", 443)) == errno.ENETUNREACH
PY
export SOURCE_DATE_EPOCH=$(git_sdk show -s --format=%ct HEAD)
base=/work/$1
mkdir "$base" "$base/src" "$base/sdk" "$base/probe"
git_sdk archive --format=tar HEAD | tar -xf - -C "$base/src"
[[ -z $(find "$base/src" -type f \( -name '*.sprx' -o -name '*.elf' -o -name '*.self' -o -name '*.pkg' \) -print -quit) ]]
unset WIN
make -C "$base/src" -j1 install DESTDIR="$base/sdk" LLVM_CONFIG="$LLVM_CONFIG" > "$base/sdk-build.log" 2>&1
printf 'SDK install successful: %s\n' "$1"
cd "$base/probe"
cat > probe.c <<'C'
/* Original synthetic link probe. Never execute the target output. */
int main(void) {
    volatile unsigned long long x = 0x13579bdf2468ace0ULL;
    return (int)(x & 1ULL);
}
C
"$base/sdk/bin/prospero-clang" -std=c11 -O2 -Wall -Wextra -Werror -c probe.c -o probe.o > "$base/compile.log" 2>&1
"$base/sdk/bin/prospero-clang" -v probe.o -o probe.elf > "$base/link.log" 2>&1
llvm-readelf-18 -h -l -d -s probe.elf > "$base/elf-inspection.txt"
llvm-readelf-18 -h probe.o > "$base/object-inspection.txt"
sha256sum probe.c probe.o probe.elf > "$base/probe.sha256"
wc -c probe.c probe.o probe.elf > "$base/probe-sizes.txt"
(cd "$base/sdk/target/lib" && find . -type f -print0 | sort -z | xargs -0 sha256sum) > "$base/sdk-libs.sha256"
cat "$base/probe.sha256" "$base/probe-sizes.txt"
printf 'synthetic link successful; target output not executed: %s\n' "$1"
