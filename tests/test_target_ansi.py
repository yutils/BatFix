# -*- coding: utf-8 -*-
"""
Regression suite for the ANSI/GBK target (the default) and the UTF-8 target.

Key invariants for ANSI output:
  * bytes are valid GBK, no BOM, CRLF only
  * exactly one `chcp 936 >nul`, on line 2 when `@echo off` is line 1
  * NO line-tail padding (GBK's second byte never runs into 0x0D)
  * characters GBK cannot represent become exactly one '?' each and are warned
"""
import os, sys, shutil, subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(ROOT)
VER = open(os.path.join(PROJ, 'VERSION'), 'r', encoding='utf-8').read().strip()
EXE = os.path.join(PROJ, 'dist', 'BatFix_v%s.exe' % VER)
W = os.path.join(ROOT, 'target_ansi')
OUT = os.path.join(W, 'out')
REP = os.path.join(W, 'report.tsv')
if os.path.isdir(W):
    shutil.rmtree(W)
os.makedirs(OUT)

failures = []


def ck(cond, msg):
    print('  %-4s %s' % ('OK' if cond else 'FAIL', msg))
    if not cond:
        failures.append(msg)


def run(args, timeout=40):
    return subprocess.run([EXE] + args, capture_output=True, timeout=timeout)


def write(name, text, enc='utf-8', bom=False):
    data = text.encode(enc)
    if bom:
        data = b'\xef\xbb\xbf' + data
    p = os.path.join(W, name)
    with open(p, 'wb') as f:
        f.write(data)
    return p


def rd(p):
    with open(p, 'rb') as f:
        return f.read()


def crlf_only(d):
    for i, c in enumerate(d):
        if c == 0x0A and (i == 0 or d[i - 1] != 0x0D):
            return False
        if c == 0x0D and (i + 1 >= len(d) or d[i + 1] != 0x0A):
            return False
    return True


print('BatFix v%s  目标编码专项（默认 ANSI/GBK）' % VER)
print('=' * 62)

# ---------------------------------------------------------------- 1. default ANSI
print('[1] 默认目标 = ANSI/GBK')
src = write('a_utf8.bat',
            '@echo off\r\necho 中文测试\r\nset "v=中文值"\r\necho 行尾中文\r\n')
r = run(['--cli', '--no-backup', '--out', OUT, '--report', REP, src])
ck(r.returncode == 0, 'CLI 退出码 0')
p = os.path.join(OUT, 'a_utf8.bat')
ck(os.path.isfile(p), '输出文件存在')
d = rd(p)
ck(not d.startswith(b'\xef\xbb\xbf'), '无 BOM')
ck(b'chcp 936 >nul' in d, '插入 chcp 936 >nul')
ck(b'chcp 65001' not in d, '不含 chcp 65001')
ck(crlf_only(d), '仅 CRLF')
try:
    text = d.decode('gbk')
    gbk_ok = True
except UnicodeDecodeError:
    text, gbk_ok = '', False
ck(gbk_ok, '输出是合法 GBK')
ck('中文测试' in text and '行尾中文' in text, 'GBK 中文可还原')
ck('set "v=中文值"' in text, 'set 值未被追加空格')
ck(all(not ln.endswith(b' ') for ln in d.split(b'\r\n')), 'ANSI 模式不补行尾空格')
rep = open(REP, 'r', encoding='utf-8').read()
ck('TARGET=ANSI 936' in rep, '报告记录 TARGET=ANSI 936')
ck('PAD=0' in rep, '报告 PAD=0')
ck('LOSSY=0' in rep, '报告 LOSSY=0')

# ---------------------------------------------------------------- 2. explicit UTF-8
print('[2] --utf8 仍输出 UTF-8 无 BOM + chcp 65001')
r = run(['--cli', '--utf8', '--no-backup', '--out', os.path.join(W, 'out_u8'), src])
p = os.path.join(W, 'out_u8', 'a_utf8.bat')
d = rd(p)
try:
    d.decode('utf-8')
    u8_ok = True
except UnicodeDecodeError:
    u8_ok = False
ck(r.returncode == 0 and u8_ok, '输出是合法 UTF-8')
ck(b'chcp 65001 >nul' in d, 'chcp 65001')
ck(any(ln.endswith(b' ') for ln in d.split(b'\r\n')), 'UTF-8 模式补行尾空格')

# ---------------------------------------------------------------- 3. aliases
print('[3] --target / --ansi / --gbk 别名')
for tag, args, needle in (
    ('target gbk', ['--target', 'gbk'], b'chcp 936 >nul'),
    ('target ansi', ['--target', 'ansi'], b'chcp 936 >nul'),
    ('target utf8', ['--target', 'utf8'], b'chcp 65001 >nul'),
    ('--ansi', ['--ansi'], b'chcp 936 >nul'),
    ('--gbk', ['--gbk'], b'chcp 936 >nul'),
):
    od = os.path.join(W, 'out_' + tag.replace(' ', '_'))
    r = run(['--cli'] + args + ['--no-backup', '--out', od, src])
    d2 = rd(os.path.join(od, 'a_utf8.bat'))
    ck(r.returncode == 0 and needle in d2, tag + ' -> ' + needle.decode())

