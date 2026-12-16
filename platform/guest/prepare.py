"""Build the host-side overlay for the pinned StarryOS Guest release."""

import argparse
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

HERE = Path(__file__).resolve().parent
PATCHES = HERE / 'patches'
LOCK = dict(line.split('=', 1) for line in (HERE / 'bundle.lock').read_text(encoding='utf-8').splitlines() if line)
VERSION = LOCK['SEMANTIC_RELEASE_VERSION']
PLATFORM = LOCK['SEMANTIC_PLATFORM']
BUNDLE = LOCK['SEMANTIC_ROBOT_BUNDLE']
PYTHON_ABI = LOCK['SEMANTIC_PYTHON_ABI']
PYTHON_PATH = f'bin/python{PYTHON_ABI}'
LIBRARY_DIRS = (
    'usr/lib/x86_64-linux-gnu', 'lib/x86_64-linux-gnu', 'lib64', 'usr/lib64', 'lib', 'usr/lib',
)


def build_scheduler_library(destination):
    library = HERE.parents[1] / 'source/tgoskits/apps/starry/embodied-runtime/libembodied'
    subprocess.run([os.environ.get('CC', 'cc'), '-shared', '-fPIC', '-O2', '-I', str(library / 'include'),
                    str(library / 'libembodied.c'), '-o', str(destination)], check=True)


def parse_args():
    parser = argparse.ArgumentParser(
        prog='prepare.sh',
        description='Stage an x86_64 StarryOS overlay from the release pinned in bundle.lock.',
        epilog='The output directory must be new or empty.',
    )
    parser.add_argument('--archive', required=True, type=Path, metavar='FILE', help='pinned Semantic release archive')
    parser.add_argument('--python-root', required=True, type=Path, metavar='DIR', help='standalone glibc CPython prefix')
    parser.add_argument('--out', required=True, type=Path, metavar='DIR', help='staged Guest overlay')
    parser.add_argument('--glibc-root', default=Path('/'), type=Path, metavar='DIR')
    parser.add_argument('--config', default=HERE / 'config.env.example', type=Path, metavar='FILE')
    parser.add_argument('--ability-framework-bin', type=Path, metavar='FILE')
    parser.add_argument('--robot-instance-bin', type=Path, metavar='FILE')
    parser.add_argument('--compat', action='append', choices=('server', 'studio', 'pilot', 'ability-worker', 'waypoint-ik', 'managed-sensor', 'managed-threads', 'managed-accel', 'managed-vision', 'managed-gate', 'managed-cycles'), default=[])
    parser.add_argument('--deepseek-nginx-dir', type=Path, metavar='DIR')
    return parser.parse_args()


def _is_relative_to(path, other):
    try:
        path.relative_to(other)
        return True
    except ValueError:
        return False


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def guest_override(path, name, setting):
    if not path:
        return None
    binary = Path(path).read_bytes()
    if binary[:6] != b'\x7fELF\x02\x01' or binary[18:20] != b'\x3e\x00' or setting.encode() not in binary:
        raise SystemExit(f'{name} override must be an x86_64 ELF with support for {setting}')
    return binary



