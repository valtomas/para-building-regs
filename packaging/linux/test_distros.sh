#!/usr/bin/env bash
# Builds the Linux app the way the release does (Ubuntu 22.04, a self-contained Python 3.12) and checks it on clean
# installs of the distributions Para supports. The app takes its libraries from the system, all but Qt, Python and a
# few X helpers (packaging/app.spec says why), so a library missing from a distribution shows up here, not on
# someone's computer. For each image it checks:
#   libraries  every bundled library finds what it needs (Debian and Ubuntu: from the .deb's Depends alone)
#   server     the app starts and searches the library (Python's own modules, SQLite with FTS5)
#   window     a web view draws a page under a virtual X display (the start-up check, para/qtprobe.py)
# Run from the repository root after `python3 library/build.py` (the build bundles library/dist/regs.sqlite). Needs
# Docker; with sudo if you aren't in the docker group:
#   sudo packaging/linux/test_distros.sh             Ubuntu 22.04, 24.04 and 26.04, Debian 12, Fedora 36 and latest
#   sudo packaging/linux/test_distros.sh debian:13   just the images named
#   sudo PARA_TEST_BUILD=1 packaging/linux/test_distros.sh  check the last build again (build/test_distros/Para)
#   sudo PARA_TEST_BUILD=/opt/para packaging/linux/test_distros.sh  check another build (an installed one)
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
IMAGES=("$@")
[ ${#IMAGES[@]} -gt 0 ] || IMAGES=(ubuntu:22.04 ubuntu:24.04 ubuntu:26.04 debian:12 fedora:36 fedora:latest)
WORK=$ROOT/build/test_distros  # kept, so PARA_TEST_BUILD=1 can check the same build again
mkdir -p "$WORK"
trap 'chown -R "${SUDO_UID:-$(id -u)}:${SUDO_GID:-$(id -g)}" "$WORK"' EXIT  # under sudo, give it back to the user
cp "$ROOT/packaging/linux/build.sh" "$WORK/build.sh"

# Installs the .deb's Depends, by way of a package that has only those, so nothing else comes in.
cat > "$WORK/deps.sh" <<'DEPS'
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null
mkdir -p /tmp/deps/DEBIAN
{ echo "Package: para-deps"; echo "Version: 1"; echo "Architecture: amd64"; echo "Maintainer: test <t@invalid>"
  sed -n '/^Depends:/,/^Description/p' /work/build.sh | grep -v '^Description'
  echo "Description: the Depends of Para's .deb"; echo " test"; } > /tmp/deps/DEBIAN/control
dpkg-deb --build /tmp/deps /tmp/deps.deb >/dev/null 2>&1
apt-get install -y -qq /tmp/deps.deb >/tmp/apt.log 2>&1
DEPS

if [ -d "${PARA_TEST_BUILD:-}" ]; then  # a build made elsewhere: check that one
    rm -rf "$WORK/Para" && cp -a "$PARA_TEST_BUILD" "$WORK/Para"
elif [ -z "${PARA_TEST_BUILD:-}" ]; then
    echo "== Building on ubuntu:22.04"
    rm -rf "$WORK/Para"
    # The repository is copied in without its caches, builds and git history.
    tar -C "$ROOT" --exclude=./.git --exclude=./.claude --exclude=./.worktrees --exclude=./.venv --exclude=./build \
        --exclude=./dist --exclude=./library/cache -cf "$WORK/src.tar" .
    # GitHub's runner has the desktop libraries installed, and PyInstaller leaves out a Qt plugin (the X11 one) whose
    # libraries it can't find, so the build machine gets the .deb's Depends too.
    docker run --rm -v "$WORK":/work ubuntu:22.04 bash -euc '
        . /work/deps.sh || { tail -5 /tmp/apt.log; exit 1; }
        apt-get install -y -qq curl ca-certificates binutils libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 \
            libxcb-image0 libxcb-render-util0 libxkbcommon-x11-0 libegl1 >/dev/null
        # The self-contained Python the release uses (.github/workflows/release.yml), through uv
        curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh >/dev/null 2>&1
        uv venv -q --seed --python 3.12 --python-preference only-managed /venv
        export PATH=/venv/bin:$PATH
        mkdir /build && tar -C /build -xf /work/src.tar && cd /build
        pip install -q --root-user-action=ignore pyinstaller "pywebview[qt]" pypdf truststore
        pyinstaller --noconfirm --clean packaging/app.spec 2>&1 \
            | grep -E "Left to the system|WARNING: |Build complete" | grep -v "Library not found" | cut -c1-300
        cp -a dist/Para /work/Para && rm /work/src.tar'
fi

# Runs inside each image. $1 is the package manager.
cat > "$WORK/check.sh" <<'CHECK'
set -u
PM=$1
if [ "$PM" = apt ]; then
    if ! . /work/deps.sh; then
        echo "FAIL  .deb dependencies don't install:"; tail -5 /tmp/apt.log; exit 1
    fi
    echo "ok    .deb dependencies install"
    apt-get install -y -qq --no-install-recommends xvfb xauth curl binutils >/dev/null 2>&1
else
    # No package metadata to go by (the AppImage and tarball): the libraries a desktop install has.
    dnf install -y -q mesa-libEGL mesa-libGL mesa-libgbm mesa-dri-drivers nss nspr alsa-lib libxkbcommon \
        libxkbcommon-x11 fontconfig freetype dbus-libs glib2 expat zlib libzstd brotli systemd-libs krb5-libs libX11 \
        libX11-xcb libXext libXfixes libXdamage libXcomposite libXrandr libXtst libxkbfile libxcb libwayland-client \
        libwayland-cursor xorg-x11-server-Xvfb xorg-x11-xauth curl binutils >/dev/null 2>&1 \
        || { echo "FAIL  dnf install"; exit 1; }
fi
APP=/work/Para
D=$APP/_internal
fail=0
missing=$(find "$D" -type f \( -name '*.so*' -o -name QtWebEngineProcess \) \
          \( ! -path '*/plugins/*' -o -path '*/plugins/platforms/*' \) | while read -r f; do
              LD_LIBRARY_PATH=$D ldd "$f" 2>/dev/null | grep "not found" | sed "s|^|$(basename "$f"): |"
          done | sort -u)
if [ -n "$missing" ]; then echo "FAIL  libraries not found:"; echo "$missing" | sed 's/^/        /'; fail=1
else echo "ok    every bundled library finds its dependencies"; fi

export HOME=/tmp/home PARA_APP_DIR=/tmp/app BROWSER=true QTWEBENGINE_DISABLE_SANDBOX=1
mkdir -p "$HOME"
"$APP/Para" --browser >/tmp/server.log 2>&1 &
port=
for _ in $(seq 1 60); do
    port=$(grep -ohE '127\.0\.0\.1:[0-9]+' /tmp/app/logs/app.log /tmp/server.log 2>/dev/null | head -1 | cut -d: -f2)
    [ -n "$port" ] && curl -fs -o /dev/null "http://127.0.0.1:$port/" && break
    sleep 1
done
if curl -fs "http://127.0.0.1:$port/api/search?q=stair%20width" | grep -q '"results": *\[{'; then
    echo "ok    the server starts and searches the library"
else
    echo "FAIL  the server didn't start or search:"; tail -8 /tmp/app/logs/app.log /tmp/server.log 2>/dev/null
    fail=1
fi
if xvfb-run -a "$APP/Para" --qt-probe >/tmp/probe.log 2>&1; then
    echo "ok    a web view draws a page"
else
    echo "FAIL  no window (the app would open in the browser):"; grep -v '^\[' /tmp/probe.log | tail -12
    fail=1
    if QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu xvfb-run -a "$APP/Para" --qt-probe >/tmp/probe2.log 2>&1; then
        echo "      (it draws with the web engine's GPU process turned off)"
    else
        echo "      (nor with the web engine's GPU process turned off)"
    fi
fi
exit $fail
CHECK

failed=()
for image in "${IMAGES[@]}"; do
    echo "== $image"
    case "$image" in fedora*|*rhel*|*rocky*|*alma*) pm=dnf ;; *) pm=apt ;; esac
    docker run --rm -v "$WORK":/work:ro "$image" bash /work/check.sh "$pm" || failed+=("$image")
done
echo
if [ ${#failed[@]} -eq 0 ]; then echo "All passed: ${IMAGES[*]}"; else echo "Failed: ${failed[*]}"; exit 1; fi
