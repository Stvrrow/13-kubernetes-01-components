#!/usr/bin/env python3
"""Расчёт ёмкости и размещения реплик при отказе одной рабочей ноды."""
import math
import sys

GIB = 1024**3
MB = 10**6
# CPU в millicpu, память в байтах: ГБ и МБ из условия — десятичные.
WORKLOAD = {
    'database': (3, 1000, 4000 * MB),
    'cache': (3, 1000, 4000 * MB),
    'frontend': (5, 200, 50 * MB),
    'backend': (10, 1000, 600 * MB),
}
NODE_CPU = 8000
NODE_MEMORY = 16 * GIB
RESERVED_CPU = 1000
RESERVED_MEMORY = 2 * GIB
APP_CPU = NODE_CPU - RESERVED_CPU
APP_MEMORY = NODE_MEMORY - RESERVED_MEMORY
INITIAL = [
    dict(database=1, cache=1, frontend=2, backend=2),
    dict(database=1, cache=0, frontend=1, backend=3),
    dict(database=1, cache=1, frontend=1, backend=2),
    dict(database=0, cache=1, frontend=1, backend=3),
]


def usage(node):
    return (sum(n * WORKLOAD[k][1] for k, n in node.items()),
            sum(n * WORKLOAD[k][2] for k, n in node.items()))


def check(nodes):
    for k, (replicas, _, _) in WORKLOAD.items():
        assert sum(node[k] for node in nodes) == replicas, k
    for node in nodes:
        cpu, memory = usage(node)
        assert cpu <= APP_CPU and memory <= APP_MEMORY
        assert node['database'] <= 1 and node['cache'] <= 1


def recover(failed):
    nodes = [(i, n.copy()) for i, n in enumerate(INITIAL) if i != failed]
    missing = INITIAL[failed]
    # Вначале stateful-реплики с обязательным разнесением по hostname.
    for component in ('database', 'cache', 'backend', 'frontend'):
        for _ in range(missing[component]):
            for _, node in sorted(nodes, key=lambda pair: usage(pair[1])):
                if component in ('database', 'cache') and node[component]:
                    continue
                cpu, memory = usage(node)
                _, pod_cpu, pod_memory = WORKLOAD[component]
                if cpu + pod_cpu <= APP_CPU and memory + pod_memory <= APP_MEMORY:
                    node[component] += 1
                    break
            else:
                raise AssertionError(f'Cannot place {component} after worker-{failed+1} failure')
    check([node for _, node in nodes])
    return nodes


def resources():
    total_cpu = total_memory = total_pods = 0
    print('Component   Replicas  CPU/pod  RAM/pod,MB  CPU total  RAM total,GB')
    for name, (replicas, cpu, memory) in WORKLOAD.items():
        total_cpu += replicas * cpu
        total_memory += replicas * memory
        total_pods += replicas
        print(f'{name:11} {replicas:8} {cpu/1000:8.1f} {memory/MB:11.0f}'
              f' {replicas*cpu/1000:10.1f} {replicas*memory/10**9:13.2f}')
    print(f'TOTAL: {total_pods} pods, {total_cpu/1000:g} CPU, '
          f'{total_memory/10**9:.2f} GB = {total_memory/GIB:.3f} GiB')
    minimum = max(math.ceil(total_cpu/APP_CPU), math.ceil(total_memory/APP_MEMORY))
    print(f'Worker capacity: 8 CPU / 16 GiB; reserved: 1 CPU / 2 GiB')
    print(f'Application budget per worker: {APP_CPU/1000:g} CPU / {APP_MEMORY/GIB:g} GiB')
    print(f'Workers for load: max(ceil(17/7), ceil({total_memory/GIB:.3f}/14)) = {minimum}')
    print(f'N+1: {minimum} + 1 = {minimum+1} workers')
    print('After one worker failure: 21 CPU / 42 GiB for applications')
    print('Control plane: 3 x (2 CPU / 4 GiB), dedicated')
    print('Cluster total: 7 nodes, 38 CPU / 76 GiB')
    assert total_cpu == 17000 and total_memory == 30250 * MB and total_pods == 21


def failures():
    check(INITIAL)
    print('Initial placement (application budget: 7 CPU / 14 GiB per worker):')
    print('Node      DB  Cache  Frontend  Backend   CPU   RAM,GB')
    for i, node in enumerate(INITIAL):
        cpu, memory = usage(node)
        print(f'worker-{i+1}  {node["database"]:2}  {node["cache"]:5}'
              f'  {node["frontend"]:8}  {node["backend"]:7} {cpu/1000:5.1f} {memory/10**9:8.2f}')
    for failed in range(4):
        print(f'\nFAILURE worker-{failed+1}:')
        for i, node in recover(failed):
            cpu, memory = usage(node)
            print(f'  worker-{i+1}: db={node["database"]}, cache={node["cache"]}, '
                  f'frontend={node["frontend"]}, backend={node["backend"]}; '
                  f'{cpu/1000:.1f} CPU, {memory/10**9:.2f} GB')
        print('  PASS: 21 pods fit; database/cache replicas on separate nodes')
    print('\nPASS: all four single-worker failure scenarios')


if __name__ == '__main__':
    {'resources': resources, 'failures': failures}[sys.argv[1]]()