def stage_glibc(root, product, glibc_root):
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
        source = next((glibc_root / directory / name for directory in LIBRARY_DIRS
                       if (glibc_root / directory / name).is_file()), None)
        if source is None:
            if name in optional:
                continue
            raise SystemExit(f'Missing x86_64 glibc dependency in {glibc_root}: {name}')
        target = root / 'lib64' / name if name == loader else product_lib / name
        target.parent.mkdir(exist_ok=True)
        shutil.copy2(source, target)

    # The loader and libc must be a compatible pair from the same source prefix.
    try:
        result = subprocess.check_output([root / 'lib64' / loader, '--version'], text=True, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        result = subprocess.check_output([root / 'lib64' / loader, str(product_lib / 'libc.so.6')], text=True)
    min_glibc = LOCK['SEMANTIC_MIN_GLIBC']
    installed = re.findall(r'\b\d+\.\d+\b', result.splitlines()[0])[-1]
    if tuple(map(int, installed.split('.'))) < tuple(map(int, min_glibc.split('.'))):
        raise SystemExit(f'glibc {installed} is below the release minimum {min_glibc}')

    # The original Ability packages launch their workers with /usr/bin/env bash.
    bash = next((glibc_root / name for name in ('bin/bash', 'usr/bin/bash')
                 if (glibc_root / name).is_file()), None)
    if bash is None:
        raise SystemExit(f'Missing Bash in the Linux runtime prefix: {glibc_root}')
    shutil.copy2(bash, product / 'bin/bash')


def stage_deepseek_proxy(root, product, source):
    if not (source / 'nginx').is_file() or not os.access(source / 'nginx', os.X_OK):
        raise SystemExit(f'Expected an executable nginx at {source / "nginx"}')
    proxy = product / 'deepseek-proxy'
    (proxy / 'lib').mkdir(parents=True)
    shutil.copy2(source / 'nginx', proxy / 'nginx')
    for library in (source / 'lib').glob('*.so*'):
        shutil.copy2(library, proxy / 'lib' / library.name)
    shutil.copy2(HERE / 'deepseek-nginx.conf', proxy / 'nginx.conf')
    libraries = (proxy / 'lib', product / 'glibc')
    loader = root / 'lib64/ld-linux-x86-64.so.2'
    linked = subprocess.check_output([loader, '--inhibit-cache', '--library-path',
                                      os.pathsep.join(map(str, libraries)), '--list', proxy / 'nginx'], text=True)
    for path in re.findall(r'=> (/[^\n]+?) \(0x', linked):
        dependency = Path(path).resolve()
        if dependency != loader.resolve() and not any(_is_relative_to(dependency, directory.resolve()) for directory in libraries):
            raise SystemExit(f'Add the Nginx dependency {Path(path).name} to {source / "lib"}')


def stage_release(archive, product, temporary):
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
            VERSION, PLATFORM, BUNDLE, PYTHON_ABI,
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
            elif top in ('bin', 'web', 'robot-skills', 'defaults') or key.parts[:2] == ('robot-bundles', BUNDLE) or (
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
                 f'robot-bundles/{BUNDLE}/bundle.yaml',
                 f'robot-bundles/{BUNDLE}/bin/AbilityFramework',
                 f'robot-bundles/{BUNDLE}/bin/semantic-pilot',
                 f'robot-bundles/{BUNDLE}/bin/semantic-robot-instance'):
        if not (product / path).is_file():
            raise SystemExit(f'Missing required release entry: {path}')


def share_identical_files(paths):
    """Preserve each pathname and remove extra copies of immutable release files."""
    copies = {}
    removed = 0
    total = 0
    for path in paths:
        if path.is_symlink() or not path.is_file():
            continue
        info = path.stat()
        key = (info.st_size, info.st_mode, sha256(path))
        original = copies.setdefault(key, path)
        if original == path or path.samefile(original):
            continue
        path.unlink()
        os.link(original, path)
        removed += 1
        total += info.st_size
    return removed, total


def deduplicate_libraries(directory):
    # Wheel installers represent SONAME aliases as regular files. Only group
    # names of one library, and retain distinct versions when their bytes differ.
    aliases = {}
    for path in sorted(directory.glob('*.so*')):
        match = re.fullmatch(r'(lib.+?\.so)(?:\.\d+)*', path.name)
        if match:
            aliases.setdefault(match[1], []).append(path)
    counts = bytes_saved = 0
    for paths in aliases.values():
        if len(paths) > 1:
            count, saved = share_identical_files(paths)
            counts += count
            bytes_saved += saved
    print(f'Shared native library aliases: {counts} copies, {bytes_saved} bytes', flush=True)


def patch_semantic_sources(temporary, component, paths, patches):
    source = (HERE.parent / 'semantic').resolve()
    patched = temporary / f'semantic-{component}-src'
    replacements = {}
    for name in paths:
        destination = patched / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        # The vendored files can have CRLF line endings in a clean checkout.
        # Apply the LF patches to the normalized copy used by Go's overlay.
        destination.write_bytes((source / name).read_bytes().replace(b'\r\n', b'\n'))
        replacements[str(source / name)] = str(destination.resolve())
    for patch in patches:
        subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-i', PATCHES / component / patch],
                       cwd=patched, check=True)
    overlay = patched / 'overlay.json'
    overlay.write_text(json.dumps({'Replace': replacements}), encoding='utf-8')
    return source, overlay.resolve()


