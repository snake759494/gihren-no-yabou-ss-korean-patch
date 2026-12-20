"""릴리스 자산 생성: xdelta(무압축), 간편 적용 zip, SHA256SUMS.

py -3.14 tools/make_release.py --version v1.0.0 --src "...(Japan) (Track 1).bin" \
    --dst "...(Korean) (Track 1).bin" --xdelta xdelta.exe [--bundle-xdelta xdelta.exe]
"""
import argparse, glob, hashlib, os, re, shutil, subprocess, sys, tempfile, zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 24), b''): h.update(b)
    return h.hexdigest()

def sync_hashes(version, patch, out):
    """apply.ps1 의 기대 해시를 실제 산출물로 맞추고, 안내 문서에 옛 값이 남아 있으면 중단한다.
    (v1.0.4 는 $EXP_PATCH 가 v1.0.3 값으로 남아 간편 적용이 항상 실패했다: #5)"""
    ps = os.path.join(REPO, 'easy-apply', 'apply.ps1')
    b = open(ps, 'rb').read(); n = b
    for var, h in (('EXP_PATCH', patch), ('EXP_OUT', out)):
        n, c = re.subn(rb"(?m)^(\$%s\s*=\s*')[0-9a-f]{64}'" % var.encode(), lambda m: m[1] + h.encode() + b"'", n)
        if c != 1: sys.exit(f'apply.ps1: ${var} 를 찾지 못했습니다')
    if n != b: open(ps, 'wb').write(n); print('apply.ps1 해시 갱신')
    docs = [os.path.join(REPO, 'README.md')] + glob.glob(os.path.join(REPO, 'easy-apply', '사용법*.txt'))
    for d in docs:
        t = open(d, encoding='utf-8-sig').read()
        for what, v in (('버전', version), ('패치 SHA-256', patch), ('결과 SHA-256', out)):
            if v not in t: sys.exit(f'{os.path.basename(d)}: {what} {v} 가 없습니다. 문서를 고친 뒤 다시 실행하세요.')

def verify_zip(zp, name, src, trk2, out_sha):
    """완성된 zip 을 새 폴더에 풀고, 사용자처럼 .bat 을 실행해 결과까지 확인한다."""
    tmp = tempfile.mkdtemp(prefix='verify_', dir=os.path.join(REPO, 'release'))
    try:
        with zipfile.ZipFile(zp) as z: z.extractall(tmp)
        d = os.path.join(tmp, name)
        for p in (src, trk2): shutil.copy(p, d)
        bat = glob.glob(os.path.join(d, '*.bat'))[0]
        r = subprocess.run(['cmd', '/c', bat], stdin=subprocess.DEVNULL, capture_output=True)
        print(r.stdout.decode('cp949', 'replace'))
        outs = [p for p in glob.glob(os.path.join(d, '*Korean*.bin'))]
        if len(outs) != 1 or sha(outs[0]) != out_sha or not glob.glob(os.path.join(d, '*Korean*.cue')):
            sys.exit('간편 적용 zip 검증 실패')
        print('간편 적용 zip 검증 통과')
    finally: shutil.rmtree(tmp, ignore_errors=True)

def main():
    a = argparse.ArgumentParser()
    a.add_argument('--version', required=True); a.add_argument('--src', required=True)
    a.add_argument('--dst', required=True); a.add_argument('--xdelta', required=True)
    a.add_argument('--bundle-xdelta')
    a.add_argument('--track2', help='원본 Track 2 (주면 완성된 zip 의 .bat 을 실제로 실행해 검증)')
    o = a.parse_args()
    out = os.path.join(REPO, 'release'); os.makedirs(out, exist_ok=True)
    name = f'gihren-no-yabou-ss-korean-{o.version}'
    xd = os.path.join(out, name + '.xdelta')
    subprocess.check_call([o.xdelta, '-e', '-f', '-0', '-S', 'none', '-s', o.src, o.dst, xd])
    hx, hd = sha(xd), sha(o.dst)
    sync_hashes(o.version, hx, hd)
    zp = os.path.join(out, name + '-easy-apply.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        ea = os.path.join(REPO, 'easy-apply')
        for f in sorted(os.listdir(ea)):
            if f != 'README.md': z.write(os.path.join(ea, f), f'{name}/{f}')
        z.write(xd, f'{name}/{name}.xdelta')
        if o.bundle_xdelta: z.write(o.bundle_xdelta, f'{name}/xdelta.exe')
    if o.track2: verify_zip(zp, name, o.src, o.track2, hd)
    rows = [(sha(p), os.path.basename(p)) for p in (xd, zp)]
    rows += [(sha(o.src), '원본 ' + os.path.basename(o.src)), (sha(o.dst), '결과 ' + os.path.basename(o.dst))]
    with open(os.path.join(out, f'SHA256SUMS_{o.version}.txt'), 'w', encoding='utf-8', newline='\n') as f:
        for h, n in rows: f.write(f'{h}  {n}\n')
    for h, n in rows: print(h, n)

if __name__ == '__main__':
    main()
