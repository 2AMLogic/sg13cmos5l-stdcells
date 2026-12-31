#!/usr/bin/env bash
# Checks that scripts/setup-env.sh fails closed (issue #4) and that a
# transient download failure is retried (issue #341). No PDK and no large
# download: nothing here fetches a tarball. The fetch_verified checks need no
# external network: the ones against a URL run on the loopback HTTP server
# started below, which answers 503 while an outage is declared and then
# serves the file. The doctored-sim/pdk.json case runs the real setup-env.sh,
# which fetches the four small sha256-checked klayout-tools scripts before it
# can abort at the pin/script comparison -- so that case needs network. The
# osdi.models cases also run the real script but abort before that fetch, so
# they need none.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
server=""
trap '[[ -n "$server" ]] && kill "$server" 2>/dev/null; rm -rf "$tmp"' EXIT
fail=0
check() { if [[ "$2" == "$3" ]]; then echo "ok   $1"; else echo "FAIL $1 (got $2, want $3)"; fail=1; fi; }

# show_log <fail-as-of-the-first-check>: print setup-env.sh's captured output
# when any check since then failed. The validate job sees only what this
# script prints, so a failed case must carry the output that explains it: the
# doctored-pin case once went red on a fetch failure with nothing in the log
# to say so (issue #341).
show_log() {
    if [[ "$fail" != "$1" ]]; then
        echo "  setup-env.sh said:"
        sed 's/^/    | /' "$tmp/log"
    fi
}

printf 'stub payload\n' >"$tmp/payload"
good="$(sha256sum "$tmp/payload" | awk '{print $1}')"
bad="0000000000000000000000000000000000000000000000000000000000000000"

# shellcheck disable=SC1091
SETUP_ENV_SOURCE_ONLY=1 source "$ROOT/scripts/setup-env.sh"
set +e  # sourcing leaves `set -e` on; the checks below read $? themselves

# A loopback HTTP server, one process for every fetch check against a URL. It
# serves $tmp/www, appends one line per request to $tmp/hits, and answers 503
# without a body for as long as $tmp/outage holds a positive number,
# decrementing it each time; with no outage left it serves the file, or 404
# when there is none. A check declares the outage it needs -- `echo 1` for one
# transient 503, a large number for a persistent one -- and counts the
# requests afterwards, so the retries are observed, not assumed.
mkdir -p "$tmp/www"; cp "$tmp/payload" "$tmp/www/payload"
cat >"$tmp/serve.py" <<'PY'
import http.server
import os
import sys

root, state = sys.argv[1], sys.argv[2]
outage, hits = os.path.join(state, "outage"), os.path.join(state, "hits")


class Handler(http.server.BaseHTTPRequestHandler):
    def reply(self, status, body=b""):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_GET(self):
        with open(hits, "a") as handle:
            handle.write(self.path + "\n")
        try:
            with open(outage) as handle:
                left = int(handle.read())
        except (OSError, ValueError):
            left = 0
        if left > 0:
            with open(outage, "w") as handle:
                handle.write(str(left - 1))
            self.reply(503)
            return
        path = os.path.join(root, self.path.lstrip("/"))
        if not os.path.isfile(path):
            self.reply(404)
            return
        with open(path, "rb") as handle:
            self.reply(200, handle.read())

    def log_message(self, *args):
        pass


server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
with open(os.path.join(state, "port"), "w") as handle:
    handle.write(str(server.server_address[1]))
server.serve_forever()
PY
python3 -I "$tmp/serve.py" "$tmp/www" "$tmp" &
server=$!
for _ in $(seq 100); do [[ -s "$tmp/port" ]] && break; sleep 0.05; done
[[ -s "$tmp/port" ]] || { echo "FAIL the loopback HTTP server did not start"; exit 1; }
base="http://127.0.0.1:$(cat "$tmp/port")"

# fetch <url> <sha256> <dest>: fetch_verified as setup-env.sh runs it, with
# any proxy the host configures set aside so that loopback stays loopback.
fetch() ( unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy; fetch_verified "$@" )
# requests: how many the server has seen since the count was last reset.
requests() { wc -l <"$tmp/hits"; }

fetch "file://$tmp/payload" "$bad" "$tmp/out" >"$tmp/log" 2>&1
check "wrong sha256 exits non-zero" "$?" "1"
[[ ! -e "$tmp/out" ]]; check "wrong sha256 leaves no file at dest" "$?" "0"
grep -q "checksum mismatch" "$tmp/log"; check "mismatch message names the cause" "$?" "0"

fetch "file://$tmp/payload" "$good" "$tmp/out" >"$tmp/log" 2>&1
check "right sha256 exits zero" "$?" "0"
cmp -s "$tmp/payload" "$tmp/out"; check "right sha256 installs the file" "$?" "0"

fetch "file://$tmp/missing" "$good" "$tmp/out2" >"$tmp/log" 2>&1
check "failed download exits non-zero" "$?" "1"