def build_compatible_server(product, temporary, *, wait_for_robot=None, fresh_model_connections=False, early_eof_retry=False):
    if wait_for_robot is None:
        wait_for_robot = os.environ.get('EMBODIED_GUEST_WAIT_ROBOT_READY') == '1'
    source, overlay = patch_semantic_sources(temporary, 'server', (
        'internal/bootstrap/robot_map_checkpoint.go', 'internal/robot/service.go',
        'internal/store/robot.go', 'internal/workflow/scheduler.go',
        'internal/simulation/client.go', 'internal/simulation/viewer_scene.go',
        'internal/simulation/client_lifecycle_timeout_test.go',
        'internal/bootstrap/managed_robot_runtime.go', 'internal/robotruntime/catalog.go',
        'internal/simulation/robot_lifecycle.go', 'internal/simulation/robot_lifecycle_test.go',
        'internal/simulation/registry.go', 'internal/simulation/catalog_timeout_test.go',
        'internal/server/http/router.go',
    ) + (('internal/agent/kernel/factory.go',) if fresh_model_connections else ()),
       ('paired-pilot-checkpoint.patch', 'viewer-download-timeout.patch',
        'managed-startup-budget.patch', 'scene-start-budget.patch', 'embodied-dev-api.patch')
       + (('robot-skill-handoff.patch',) if wait_for_robot else ())
       + (('deepseek-transport.opt-in.patch',) if fresh_model_connections else ())
       + (('deepseek-early-eof.opt-in.patch',) if early_eof_retry else ()))
    env = dict(os.environ, CGO_ENABLED='1', CC='x86_64-linux-musl-gcc', GOOS='linux', GOARCH='amd64')
    subprocess.run(['go', 'build', '-overlay', str(overlay), '-trimpath', '-buildvcs=false', '-tags=musl,netgo,osusergo',
                    '-ldflags=-linkmode=external -extldflags=-static', '-o',
                    product / 'bin/semantic-server', './cmd/semantic-server'],
                   cwd=source, env=env, check=True)


def build_compatible_pilot(product, temporary):
    source, overlay = patch_semantic_sources(temporary, 'pilot', (
        'internal/pilot/abilityframework.go', 'internal/pilot/abilityframework_test.go',
    ), ('task-status-retry.patch', 'embodied-pilot.patch'))
    binary = temporary / 'semantic-pilot'
    env = dict(os.environ, CGO_ENABLED='0', GOOS='linux', GOARCH='amd64')
    subprocess.run(['go', 'build', '-overlay', str(overlay), '-trimpath', '-buildvcs=false', '-tags=netgo,osusergo',
                    '-o', binary, './cmd/semantic-pilot'], cwd=source, env=env, check=True)
    installed = product / 'bin/semantic-pilot'
    bundle_binary = product / 'robot-bundles' / BUNDLE / 'bin/semantic-pilot'
    binary.replace(installed)
    bundle_binary.unlink()
    os.link(installed, bundle_binary)


def build_compatible_studio(product, temporary):
    studio = temporary / 'semantic-web'
    studio_repo = os.environ.get('EMBODIED_STUDIO_REPO') or LOCK['SEMANTIC_WEB_REPOSITORY']
    studio_ref = LOCK['SEMANTIC_WEB_REF']
    studio_revision = LOCK['SEMANTIC_WEB_REVISION']
    subprocess.run(['git', '-c', 'advice.detachedHead=false', 'clone', '--quiet', '--depth', '1',
                    '--branch', studio_ref, '--', studio_repo, studio], check=True)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=studio, text=True).strip()
    if revision != studio_revision:
        raise SystemExit(f'Studio revision mismatch: expected {studio_revision}, got {revision}')
    subprocess.run(['git', 'apply', PATCHES / 'studio' / 'studio-viewer.patch'], cwd=studio, check=True)
    subprocess.run(['npm', 'ci', '--no-audit', '--no-fund'], cwd=studio, check=True)
    studio_env = dict(os.environ, VITE_STUDIO_FIXTURES='false', VITE_DEVICE_FIXTURES='false')
    subprocess.run(['npm', 'run', 'build'], cwd=studio, env=studio_env, check=True)
    shutil.rmtree(product / 'web')
    shutil.copytree(studio / 'dist', product / 'web')


