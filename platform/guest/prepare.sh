#!/usr/bin/env bash
# Create a new x86_64 StarryOS overlay from the pinned upstream release.
set -euo pipefail

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=./bundle.lock
. "$here/bundle.lock"

usage() {
    cat <<'EOF'
Usage: prepare.sh --archive FILE --python-root DIR --out DIR
                  [--glibc-root DIR] [--config FILE] [--ability-framework-bin FILE]
                  [--robot-instance-bin FILE]

Run on a glibc Linux x86_64 build host with Python 3, GNU tar, patch and zstd.
Go, Git, Node.js and npm build Semantic Server and Studio from pinned sources.
FILE must be the Semantic release pinned in bundle.lock. DIR for Python must
contain bin/python3.13 and the complete official standalone CPython prefix.
The glibc source defaults to / and must have the x86_64 runtime libraries.
An optional AbilityFramework executable must support the Guest startup timeout.
An optional robot instance launcher must support the activation poll interval.
The output directory must be new or empty.
EOF
}

archive= python_root= out= glibc_root=/ config="$here/config.env.example" ability_framework= robot_instance=
while [ "$#" -gt 0 ]; do
    case "$1" in
        -h|--help) usage; exit 0 ;;
        --archive|--python-root|--out|--glibc-root|--config|--ability-framework-bin|--robot-instance-bin)
            if [ "$#" -lt 2 ]; then usage >&2; exit 2; fi
            case "$1" in
                --archive) archive=$2 ;;
                --python-root) python_root=$2 ;;
                --out) out=$2 ;;
                --glibc-root) glibc_root=$2 ;;
                --config) config=$2 ;;
                --ability-framework-bin) ability_framework=$2 ;;
                --robot-instance-bin) robot_instance=$2 ;;
            esac
            shift 2 ;;
        *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
    esac
done

if [ -z "$archive" ] || [ -z "$python_root" ] || [ -z "$out" ]; then
    usage >&2
    exit 2
fi
if [ "$(uname -s)" != Linux ] || [ "$(uname -m)" != x86_64 ]; then
    printf '%s\n' 'Guest overlay staging requires a Linux x86_64 build host.' >&2
    exit 1
fi

printf 'Verifying pinned Semantic %s release archive\n' "$SEMANTIC_RELEASE_VERSION"
printf '%s  %s\n' "$SEMANTIC_RELEASE_SHA256" "$archive" | sha256sum --check --status || {
    printf 'Archive SHA-256 mismatch. Obtain the pinned release from %s\n' "$SEMANTIC_RELEASE_URL" >&2
    exit 1
}

python3 - "$here" "$archive" "$python_root" "$glibc_root" "$out" "$config" \
    "$SEMANTIC_RELEASE_VERSION" "$SEMANTIC_PLATFORM" "$SEMANTIC_ROBOT_BUNDLE" \
    "$SEMANTIC_MIN_GLIBC" "$SEMANTIC_PYTHON_ABI" \
    "${EMBODIED_STUDIO_REPO:-$SEMANTIC_WEB_REPOSITORY}" "$SEMANTIC_WEB_REF" "$SEMANTIC_WEB_REVISION" \
    "$ability_framework" "$robot_instance" <<'PY'
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

here, archive, python_root, glibc_root, output, config = map(Path, sys.argv[1:7])
(version, platform, bundle_name, min_glibc, python_abi, studio_repo, studio_ref, studio_revision,
 framework_path, instance_path) = sys.argv[7:]


def guest_override(path, name, setting):
    if not path:
        return None
    binary = Path(path).read_bytes()
    if binary[:6] != b'\x7fELF\x02\x01' or binary[18:20] != b'\x3e\x00' or setting.encode() not in binary:
        raise SystemExit(f'{name} override must be an x86_64 ELF with support for {setting}')
    return binary


framework = guest_override(framework_path, 'AbilityFramework', 'EMBODIED_AF_STARTUP_TIMEOUT_SECONDS')
instance_launcher = guest_override(instance_path, 'Robot instance launcher', 'EMBODIED_ABILITY_POLL_INTERVAL')
output = output.absolute()
if output.is_symlink() or (output.exists() and (not output.is_dir() or any(output.iterdir()))):
    raise SystemExit(f'Output must be a new or empty directory: {output}')

python_root = python_root.resolve(strict=True)
if python_root in (Path('/'), Path('/usr'), Path('/usr/local')):
    raise SystemExit('Pass the isolated standalone CPython prefix, such as a uv-managed python directory')
