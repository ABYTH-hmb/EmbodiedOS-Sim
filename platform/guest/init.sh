#!/bin/sh
# Start the upstream Semantic processes inside the StarryOS Guest.
set -eu
umask 077

product=/opt/embodied-platform
config=${EMBODIED_PLATFORM_CONFIG:-/etc/embodied-platform/config.env}
. "$product/bundle.lock"
. "$config"

: "${EMBODIED_GUEST_MODE:=studio}"
: "${SIM_ASSET_ROOT:=$product/assets/mujoco}"
: "${SEMANTIC_HTTP_ADDR:=127.0.0.1:8034}"
: "${SEMANTIC_WS_ADDR:=127.0.0.1:8035}"
: "${SEMANTIC_WEB_ADDR:=0.0.0.0:3000}"
: "${SEMANTIC_SERVER_WRITE_TIMEOUT:=120s}"
: "${SEMANTIC_ROBOT_RUNTIME_ENABLED:=true}"
: "${SEMANTIC_DATA_DIR:=/var/lib/embodied-platform}"
if [ -z "${SEMANTIC_ADMIN_PASSWORD_FILE:-}" ]; then
    SEMANTIC_ADMIN_PASSWORD_FILE="$SEMANTIC_DATA_DIR/configs/admin-password"
    if [ -f /etc/embodied-platform/admin-password ]; then
        SEMANTIC_ADMIN_PASSWORD_FILE=/etc/embodied-platform/admin-password
    fi
fi

bundle="$product/robot-bundles/$SEMANTIC_ROBOT_BUNDLE"
venv="$bundle/python/venv"
cfg="$SEMANTIC_DATA_DIR/configs/semantic-server.yaml"
runtime="$SEMANTIC_DATA_DIR/configs/remote-mujoco.yaml"

mkdir -p "$SEMANTIC_DATA_DIR/configs" "$SEMANTIC_DATA_DIR/tmp"
cd "$SEMANTIC_DATA_DIR"
export PATH="$product/bin:$product/python/bin:$PATH"
export LD_LIBRARY_PATH="$product/glibc"
export SSL_CERT_FILE="$product/ca-certificates.crt"
export SEMANTIC_SERVER_WRITE_TIMEOUT
export EMBODIED_AF_STARTUP_TIMEOUT_SECONDS GLOG_minloglevel PYTHONDONTWRITEBYTECODE
export EMBODIED_ABILITY_POLL_INTERVAL
export TMPDIR="$SEMANTIC_DATA_DIR/tmp"
export UV_OFFLINE=1 UV_NO_CONFIG=1 UV_PYTHON_DOWNLOADS=never PYTHONNOUSERSITE=1
unset PYTHONHOME PYTHONPATH

[ -x "$venv/bin/python" ] || { printf '%s\n' 'Guest Python is missing. Run democtl.sh prepare.' >&2; exit 1; }
case "$EMBODIED_GUEST_MODE" in
    system)
        exec "$venv/bin/python" -I "$product/verify.py" system --scratch "$TMPDIR"
        ;;
    sdk)
        : "${SIM_BASE_URL:?Set the Linux MuJoCo endpoint}"
        : "${EMBODIED_VERIFY_SCENE:?Set the running MuJoCo scene instance ID}"
        set --
        if [ "${EMBODIED_VERIFY_HOLD:-false}" = true ]; then
            set -- --hold
        fi
        exec "$venv/bin/python" -I "$product/verify.py" sdk \
            --endpoint "$SIM_BASE_URL" --scene "$EMBODIED_VERIFY_SCENE" "$@"
        ;;
    server)
        # QEMU forwards the web port. Expose Semantic HTTP directly for this stage.
        SEMANTIC_HTTP_ADDR=$SEMANTIC_WEB_ADDR
        SEMANTIC_ROBOT_RUNTIME_ENABLED=false
        ;;
    studio) ;;
    *)
        printf '%s\n' 'EMBODIED_GUEST_MODE must be system, server, sdk or studio.' >&2
        exit 2
        ;;
esac
: "${SIM_BASE_URL:?Set SIM_BASE_URL to the Linux MuJoCo endpoint}"
export SEMANTIC_ROBOT_RUNTIME_ENABLED

"$product/bin/semantic" init -c "$cfg"
export SIM_BASE_URL SIM_ASSET_ROOT SEMANTIC_HTTP_ADDR SEMANTIC_WS_ADDR SEMANTIC_DATA_DIR
export SEMANTIC_ADMIN_PASSWORD_FILE
"$venv/bin/python" -I - "$product" "$cfg" "$runtime" <<'PY'
import json
import os
import secrets
import sys
import urllib.parse
from pathlib import Path

import yaml

product, config_path, runtime_path = map(Path, sys.argv[1:])
data = Path(os.environ['SEMANTIC_DATA_DIR'])
asset_tree = product / 'assets/mujoco'
asset_alias = Path(os.environ['SIM_ASSET_ROOT'])
simulation_url = os.environ['SIM_BASE_URL'].rstrip('/')
remote = urllib.parse.urlsplit(simulation_url)
if remote.scheme not in ('http', 'https') or not remote.hostname or remote.username is not None \
        or remote.path or remote.query or remote.fragment:
    raise SystemExit('SIM_BASE_URL must be the remote MuJoCo HTTP(S) origin')
if not asset_alias.is_absolute() or asset_alias == Path('/') or '..' in asset_alias.parts:
    raise SystemExit('SIM_ASSET_ROOT must be the canonical absolute asset directory on Linux')
if not (asset_tree / 'robot').is_dir():
    raise SystemExit(f'R1 Pro kinematics assets missing from Guest overlay: {asset_tree}')
