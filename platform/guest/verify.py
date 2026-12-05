"""Run system and Robot SDK checks directly inside the StarryOS Guest."""

import argparse
import contextlib
import json
import os
import socket
import sqlite3
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import quote


PRODUCT = Path('/opt/embodied-platform')


def verify_system(args):
    system = os.uname()
    cpus = os.cpu_count()
    if args.cpus is not None and cpus != args.cpus:
        raise ValueError(f'Expected {args.cpus} CPUs, observed {cpus}')
    with tempfile.TemporaryDirectory(dir=args.scratch) as directory:
        database = Path(directory) / 'verify.sqlite'
        with contextlib.closing(sqlite3.connect(database)) as writer:
            writer.execute('CREATE TABLE verify (value TEXT NOT NULL)')
            writer.execute('INSERT INTO verify VALUES (?)', ('starryos',))
            writer.commit()
        with contextlib.closing(sqlite3.connect(database)) as reader:
            if reader.execute('SELECT value FROM verify').fetchone() != ('starryos',):
                raise ValueError('SQLite value did not survive closing and reopening the database')

    message = b'guest-loopback'
    with socket.socket() as listener:
        listener.settimeout(5)
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        with socket.create_connection(listener.getsockname(), timeout=5) as client:
            peer, _ = listener.accept()
            with peer:
                peer.settimeout(5)
                client.sendall(message)
                with peer.makefile('rb') as stream:
                    if stream.read(len(message)) != message:
                        raise ValueError('TCP loopback payload differs')

    print(f'PASS system {system.nodename} {system.machine} {system.release} cpus={cpus} '
          'python=ok sqlite_reopen=ok tcp_loopback=ok', flush=True)


def verify_sdk(args):
    from semantic_robot_sdk_r1pro import create_mujoco_sdk

    models = args.asset_root / 'robot'
    urdf = models / 'r1_pro_tote_gripper/meshes/r1_pro_tote_gripper.urdf'
    if not urdf.is_file():
        raise ValueError(f'R1 Pro URDF is missing: {urdf}')
    with create_mujoco_sdk(
        args.endpoint, args.robot, urdf, scene_instance_id=args.scene,
        package_directories=[str(models)], timeout_seconds=args.timeout,
    ) as sdk:
        robot = sdk.state.snapshot()
        scene = sdk.state.scene_snapshot()
        sensors = sdk.sensors.list()
        if robot.robot_id != args.robot or scene.instance_id != args.scene:
            raise ValueError('Robot or scene ID differs from the requested combination')
        if robot.generation != scene.generation:
            raise ValueError('Robot and scene generation differ')
        if robot.base_pose is None or not robot.joint_positions or not sensors:
            raise ValueError('Robot pose, joint state or sensor inventory is missing')
        print(f'PASS sdk-read robot={robot.robot_id} scene={scene.instance_id} '
              f'generation={scene.generation} joints={len(robot.joint_positions)} '
              f'objects={len(scene.objects)} sensors={",".join(sensors)}', flush=True)
        if args.hold:
            held = sdk.safety.hold()
            if held.robot_id != args.robot or held.generation != scene.generation or not held.in_hold:
                raise ValueError('Runtime state did not confirm hold on the checked generation')
            print(f'PASS sdk-hold robot={held.robot_id} generation={held.generation}', flush=True)


def verify_ability(args):
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    endpoint = args.endpoint.rstrip('/')
    with client.open(endpoint + '/api/instance', timeout=10) as response:
        instances = json.load(response)
    with client.open(endpoint + '/api/ability-heartbeat', timeout=10) as response:
        heartbeats = json.load(response)
    running = {
        item['instance_id'] for item in instances
        if item.get('instance_id') and item.get('cr_name') == args.template
        and item.get('ability_name') == args.name and item.get('state', '').lower() == 'running'
    }
    for heartbeat in heartbeats:
        if (heartbeat.get('id') in running and heartbeat.get('abilityName') == args.name
                and heartbeat.get('state', '').lower() == 'running'):
            if args.route_input is not None:
                verify_route(client, endpoint, heartbeat, args.route_input)
            print(f'PASS ability {args.template} name={args.name} instance={heartbeat["id"]}', flush=True)
            return
    raise ValueError(f'{args.template} does not have both Running and a matching heartbeat')


def verify_route(client, endpoint, heartbeat, input_path):
    def request(path, data=None):
        url = endpoint + path
        if data is not None:
            url = urllib.request.Request(url, data=json.dumps(data).encode(),
                                         headers={'Content-Type': 'application/json'})
        with client.open(url, timeout=10) as response:
            return json.load(response)

    name = quote(heartbeat['abilityName'], safe='')
    version = quote(heartbeat['version'], safe='')
    manifest = request(f'/api/manifest/{name}/{version}')
    task = next((item for item in manifest['tasks'] if item.get('taskName') == 'PlanRoute'), None)
    if (task is None or task.get('abilityRole') != 'navigation' or task.get('physical') is not False
            or type(task.get('taskType')) is not int):
        raise ValueError('The navigation manifest must declare a non-physical PlanRoute task')
    route_input = json.loads(input_path.read_text(encoding='utf-8'))
    if not isinstance(route_input, dict):
        raise ValueError('PlanRoute input must be a JSON object')

    path = '/api/ability/' + quote(heartbeat['id'], safe='') + '/api/task/'
    task_id = request(path + 'start', {'task_type': task['taskType'], 'input': route_input})['task_id']
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        response = request(path + 'status', {'task_id': task_id})
        if response.get('status') == 'completed':
            payload = response['payload']
            route = payload.get('result', {}).get('route_ref')
            if payload.get('status') != 'succeeded' or not isinstance(route, str) or not route:
                raise ValueError('PlanRoute completed without a successful route result')
            print(f'PASS plan-route task={task_id} route={route}', flush=True)
            return
        if response.get('status') != 'running':
            raise ValueError(f'PlanRoute task {task_id} returned {response.get("status")}')
        time.sleep(0.5)
    raise ValueError(f'PlanRoute task {task_id} did not complete in 60 seconds')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stages = parser.add_subparsers(dest='stage', required=True)
    system = stages.add_parser('system')
    system.add_argument('--cpus', type=int)
    system.add_argument('--scratch', type=Path)
    system.set_defaults(verify=verify_system)
    sdk = stages.add_parser('sdk')
    sdk.add_argument('--endpoint', required=True)
    sdk.add_argument('--scene', required=True)
    sdk.add_argument('--robot', default='r1_pro_tote_gripper-1')
    sdk.add_argument('--asset-root', type=Path, default=PRODUCT / 'assets/mujoco')
    sdk.add_argument('--timeout', type=float, default=15)
    sdk.add_argument('--hold', action='store_true', help='Verify a hold command in the isolated test scene')
    sdk.set_defaults(verify=verify_sdk)
    ability = stages.add_parser('ability')
    ability.add_argument('--endpoint', required=True)
    ability.add_argument('--template', default='r1pro-navigation')
    ability.add_argument('--name', default='R1ProNavigation.V2')
    ability.add_argument('--route-input', type=Path, help='Submit a fixed JSON input to the declared non-physical PlanRoute task')
    ability.set_defaults(verify=verify_ability)
    args = parser.parse_args()
    try:
        args.verify(args)
    except Exception as error:
        print(f'FAIL {args.stage}: {error}', file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