# A failure that is not transient is not retried: a 404 is one request, then
# the failure, naming the URL.
: >"$tmp/hits"
fetch "$base/absent" "$good" "$tmp/out3" >"$tmp/log" 2>&1
check "a 404 exits non-zero" "$?" "1"
check "a 404 is tried once" "$(requests)" "1"
grep -qF "download failed: $base/absent" "$tmp/log"; check "a failed download names the URL" "$?" "0"

# A 503 then the file: the shape of the CI failure (issue #341). One request
# used to be the whole story; now the fetch completes, and the checksum is
# applied to what the retry brought back.
echo 1 >"$tmp/outage"; : >"$tmp/hits"
fetch "$base/payload" "$good" "$tmp/retried" >"$tmp/log" 2>&1
check "a 503 then success exits zero" "$?" "0"
check "and took one retry" "$(requests)" "2"
cmp -s "$tmp/payload" "$tmp/retried"; check "a retried download installs the file" "$?" "0"

echo 1 >"$tmp/outage"; : >"$tmp/hits"
fetch "$base/payload" "$bad" "$tmp/retried-bad" >"$tmp/log" 2>&1
check "a retried download with the wrong sha256 exits non-zero" "$?" "1"
[[ ! -e "$tmp/retried-bad" ]]; check "and leaves no file at dest" "$?" "0"
grep -q "checksum mismatch" "$tmp/log"; check "and is reported as a checksum mismatch" "$?" "0"

# A 503 that does not clear: bounded, and it says what it could not get.
echo 1000 >"$tmp/outage"; : >"$tmp/hits"
fetch "$base/payload" "$good" "$tmp/never" >"$tmp/log" 2>&1
check "a persistent 503 exits non-zero" "$?" "1"
check "after 1 + FETCH_RETRIES attempts" "$(requests)" "$(( ${FETCH_RETRIES:-0} + 1 ))"
[[ ! -e "$tmp/never" && -z "$(ls "$tmp"/never.* 2>/dev/null)" ]]
check "a persistent 503 leaves nothing at or beside dest" "$?" "0"
grep -qF "download failed: $base/payload" "$tmp/log"; check "a persistent 503 names the URL" "$?" "0"

# The pins must agree with the checksummed scripts: a doctored pin is refused
# before any large download. Run the real script with a corrupted copy of the pin
# file. Copy the pin files from sim/ and layout/ with the setup script.
mkdir -p "$tmp/clone" \
    && cp -r "$ROOT/sim" "$ROOT/layout" "$ROOT/scripts" "$tmp/clone/"
python3 -I - "$tmp/clone/sim/pdk.json" <<'PY'
import json, sys
p = json.load(open(sys.argv[1])); p["tarball_sha256"] = "0" * 64
json.dump(p, open(sys.argv[1], "w"))
PY
mark=$fail
(cd "$tmp/clone" && bash scripts/setup-env.sh) >"$tmp/log" 2>&1
rc=$?
check "doctored PDK pin makes setup-env.sh exit non-zero" "$([[ $rc -ne 0 ]] && echo 1 || echo 0)" "1"
grep -q "disagrees with fetch-ihp-sg13cmos5l.sh" "$tmp/log"; check "doctored pin reported as a pin/script disagreement" "$?" "0"
show_log "$mark"

# The OSDI model list is read from sim/pdk.json like every other pin, never
# restated in the script (issue #282). A pin file without the list -- or with
# an empty one, which `set -e` does not catch -- must abort before any fetch:
# with an empty list the model loops would check nothing and report success.
# No network here: the abort comes before the klayout-tools script fetch.
for case in missing empty; do
    rm -rf "$tmp/clone"
    mkdir -p "$tmp/clone" && cp -r "$ROOT/sim" "$ROOT/layout" "$ROOT/scripts" "$tmp/clone/"
    python3 -I - "$tmp/clone/sim/pdk.json" "$case" <<'PY'
import json, sys
path, case = sys.argv[1], sys.argv[2]
p = json.load(open(path))
if case == "missing":
    del p["osdi"]["models"]
else:
    p["osdi"]["models"] = []
json.dump(p, open(path, "w"))
PY
    mark=$fail
    (cd "$tmp/clone" && bash scripts/setup-env.sh) >"$tmp/log" 2>&1
    rc=$?
    check "osdi.models $case makes setup-env.sh exit non-zero" "$([[ $rc -ne 0 ]] && echo 1 || echo 0)" "1"
    grep -q "osdi.models" "$tmp/log"; check "osdi.models $case is named as the cause" "$?" "0"
    grep -q "fetching klayout-tools scripts" "$tmp/log"; check "osdi.models $case aborts before any fetch" "$?" "1"
    show_log "$mark"
done

# The version and capability check setup-env.sh ends its klt install with
# (layout/toolchain_pin.py, shared with the layout/ runners), against a fake klt.
python3 -I "$ROOT/layout/tests/test_toolchain_pin.py" >"$tmp/log" 2>&1
rc=$?
mark=$fail
check "the shared klt preflight refuses a bad klt or pin" "$rc" "0"
show_log "$mark"

kill "$server" 2>/dev/null; server=""
exit $fail
