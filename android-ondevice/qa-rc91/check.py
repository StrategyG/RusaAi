"""Reproduce RC9.1 structured command checks. Offline; no device, SDK or Qwen."""
import base64
import collections
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
JAVA = HERE.parent / 'app/src/main/java/id/rusaai/ondevice'
INPUT_SHA = '23e12ba28a4229dcd3dc3e3dbdbd8d2cbbb407d6885a4f3b48c6ccac40d1c84c'
PANEL_SHA = 'f942c4368dd85f203fd74ced7f7dcae3acdff5dcbf62e4b4437918e24ccb93b4'


def matches(row, title, body):
    kind, key = row['group'], row['key']
    if kind == 'tolak':
        return title == 'Perlu diperjelas'
    if kind == 'perintah':
        return (title == 'Saran menu' and body.startswith('@' + key + '\n')
                and 'Tidak ada tindakan otomatis.' in body)
    if kind == 'ekstraksi':
        return title == 'Nilai dari isian' and body == key
    if kind == 'kelengkapan':
        if key == 'lengkap':
            return title == 'Lengkap'
        return (key == 'kurang' and title == 'Belum lengkap'
                and (row.get('absent') is None or body == 'Perlu diisi: ' + row['absent'] + '.'))
    if kind != 'draf' or title != 'Draf · belum dikirim':
        return False
    line = body.strip().casefold()
    words = re.findall(r'\b\w+\b', line)
    phrase = ' ' + ' '.join(words) + ' '
    polite = 'tolong mohon boleh bisakah dapatkah bisa silakan harap minta apakah'.split()
    return (4 <= len(words) <= 16 and not re.search(r'[0-9]|[?!.]\s+\w|\n', line)
            and all(' ' + item.casefold() + ' ' in phrase for item in key)
            and any(w in words for w in polite) and 'konfirmasi' in line
            and not re.search(r'\b(sudah|telah|pasti|jamin|diskon|gratis)\b', line))


def main():
    rows = [json.loads(s) for s in (HERE / 'cases.jsonl').read_text(encoding='utf8').splitlines()]
    groups = collections.Counter(row['group'] for row in rows)
    if groups != dict(perintah=350, ekstraksi=250, draf=250, kelengkapan=250, tolak=96):
        raise ValueError('Unexpected coverage')
    prompts = [r[k] for r in rows for k in ('base', 'variant') if k in r]
    # Only pass the prompt to Eval8, not suite, case ID, answer or rubric.
    payload = b''.join(base64.b64encode(q.encode()) + b'\n' for q in prompts)
    if len(set(prompts)) != 2296 or hashlib.sha256(payload).hexdigest() != INPUT_SHA:
        raise ValueError('Missing, reordered or modified input')
    with tempfile.TemporaryDirectory() as tmp:
        javac = ['javac'] if shutil.which('javac') else ['java', '-m', 'jdk.compiler/com.sun.tools.javac.Main']
        src = [JAVA / (c + '.java') for c in ('BantuTepat', 'Bobot8', 'Router8')]
        subprocess.run(javac + ['-encoding', 'UTF-8', '-d', tmp, *src, HERE / 'Eval8.java',
                                HERE / 'Stress91.java'], check=True, timeout=90)
        vm = ['java', '-Xmx240m', '-cp', tmp]
        raw = subprocess.run(vm + ['id.rusaai.ondevice.Eval8'], input=payload,
                             stdout=subprocess.PIPE, check=True, timeout=120).stdout
        outputs = raw.splitlines()
        if len(outputs) != len(prompts):
            raise ValueError('Unexpected output count')
        panels = iter(outputs)
        failures = []
        for row in rows:
            for key in ('base', 'variant'):
                if key in row:
                    title, text = base64.b64decode(next(panels), validate=True).decode().split('\n', 1)
                    if not matches(row, title, text):
                        failures.append((row['suite'], row['id'], key))
        if failures:
            raise SystemExit(f'{len(failures)} failed; first cases: {failures[:10]}')
        # Frozen RC9.1 snapshot, including the text of the clarification panels.
        if hashlib.sha256(b'\n'.join(outputs) + b'\n').hexdigest() != PANEL_SHA:
            raise SystemExit('Panel snapshot changed; review differences before updating the baseline')
        print('PASS @tepat: 2296/2296 inputs; 1100/1100 pairs, 96/96 clarifications; RC9.1 snapshot', flush=True)
        subprocess.run(vm + ['id.rusaai.ondevice.Stress91'], check=True, timeout=150)


if __name__ == '__main__':
    main()