python_path = f'bin/python{python_abi}'
python_bin = python_root / python_path
subprocess.run([python_bin, '-I', '-c',
                'import platform, sys; assert sys.version_info[:2] == tuple(map(int, sys.argv[1].split("."))); '
                'assert platform.machine() == "x86_64" and platform.libc_ver()[0] == "glibc"', python_abi],
               check=True)

library_dirs = (
    'usr/lib/x86_64-linux-gnu', 'lib/x86_64-linux-gnu', 'lib64', 'usr/lib64', 'lib', 'usr/lib',
)


def stage_glibc(root, product):
    loader = 'ld-linux-x86-64.so.2'
    libraries = (
        'libc.so.6', 'libm.so.6', 'libdl.so.2', 'libpthread.so.0', 'libresolv.so.2',
        'librt.so.1', 'libutil.so.1', 'libgcc_s.so.1', 'libstdc++.so.6', 'libgomp.so.1', 'libz.so.1',
    )
    optional = ('libssl.so.3', 'libcrypto.so.3', 'libffi.so.8', 'libbz2.so.1.0',
                'liblzma.so.5', 'libsqlite3.so.0', 'libnss_dns.so.2', 'libnss_files.so.2',
                'libtinfo.so.6')
    product_lib = product / 'glibc'
    product_lib.mkdir()
    for name in (loader, *libraries, *optional):
        source = next((glibc_root / directory / name for directory in library_dirs
                       if (glibc_root / directory / name).is_file()), None)
        if source is None:
            if name in optional:
                continue
            raise SystemExit(f'Missing x86_64 glibc dependency in {glibc_root}: {name}')
        target = root / 'lib64' / name if name == loader else product_lib / name
        target.parent.mkdir(exist_ok=True)
        shutil.copy2(source, target)

    # The loader and libc must be a compatible pair from the same source prefix.
    result = subprocess.check_output([root / 'lib64' / loader, '--version'], text=True)
    installed = re.findall(r'\b\d+\.\d+\b', result.splitlines()[0])[-1]
    if tuple(map(int, installed.split('.'))) < tuple(map(int, min_glibc.split('.'))):
        raise SystemExit(f'glibc {installed} is below the release minimum {min_glibc}')

    # The original Ability packages launch their workers with /usr/bin/env bash.
    bash = next((glibc_root / name for name in ('bin/bash', 'usr/bin/bash')
                 if (glibc_root / name).is_file()), None)
    if bash is None:
        raise SystemExit(f'Missing Bash in the Linux runtime prefix: {glibc_root}')
    shutil.copy2(bash, product / 'bin/bash')


def stage_release(product, temporary):
    with tarfile.open(archive, 'r:gz') as release:
        files = {}
        for member in release:
            key = PurePosixPath(member.name)
            if key.is_absolute() or '..' in key.parts or not (member.isfile() or member.isdir()):
                raise SystemExit(f'Unexpected archive entry: {member.name}')
            if member.isfile():
                if key in files:
                    raise SystemExit(f'Duplicate archive entry: {member.name}')
                files[key] = member
        metadata = json.load(release.extractfile(files[PurePosixPath('release.json')]))
        if (metadata['version'], metadata['platform'], metadata['bundle_name'], metadata['robot_python']) != (
            version, platform, bundle_name, python_abi,
        ):
            raise SystemExit('Release metadata does not match the pinned Guest runtime')
        runtime_pack = PurePosixPath(metadata['runtime_pack'])
        for key, member in files.items():
            top = key.parts[0]
            is_robot_asset = key.parts[:3] == ('assets', 'mujoco', 'robot') and len(key.parts) > 3 and (
                key.parts[3] in ('r1_pro_chassis', 'r1_pro_tote_gripper')
            )
            is_asset_metadata = len(key.parts) == 3 and key.parts[:2] == ('assets', 'mujoco')
            if key == runtime_pack:
                target = temporary / 'native-mujoco.tar.zst'
            elif top in ('bin', 'web', 'robot-bundles', 'robot-skills', 'defaults') or (
                (top in ('release.json', 'LICENSE', 'NOTICE', 'DISTRIBUTION-NOTICE.txt') and len(key.parts) == 1)
                or is_robot_asset or is_asset_metadata
            ):
                target = product / key
            else:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with release.extractfile(member) as source, target.open('wb') as copied:
                shutil.copyfileobj(source, copied)
            target.chmod(member.mode & 0o777)
            if is_robot_asset and member.size < 200 and target.read_bytes().startswith(
                b'version https://git-lfs.github.com/spec/v1\n'
            ):
                raise SystemExit(f'Official archive is missing Git LFS content for {key}')

    # Keep the official scene authoring catalog and profile. The runtime program,
    # render libraries, simulation wheels and scene asset trees stay on Linux.
    subprocess.run(['tar', '--zstd', '-xf', temporary / 'native-mujoco.tar.zst', '-C', product,
                    'runtime-pack.yaml', 'catalog'], check=True)
    for path in ('bin/semantic', 'bin/semantic-server', 'bin/semantic-web-gateway', 'bin/uv',
                 'catalog/catalog.yaml', 'defaults/server.json', 'web/index.html',
                 'assets/mujoco/robot/r1_pro_tote_gripper/meshes/r1_pro_tote_gripper.urdf',
                 f'robot-bundles/{bundle_name}/bundle.yaml',
                 f'robot-bundles/{bundle_name}/bin/AbilityFramework',
                 f'robot-bundles/{bundle_name}/bin/semantic-pilot',
                 f'robot-bundles/{bundle_name}/bin/semantic-robot-instance'):
        if not (product / path).is_file():
            raise SystemExit(f'Missing required release entry: {path}')