# ---------------------------------------------------------------- 4. GBK is stable
print('[4] GBK 输入在 ANSI 目标下不变（幂等）')
p = write('d_gbk.bat', '@echo off\r\nchcp 936 >nul\r\necho 已是GBK\r\n', enc='gbk')
before = rd(p)
r = run(['--cli', '--no-backup', p])
ck(r.returncode == 0 and rd(p) == before, 'GBK 文件原地转换字节不变')

# ---------------------------------------------------------------- 5. BOM / UTF-16
print('[5] BOM 与 UTF-16 输入 -> GBK')
for name, payload, needle in (
    ('e_bom.bat', b'\xef\xbb\xbf' + '@echo off\r\necho 带BOM\r\n'.encode('utf-8'), '带BOM'),
    ('f_utf16.bat', '@echo off\r\necho UTF16中文\r\n'.encode('utf-16'), 'UTF16中文'),
):
    p = os.path.join(W, name)
    open(p, 'wb').write(payload)
    od = os.path.join(W, 'out_' + name)
    r = run(['--cli', '--no-backup', '--out', od, p])
    d2 = rd(os.path.join(od, name))
    ck(r.returncode == 0 and not d2.startswith(b'\xef\xbb\xbf') and b'chcp 936' in d2,
       name + ' 输出无 BOM 且 chcp 936')
    ck(needle in d2.decode('gbk', 'replace'), name + ' 中文可还原')

# ---------------------------------------------------------------- 6. lossy chars
print('[6] GBK 无法表示的字符 -> 每个字符一个 ?')
p = write('g_emoji.bat', '@echo off\r\necho 表情 😀🎉\r\n')
rep2 = os.path.join(W, 'rep_lossy.tsv')
r = run(['--cli', '--no-backup', '--out', os.path.join(W, 'out_emoji'),
         '--report', rep2, p])
d2 = rd(os.path.join(W, 'out_emoji', 'g_emoji.bat'))
rep_text = open(rep2, 'r', encoding='utf-8').read()
ck(d2.count(b'?') == 2, '两个 emoji -> 恰好两个 ?（实际 %d）' % d2.count(b'?'))
ck('LOSSY=2' in rep_text, '报告 LOSSY=2')
ck('无法用 ANSI' in rep_text and 'UTF-8' in rep_text, '警告提示改用 UTF-8 目标')

# ---------------------------------------------------------------- 7. compound chcp
print('[7] 复合 chcp 命令只改数字，不吞后半条命令')
p = write('h_compound.bat', '@echo off\r\nchcp 65001&echo 中文\r\n')
od = os.path.join(W, 'out_compound')
run(['--cli', '--no-backup', '--out', od, p])
d2 = rd(os.path.join(od, 'h_compound.bat'))
ck(b'chcp 936&echo' in d2, 'chcp 65001&echo -> chcp 936&echo')
ck('中文' in d2.decode('gbk', 'replace'), '& 后的命令保留')

# ---------------------------------------------------------------- 8. pure ASCII
print('[8] 纯 ASCII 文件不插入 chcp')
p = write('i_ascii.bat', '@echo off\r\necho hello\r\n')
for tag, args in (('ansi', []), ('utf8', ['--utf8'])):
    od = os.path.join(W, 'out_ascii_' + tag)
    run(['--cli'] + args + ['--no-backup', '--out', od, p])
    d2 = rd(os.path.join(od, 'i_ascii.bat'))
    ck(b'chcp' not in d2 and d2 == rd(p), 'ASCII / ' + tag + ' 保持原样')

# ---------------------------------------------------------------- 9. idempotent
print('[9] ANSI 输出二次转换幂等')
p = os.path.join(OUT, 'a_utf8.bat')
before = rd(p)
run(['--cli', '--no-backup', p])
ck(rd(p) == before, '二次转换字节不变')

# ---------------------------------------------------------------- 10. real run
print('[10] GBK 文件真实执行，中文显示正常')
p = write('k_run.bat',
          '@echo off\r\necho 中文显示测试\r\necho 标点：【】，、；\r\n')
od = os.path.join(W, 'out_run')
run(['--cli', '--no-backup', '--out', od, p])
bat = os.path.join(od, 'k_run.bat')
ps = subprocess.run(
    ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command',
     "[Console]::OutputEncoding=[Text.Encoding]::GetEncoding(936); & '%s'" % bat],
    capture_output=True, timeout=40)
out = ps.stdout.decode('gbk', 'replace')
ck('中文显示测试' in out, '真实运行输出中文完整')
ck('【】，、；' in out, '中文标点完整')
ck('Active code page' not in out, '无多余 chcp 提示行')

print('=' * 62)
if failures:
    for f in failures:
        print('  FAIL: ' + f)
    sys.exit(1)
print('ALL TARGET-ENCODING CHECKS PASSED')
