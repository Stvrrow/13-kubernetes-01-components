#!/usr/bin/env python3
"""Запуск проверок в терминале с сохранением фактического вывода."""
from pathlib import Path
import shlex
import subprocess
import sys

base = Path(__file__).resolve().parent
stage = sys.argv[1]
helm = '../12-kubernetes-09-helm/bin/helm'
commands = {
    '01-resources': [['python3', 'calculate.py', 'resources']],
    '02-failures': [['python3', 'calculate.py', 'failures']],
    '03-helm': [
        [helm, 'lint', 'packages/micro-app-0.1.0.tgz', '-f', 'values/dev.yaml', '--strict'],
        [helm, 'lint', 'packages/micro-app-0.1.0.tgz', '-f', 'values/prod.yaml', '--strict'],
        [helm, 'template', 'project', 'packages/micro-app-0.1.0.tgz', '-n', 'project-prod', '-f', 'values/prod.yaml'],
    ],
}[stage]
transcript = []
for command in commands:
    prompt = '$ ' + shlex.join(command)
    print(prompt, flush=True)
    result = subprocess.run(command, cwd=base, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=30)
    transcript.append(prompt + '\n' + result.stdout)
    if 'template' in command:
        # Полный результат сохранён отдельно; в окне — только параметры расчёта.
        import yaml
        (base / 'rendered/project-prod.yaml').write_text(result.stdout)
        for doc in yaml.safe_load_all(result.stdout):
            if doc and doc.get('kind') == 'Deployment':
                spec = doc['spec']
                container = spec['template']['spec']['containers'][0]
                print(f'{doc["kind"]} {doc["metadata"]["name"]}: replicas={spec["replicas"]}, '
                      f'requests={container["resources"]["requests"]}', flush=True)
    else:
        print(result.stdout, flush=True)
    if result.returncode:
        raise SystemExit(result.returncode)
(base / 'evidence' / (stage + '.txt')).write_text('\n'.join(transcript))