def stage_semantic_apps(product, temporary):
    env = dict(os.environ, CGO_ENABLED='1', CC='x86_64-linux-musl-gcc', GOOS='linux', GOARCH='amd64')
    subprocess.run(['go', 'build', '-trimpath', '-buildvcs=false', '-tags=musl,netgo,osusergo',
                    '-ldflags=-linkmode=external -extldflags=-static', '-o',
                    product / 'bin/semantic-server', './cmd/semantic-server'],
                   cwd=here.parent / 'semantic', env=env, check=True)

    studio = temporary / 'semantic-web'
    subprocess.run(['git', '-c', 'advice.detachedHead=false', 'clone', '--quiet', '--depth', '1',
                    '--branch', studio_ref, '--', studio_repo, studio], check=True)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=studio, text=True).strip()
    if revision != studio_revision:
        raise SystemExit(f'Studio revision mismatch: expected {studio_revision}, got {revision}')
    subprocess.run(['git', 'apply', here / 'studio-viewer.patch'], cwd=studio, check=True)
    subprocess.run(['npm', 'ci', '--no-audit', '--no-fund'], cwd=studio, check=True)
    studio_env = dict(os.environ, VITE_STUDIO_FIXTURES='false', VITE_DEVICE_FIXTURES='false')
    subprocess.run(['npm', 'run', 'build'], cwd=studio, env=studio_env, check=True)
    shutil.rmtree(product / 'web')
    shutil.copytree(studio / 'dist', product / 'web')