def stage_robot_python(product, temporary, compat, framework, instance_launcher):
    python = product / 'python'
    bundle = product / 'robot-bundles' / BUNDLE
    venv = bundle / 'python/venv'
    site_packages = venv / f'lib/python{PYTHON_ABI}/site-packages'
    uv = product / 'bin/uv'
    env = dict(os.environ, UV_OFFLINE='1', UV_NO_CONFIG='1', UV_PYTHON_DOWNLOADS='never',
               UV_NO_PROGRESS='1', UV_CACHE_DIR=str(temporary / 'uv-cache'))
    wheels = sorted((bundle / 'wheels').glob('*.whl'))
    if not wheels:
        raise SystemExit(f'No offline Python wheels in {bundle}')
    subprocess.run([uv, 'venv', '--relocatable', '--python', python / PYTHON_PATH, venv],
                   env=env, check=True)
    # Both paths are in the same temporary tree. Dropping the cache after
    # staging leaves the installed files intact without another wheel copy.
    subprocess.run([uv, 'pip', 'install', '--python', venv / 'bin/python', '--link-mode', 'hardlink',
                    '--no-index', '--no-deps', *wheels], env=env, check=True)
    if 'managed-cycles' in compat:
        compat = set(compat) | {'managed-threads', 'managed-accel', 'managed-gate'}
    ability_patches = []
    if 'ability-worker' in compat:
        ability_patches.extend(('ability-bootstrap.patch', 'collision-only-kinematics.patch',
                                'navigation-stop-dispatch.patch'))
    if 'waypoint-ik' in compat:
        ability_patches.append('bilateral-waypoint-step.patch')
    if any(option in compat for option in ('managed-sensor', 'managed-vision', 'managed-gate')):
        ability_patches.append('managed-sensor.opt-in.patch')
        shutil.copyfile(HERE / 'managed_sensor.py', site_packages / 'r1pro_abilities/managed_sensor.py')
    if 'managed-threads' in compat:
        ability_patches.append('managed-threads.opt-in.patch')
        dest = site_packages / 'r1pro_abilities'
        shutil.copyfile(HERE / 'managed_threads.py', dest / 'managed_threads.py')
    if 'managed-accel' in compat:
        ability_patches.append('managed-accel.opt-in.patch')
        dest = site_packages / 'r1pro_abilities'
        shutil.copyfile(HERE / 'managed_accel.py', dest / 'managed_accel.py')
    if 'managed-vision' in compat or 'managed-gate' in compat:
        ability_patches.append('native-camera-clock.opt-in.patch')
        shutil.copyfile(HERE / 'managed_vision.py', site_packages / 'r1pro_abilities/managed_vision.py')
    if 'managed-gate' in compat:
        ability_patches.extend(('native-frame-gate.opt-in.patch', 'published-depth.opt-in.patch'))
        shutil.copyfile(HERE / 'managed_published_depth.py', site_packages / 'r1pro_abilities/managed_published_depth.py')
        shutil.copyfile(HERE / 'managed_gate.py', site_packages / 'r1pro_abilities/managed_gate.py')
    if 'managed-cycles' in compat:
        ability_patches.append('managed-cycles.opt-in.patch')
        pkg = site_packages / 'r1pro_abilities'
        shutil.copyfile(HERE / 'managed_cycles.py', pkg / 'managed_cycles.py')
        shutil.copyfile(HERE.parents[1] / 'scripts/bench/guest_feedback_trace.py', pkg / 'feedback_trace.py')
    if 'managed-threads' in compat or 'managed-accel' in compat:
        build_scheduler_library(site_packages / 'r1pro_abilities/libembodied_sched.so')
    for patch in ability_patches:
        subprocess.run(['patch', '--batch', '--forward', '--fuzz=0', '-p1',
                        '-i', PATCHES / 'ability' / patch], cwd=site_packages, check=True)
    if instance_launcher is not None:
        (bundle / 'bin/semantic-robot-instance').write_bytes(instance_launcher)
        print(f'Robot instance launcher override SHA-256 {hashlib.sha256(instance_launcher).hexdigest()}', flush=True)
    if framework is not None:
        (bundle / 'bin/AbilityFramework').write_bytes(framework)
        manifest = bundle / 'bundle.yaml'
        text = manifest.read_text(encoding='utf-8')
        text, count = re.subn(r'^([ \t]+readinessTimeout:)[ \t]+\S+[ \t]*$', r'\1 60m', text,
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

    deduplicate_libraries(site_packages / 'cmeel.prefix/lib')

    # The FUSE overlay copy does not preserve mtimes. Compile the staged sources by hash.
    subprocess.run([python / PYTHON_PATH, '-I', '-S', '-m', 'compileall', '-q', '-f',
                    '--invalidation-mode', 'unchecked-hash', '-s', product,
                    '-p', '/opt/embodied-platform', python / f'lib/python{PYTHON_ABI}',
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
                if not _is_relative_to(target, python):
                    raise SystemExit(f'Virtual environment links outside the staged Python: {path}')
                path.unlink()
                path.symlink_to(os.path.relpath(target, path.parent))
    settings = venv / 'pyvenv.cfg'
    settings.write_text(settings.read_text().replace(str(python), '/opt/embodied-platform/python'))


def main():
    args = parse_args()
    if sys.platform != 'linux' or os.uname().machine != 'x86_64':
        raise SystemExit('Guest overlay staging requires a Linux x86_64 build host.')

    print(f'Verifying pinned Semantic {VERSION} release archive', flush=True)
    if sha256(args.archive) != LOCK['SEMANTIC_RELEASE_SHA256']:
        raise SystemExit(f'Archive SHA-256 mismatch. Obtain the pinned release from {LOCK["SEMANTIC_RELEASE_URL"]}')

    framework = guest_override(args.ability_framework_bin, 'AbilityFramework', 'EMBODIED_AF_STARTUP_TIMEOUT_SECONDS')
    instance_launcher = guest_override(args.robot_instance_bin, 'Robot instance launcher', 'EMBODIED_ABILITY_POLL_INTERVAL')
    output = args.out.absolute()
    if output.is_symlink() or (output.exists() and (not output.is_dir() or any(output.iterdir()))):
        raise SystemExit(f'Output must be a new or empty directory: {output}')

    python_root = args.python_root.resolve(strict=True)
    if python_root in (Path('/'), Path('/usr'), Path('/usr/local')):
        raise SystemExit('Pass the isolated standalone CPython prefix, such as a uv-managed Python directory')
    subprocess.run([python_root / PYTHON_PATH, '-I', '-c',
                    'import platform, sys; assert sys.version_info[:2] == tuple(map(int, sys.argv[1].split("."))); '
                    'assert platform.machine() == "x86_64" and platform.libc_ver()[0] == "glibc"', PYTHON_ABI],
                   check=True)

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.embodied-guest-', dir=output.parent) as work:
        temporary = Path(work)
        root = temporary / 'rootfs'
        product = root / 'opt/embodied-platform'
        product.mkdir(parents=True)
        stage_release(args.archive, product, temporary)
        if 'pilot' in args.compat:
            build_compatible_pilot(product, temporary)
        else:
            count, saved = share_identical_files((product / 'robot-bundles' / BUNDLE / 'bin/semantic-pilot',
                                                   product / 'bin/semantic-pilot'))
            print(f'Shared Pilot binaries: {count} copies, {saved} bytes', flush=True)
        if 'server' in args.compat:
            build_compatible_server(product, temporary)
        if 'studio' in args.compat:
            build_compatible_studio(product, temporary)
        stage_glibc(root, product, args.glibc_root)
        if args.deepseek_nginx_dir:
            stage_deepseek_proxy(root, product, args.deepseek_nginx_dir)
        shutil.copytree(python_root, product / 'python', symlinks=True)
        if not _is_relative_to((product / 'python' / PYTHON_PATH).resolve(), product / 'python'):
            raise SystemExit('The standalone Python executable links outside its staged prefix')
        stage_robot_python(product, temporary, args.compat, framework, instance_launcher)

        for name in ('etc/ssl/certs/ca-certificates.crt', 'etc/pki/tls/certs/ca-bundle.crt'):
            if (args.glibc_root / name).is_file():
                shutil.copyfile(args.glibc_root / name, product / 'ca-certificates.crt')
                break
        else:
            raise SystemExit(f'Missing system CA bundle in {args.glibc_root}')

        guest_config = root / 'etc/embodied-platform'
        guest_config.mkdir(parents=True)
        config_text = args.config.read_text(encoding='utf-8-sig')
        if re.search(r'^\s*(?:export\s+)?SEMANTIC_ADMIN_PASSWORD\s*=', config_text, re.MULTILINE):
            raise SystemExit('Configure an admin password file path in config.env instead of a password value')
        if 'server' in args.compat:
            # The compatible Server also leaves this budget available to the scene lifecycle.
            readiness = '60m' if framework is not None else '8m'
            config_text = (f': "${{SEMANTIC_ROBOT_RUNTIME_READINESS_TIMEOUT:={readiness}}}"\n'
                           ': "${EMBODIED_MUJOCO_SCENE_START_TIMEOUT_SECONDS:=3600}"\n' + config_text)
        if framework is not None:
            config_text = ('EMBODIED_AF_STARTUP_TIMEOUT_SECONDS=600\nGLOG_minloglevel=1\n'
                           'PYTHONDONTWRITEBYTECODE=1\n' + config_text)
        if instance_launcher is not None:
            config_text = 'EMBODIED_ABILITY_POLL_INTERVAL=2s\n' + config_text
        (guest_config / 'config.env').write_text(config_text, encoding='utf-8')
        (product / 'init.sh').write_text((HERE / 'init.sh').read_text(encoding='utf-8'), encoding='utf-8')
        (product / 'init.sh').chmod(0o755)
        shutil.copyfile(HERE / 'verify.py', product / 'verify.py')
        shutil.copyfile(HERE / 'ability_exchange.py', product / 'ability_exchange.py')
        shutil.copyfile(HERE / 'bundle.lock', product / 'bundle.lock')
        if output.exists():
            output.rmdir()
        os.rename(root, output)

    print(f'Guest overlay is ready: {output}')


if __name__ == '__main__':
    main()