if asset_alias != asset_tree and asset_alias.resolve() != asset_tree:
    if asset_alias.exists() or asset_alias.is_symlink():
        raise SystemExit(f'Guest asset alias collides with an existing path: {asset_alias}')
    asset_alias.parent.mkdir(parents=True, exist_ok=True)
    asset_alias.symlink_to(asset_tree, target_is_directory=True)

def write_json(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    temp.replace(path)


password = Path(os.environ['SEMANTIC_ADMIN_PASSWORD_FILE'])
default_password = data / 'configs/admin-password'
if not password.is_file():
    if password != default_password:
        raise SystemExit(f'Configured Guest password file is missing: {password}')
    with password.open('x') as stream:
        stream.write(secrets.token_urlsafe(24) + '\n')
if not password.read_text().strip():
    raise SystemExit(f'Guest password file is empty: {password}')

with config_path.open() as stream:
    config = yaml.safe_load(stream)
http_addr = os.environ['SEMANTIC_HTTP_ADDR']
ws_addr = os.environ['SEMANTIC_WS_ADDR']
config['server'].update(http_addr=http_addr, ws_addr=ws_addr)
config['simulation'].update(runtimes_dir=str(data / 'runtimes.d'), catalog_dir=str(product / 'catalog'))
config['robot_runtime'].update(enabled=True, bundles_dir=str(product / 'robot-bundles'),
                               data_root=str(data), server_http_url=f'http://{http_addr}',
                               server_websocket_url=f'ws://{ws_addr}/ws/pilot')
write_json(config_path, config)

with (product / 'runtime-pack.yaml').open() as stream:
    pack = yaml.safe_load(stream)
write_json(runtime_path, dict(
    schema_version=1, installation_id='linux-native-mujoco', profile=pack['profile'],
    launch_mode='remote', endpoint=simulation_url, enabled=True, installed_version=pack['pack_version'],
))
PY

"$product/bin/semantic" runtime register -c "$cfg" --file "$runtime" --replace

export SEMANTIC_ADMIN_PASSWORD
SEMANTIC_ADMIN_PASSWORD=$(cat "$SEMANTIC_ADMIN_PASSWORD_FILE")
server_pid= web_pid=
cleanup() {
    if [ -n "$web_pid" ]; then kill "$web_pid" 2>/dev/null || true; fi
    if [ -n "$server_pid" ]; then kill "$server_pid" 2>/dev/null || true; fi
    wait 2>/dev/null || true
}
trap cleanup 0
trap 'exit 0' INT TERM

"$product/bin/semantic-server" -c "$cfg" &
server_pid=$!
"$venv/bin/python" -I - "$product" "$server_pid" <<'PY'
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

product, server_pid = Path(sys.argv[1]), int(sys.argv[2])
server = 'http://' + os.environ['SEMANTIC_HTTP_ADDR'] + '/api/v1'
simulator = os.environ['SIM_BASE_URL'].rstrip('/')
http = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request(url, *, body=None, token=None, content=None):
    headers = {}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if content:
        headers['Content-Type'] = content
    with http.open(urllib.request.Request(url, data=body, headers=headers), timeout=5) as response:
        return json.load(response)


for address in (server + '/system/healthz', simulator + '/healthz'):
    # A cold, software-emulated Guest can take over a minute to open its sockets.
    deadline = time.monotonic() + 240
    while True:
        try:
            request(address)
            break
        except (OSError, ValueError) as error:
            os.kill(server_pid, 0)
            if time.monotonic() >= deadline:
                raise SystemExit(f'Native service failed its health check at {address}: {error}') from error
            time.sleep(1)

profiles = request(simulator + '/api/v1/runtime-profiles')
if not any(p.get('runtime_profile_id') == 'native-mujoco' for p in profiles):
    raise SystemExit('Linux simulator does not provide the native-mujoco runtime profile')

credentials = json.dumps(dict(username='admin', password=os.environ['SEMANTIC_ADMIN_PASSWORD'])).encode()
token = request(server + '/auth/login', body=credentials, content='application/json')['token']
release = json.loads((product / 'release.json').read_text())
for entry in release['robot_skills']:
    name, version = entry['name'], entry['version']
    # The original registry accepts an identical package and rejects any changes
    # to a published version. Repeating this also verifies warm startup state.
    reply = request(server + '/robot-skills', body=(product / entry['path']).read_bytes(),
                    token=token, content='application/zip')
    skill = reply.get('skill', reply)
    if (skill['name'], skill['version']) != (name, version):
        raise SystemExit(f'Published Skill differs from the release: {name}@{version}')
    print(f'Guest robot skill ready: {name}@{version}', flush=True)
PY

unset SEMANTIC_ADMIN_PASSWORD
if [ "$EMBODIED_GUEST_MODE" = server ]; then
    printf 'Guest Semantic Server PID %s\n' "$server_pid"
    wait "$server_pid"
    exit $?
fi
"$product/bin/semantic-web-gateway" --listen "$SEMANTIC_WEB_ADDR" --root "$product/web" \
    --api "http://$SEMANTIC_HTTP_ADDR" --ws "http://$SEMANTIC_WS_ADDR" &
web_pid=$!
printf 'Guest Semantic Server PID %s, Studio Gateway PID %s, MuJoCo endpoint %s\n' \
    "$server_pid" "$web_pid" "$SIM_BASE_URL"
printf 'Studio admin password file in Guest: %s\n' "$SEMANTIC_ADMIN_PASSWORD_FILE"

while kill -0 "$server_pid" 2>/dev/null && kill -0 "$web_pid" 2>/dev/null; do
    sleep 1
done
printf '%s\n' 'A Semantic service exited.' >&2
exit 1