def stage_robot_python(product, temporary):
    python = product / 'python'
    bundle = product / 'robot-bundles' / bundle_name
    venv = bundle / 'python/venv'
    site_packages = venv / f'lib/python{python_abi}/site-packages'
    uv = product / 'bin/uv'
    env = dict(os.environ, UV_OFFLINE='1', UV_NO_CONFIG='1', UV_PYTHON_DOWNLOADS='never',
               UV_NO_PROGRESS='1', UV_CACHE_DIR=str(temporary / 'uv-cache'))
    wheels = sorted((bundle / 'wheels').glob('*.whl'))
    if not wheels:
        raise SystemExit(f'No offline Python wheels in {bundle}')
    subprocess.run([uv, 'venv', '--relocatable', '--python', python / python_path, venv],
                   env=env, check=True)
    subprocess.run([uv, 'pip', 'install', '--python', venv / 'bin/python', '--link-mode', 'copy',
                    '--no-index', '--no-deps', *wheels], env=env, check=True)
    subprocess.run(['patch', '--batch', '--forward', '-p1', '-i', here / 'ability-bootstrap.patch'],
                   cwd=site_packages, check=True)
    if instance_launcher is not None:
        (bundle / 'bin/semantic-robot-instance').write_bytes(instance_launcher)
        print(f'Robot instance launcher override SHA-256 {hashlib.sha256(instance_launcher).hexdigest()}', flush=True)
    if framework is not None:
        (bundle / 'bin/AbilityFramework').write_bytes(framework)
        manifest = bundle / 'bundle.yaml'
        text = manifest.read_text(encoding='utf-8')
        text, count = re.subn(r'^([ \t]+readinessTimeout:)[ \t]+\S+[ \t]*$', r'\1 12m', text,
                              flags=re.MULTILINE)
        if count != 1:
            raise SystemExit('Pinned Bundle must contain one readinessTimeout')
        manifest.write_text(text, encoding='utf-8')
        template = bundle / 'templates/ability-framework.yaml.tmpl'
        text = template.read_text(encoding='utf-8')
        text, count = re.subn(r'^([ \t]+update_interval:)[ \t]+1[ \t]*$', r'\1 10', text,
                              flags=re.MULTILINE)
        if count != 1:
            raise SystemExit('Pinned AbilityFramework template must contain one one-second update_interval')
        template.write_text(text, encoding='utf-8')
        print(f'AbilityFramework override SHA-256 {hashlib.sha256(framework).hexdigest()}', flush=True)

    # The FUSE overlay copy does not preserve mtimes. Compile the pinned, patched sources by hash.
    subprocess.run([python / python_path, '-I', '-S', '-m', 'compileall', '-q', '-f',
                    '--invalidation-mode', 'unchecked-hash', '-s', product,
                    '-p', '/opt/embodied-platform', python / f'lib/python{python_abi}',
                    site_packages], check=True)

    models = product / 'assets/mujoco/robot'
    subprocess.run([venv / 'bin/python', '-I', '-c', """
import sys
from pathlib import Path

import ability_py
import numpy
import pinocchio
import ruckig
import websockets
import yaml

models = Path(sys.argv[1])
urdf = models / 'r1_pro_tote_gripper/meshes/r1_pro_tote_gripper.urdf'
model, collision, _ = pinocchio.buildModelsFromUrdf(str(urdf), package_dirs=[str(models)])
if not model.nq or not collision.ngeoms:
    raise SystemExit(f'Pinocchio could not load the R1 Pro geometry: {urdf}')
print(f'Verified R1 Pro geometry: {model.nq} positions, {collision.ngeoms} collision objects')
""", models], check=True)

    # The links must survive moving the overlay into the Guest filesystem.
    for path in (venv / 'bin').iterdir():
        if path.is_symlink():
            target = Path(os.readlink(path))
            if target.is_absolute():
                if not target.is_relative_to(python):
                    raise SystemExit(f'Virtual environment links outside the staged Python: {path}')
                path.unlink()
                path.symlink_to(os.path.relpath(target, path.parent))
    settings = venv / 'pyvenv.cfg'
    settings.write_text(settings.read_text().replace(str(python), '/opt/embodied-platform/python'))


output.parent.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix='.embodied-guest-', dir=output.parent) as work:
    temporary = Path(work)
    root = temporary / 'rootfs'
    product = root / 'opt/embodied-platform'
    product.mkdir(parents=True)
    stage_release(product, temporary)
    stage_semantic_apps(product, temporary)
    stage_glibc(root, product)
    shutil.copytree(python_root, product / 'python', symlinks=True)
    if not (product / 'python' / python_path).resolve().is_relative_to(product / 'python'):
        raise SystemExit('The standalone Python executable links outside its staged prefix')
    stage_robot_python(product, temporary)

    for name in ('etc/ssl/certs/ca-certificates.crt', 'etc/pki/tls/certs/ca-bundle.crt'):
        if (glibc_root / name).is_file():
            shutil.copyfile(glibc_root / name, product / 'ca-certificates.crt')
            break
    else:
        raise SystemExit(f'Missing system CA bundle in {glibc_root}')

    guest_config = root / 'etc/embodied-platform'
    guest_config.mkdir(parents=True)
    config_text = config.read_text(encoding='utf-8-sig')
    if re.search(r'^\s*(?:export\s+)?SEMANTIC_ADMIN_PASSWORD\s*=', config_text, re.MULTILINE):
        raise SystemExit('Configure an admin password file path in config.env instead of a password value')
    if framework is not None:
        config_text = ('EMBODIED_AF_STARTUP_TIMEOUT_SECONDS=540\nGLOG_minloglevel=1\n'
                       'PYTHONDONTWRITEBYTECODE=1\n' + config_text)
    if instance_launcher is not None:
        config_text = 'EMBODIED_ABILITY_POLL_INTERVAL=2s\n' + config_text
    (guest_config / 'config.env').write_text(config_text, encoding='utf-8')
    (product / 'init.sh').write_text((here / 'init.sh').read_text(encoding='utf-8'), encoding='utf-8')
    (product / 'init.sh').chmod(0o755)
    shutil.copyfile(here / 'verify.py', product / 'verify.py')
    shutil.copyfile(here / 'bundle.lock', product / 'bundle.lock')
    if output.exists():
        output.rmdir()
    os.rename(root, output)

print(f'Guest overlay is ready: {output}')
PY
