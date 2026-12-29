# -*- coding: utf-8 -*-
"""
Behaviour-equivalence test for scripts full of variables, expansions and
file-copy commands ("复制代码 / 变量").

Each case is a real runnable .bat that asserts its own outcome using `if`
and file read-backs and prints ONLY an ASCII marker (CASE_OK / ...). The
same source is executed three ways:
    raw   - original UTF-8 (chcp 65001) file, untouched
    ansi  - converted by BatFix with the default target (ANSI/GBK)
    utf8  - converted by BatFix with --utf8
All three executions must produce identical stdout. This catches semantic
damage that byte-level checks cannot see (a changed `set` value, a broken
`%var%`, a renamed target after `copy`, an `if` that stops matching, ...).
"""
import os, sys, shutil, subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(ROOT)
VER = open(os.path.join(PROJ, 'VERSION'), 'r', encoding='utf-8').read().strip()
EXE = os.path.join(PROJ, 'dist', 'BatFix_v%s.exe' % VER)
W = os.path.join(ROOT, 'vars_copy')
PS = os.path.join(W, 'run_each.ps1')
if os.path.isdir(W):
    shutil.rmtree(W)
os.makedirs(W)


def bat_body(lines):
    """Prepend the canonical UTF-8 header; body lines given without CRLF."""
    head = ['@echo off', 'chcp 65001 >nul']
    return ('\r\n'.join(head + lines) + '\r\n').encode('utf-8')


CASES = [
    # -------------------------------------------------- variables
    ('V01_set_unquoted', bat_body([
        'set a=中文变量',
        'if "%a%"=="中文变量" (echo V01_OK) else (echo V01_FAIL)',
    ])),
    ('V02_set_ref_var', bat_body([
        'set a=中文',
        'set b=%a%后缀',
        'if "%b%"=="中文后缀" (echo V02_OK) else (echo V02_FAIL)',
    ])),
    ('V03_quoted_special', bat_body([
        'set "s=a=b,;()"',
        'if "%s%"=="a=b,;()" (echo V03_OK) else (echo V03_FAIL)',
    ])),
    ('V04_delayed_expansion', bat_body([
        'setlocal enabledelayedexpansion',
        'set "a=初始"',
        'if 1==1 (',
        '    set "a=中文更新"',
        '    set b=!a!尾部',
        ')',
        'if "!b!"=="中文更新尾部" (echo V04_OK) else (echo V04_FAIL)',
        'endlocal',
    ])),
    ('V05_chinese_var_name', bat_body([
        'set 变量名=中文值',
        'if "%变量名%"=="中文值" (echo V05_OK) else (echo V05_FAIL)',
    ])),
    ('V06_tail_is_var', bat_body([
        'set x=中文',
        'set y=%x%',
        'if "%y%"=="中文" (echo V06_OK) else (echo V06_FAIL)',
    ])),
    ('V07_set_arith', bat_body([
        'set /a n=10+20',
        'if %n%==30 (echo V07_OK) else (echo V07_FAIL)',
    ])),
    ('V08_call_label_args', bat_body([
        'call :sub 参数中文',
        'goto :done',
        ':sub',
        'if "%~1"=="参数中文" (echo V08_OK) else (echo V08_FAIL)',
        'exit /b 0',
        ':done',
        'if exist "%~dp0" (echo V08_DIR_OK)',
    ])),
    ('V08b_goto_cn_label', bat_body([
        'goto 中文目标',
        'echo V08b_WRONG',
        ':中文目标',
        'echo V08b_OK',
    ])),
    ('V09_for_var', bat_body([
        'for %%i in (一 二 三) do if "%%i"=="二" echo V09_OK',
    ])),
    ('V10_for_f_tokens', bat_body([
        'for /f "tokens=1,2 delims=," %%a in ("中文一,中文二") do if "%%b"=="中文二" (echo V10_OK) else (echo V10_FAIL)',
    ])),
    ('V11_for_set_dynamic', bat_body([
        'setlocal enabledelayedexpansion',
        'for %%i in (甲 乙) do set "k_%%i=%%i值"',
        'if "!k_乙!"=="乙值" (echo V11_OK) else (echo V11_FAIL)',
        'endlocal',
    ])),
    ('V12_if_var_cmp', bat_body([
        'set a=中文变量',
        'if "%a%"=="中文变量" echo V12_OK',
        'if not "%a%"=="其它" echo V12_NOT_OK',
    ])),
    ('V13_percent_star', bat_body([
        'set all=%*',
        'if "%~n0"=="V13_percent_star" (echo V13_OK) else (echo V13_FAIL)',
    ])),

    # -------------------------------------------------- copy / move / ren / del
    ('C01_copy_quoted', bat_body([
        'echo 源文件内容中文>"源.txt"',
        'copy /Y "源.txt" "副本.txt" >nul',
        'set "c="',
        'set /p c=<"副本.txt"',
        'if "%c%"=="源文件内容中文" (echo C01_OK) else (echo C01_FAIL)',
    ])),
    ('C02_redirect_cn_target', bat_body([
        'echo 重定向内容>结果文件',
        'set "c="',
        'set /p c=<"结果文件"',
        'if "%c%"=="重定向内容" (echo C02_OK) else (echo C02_FAIL)',
    ])),
    ('C03_copy_tail_cn', bat_body([
        'echo 复制内容>"源文件.txt"',
        '(',
        'copy /Y "源文件.txt" 目标副本',
        ') >nul',
        'if exist "目标副本" (echo C03_EXISTS) else (echo C03_MISSING)',
        'set "c="',
        'set /p c=<"目标副本"',
        'if "%c%"=="复制内容" (echo C03_OK) else (echo C03_FAIL)',
    ])),
    ('C04_move_cn', bat_body([
        'echo 移动内容>"移动源.txt"',
        '(',
        'move /Y "移动源.txt" 移动后名称',
        ') >nul',
        'if exist "移动后名称" if not exist "移动源.txt" (echo C04_OK) else (echo C04_FAIL)',
    ])),
    ('C05_ren_cn', bat_body([
        'echo 重命名内容>"旧名.txt"',
        'ren "旧名.txt" 新名字',
        'set "c="',
        'set /p c=<"新名字"',
        'if "%c%"=="重命名内容" (echo C05_OK) else (echo C05_FAIL)',
    ])),
    ('C06_del_cn', bat_body([
        'del 待删中文文件',
        'if not exist "待删中文文件" (echo C06_OK) else (echo C06_FAIL)',
    ]), {'待删中文文件': b'delete me\r\n'}),
    ('C07_md_cd_cn', bat_body([
        'md 中文目录',
        'if not exist "中文目录" (echo C07_MD_FAIL)',
        'pushd 中文目录',
        'echo 目录内文件 > 内文件.txt',
        'if exist "内文件.txt" (echo C07_OK) else (echo C07_FAIL)',
        'popd',
    ])),
    # Copy into an existing directory named in Chinese, with the target
    # UNQUOTED at the end of the line: the tool quotes it, and `copy` must
    # still recognise it as a directory (not rename the file).
    ('C08_copy_to_cn_dir', bat_body([
        'echo 目录复制内容>"源文件.txt"',
        'md "已有子目录"',
        'copy /Y "源文件.txt" 已有子目录',
        'set "c="',
        'set /p c=<"已有子目录\\源文件.txt"',
        'if "%c%"=="目录复制内容" (echo C08_OK) else (echo C08_FAIL)',
    ])),
    ('C09_var_path_copy', bat_body([
        'set "d=变量目录"',
        'md "%d%"',
        'set "src=变量源.txt"',
        'echo 变量路径内容>"%src%"',
        'copy /Y "%src%" "%d%\\子文件.txt" >nul',
        'set "c="',
        'set /p c=<"%d%\\子文件.txt"',
        'if "%c%"=="变量路径内容" (echo C09_OK) else (echo C09_FAIL)',
    ])),

    # -------------------------------------------------- echo Chinese tail
    ('E01_echo_cn_tail', bat_body([
        'echo 中文输出',
    ])),
    # extra variable-building cases
    ('V14_var_concat', bat_body([
        'set a=一',
        'set b=%a%二',
        'set c=%b%%a%',
        'if "%c%"=="一二一" (echo V14_OK) else (echo V14_FAIL)',
    ])),
    ('V15_empty_var_default', bat_body([
        'set "e="',
        'if "%e%"=="" (echo V15_OK) else (echo V15_FAIL)',
        'if defined e (echo V15_DEFINED) else (echo V15_UNDEF)',
    ])),
    ('V16_if_exist_varfile', bat_body([
        'set "fn=文件存在检查.txt"',
        'if exist "%fn%" (echo V16_OK) else (echo V16_FAIL)',
    ]), {'文件存在检查.txt': b'x\r\n'}),
    ('C10_copy_var_cn_target', bat_body([
        'echo 变量目标内容>"源.txt"',
        'set "t=变量目标"',
        'copy /Y "源.txt" %t%',
        'set "c="',
        'set /p c=<"变量目标"',
        'if "%c%"=="变量目标内容" (echo C10_OK) else (echo C10_FAIL)',
    ])),
    ('C11_copy_concat_tail', bat_body([
        'echo 拼接复制内容>"前.txt"',
        'set "s=前"',
        'copy /Y "%s%.txt" 拼接目标',
        'set "c="',
        'set /p c=<"拼接目标"',
        'if "%c%"=="拼接复制内容" (echo C11_OK) else (echo C11_FAIL)',
    ])),
    # Embedded `set` inside if / for: a space appended at the end of the line
    # would become PART OF THE VALUE. These MUST still compare equal.
    ('V17_if_embedded_set', bat_body([
        'set cond=1',
        'if "%cond%"=="1" set v=中文值',
        'if "%v%"=="中文值" (echo V17_OK) else (echo V17_FAIL)',
    ])),
    ('V18_for_embedded_set', bat_body([
        'for %%i in (1) do set w=中文内容',
        'if "%w%"=="中文内容" (echo V18_OK) else (echo V18_FAIL)',
    ])),
    ('V19_ampersand_embedded_set', bat_body([
        'set a=1 & set z=尾值',
        'if "%z%"=="尾值" (echo V19_OK) else (echo V19_FAIL)',
    ])),
    ('C12_if_embedded_copy', bat_body([
        'echo 内嵌复制内容>"s.txt"',
        'if 1==1 copy /Y "s.txt" 内嵌目标',
        'set "c="',
        'set /p c=<"内嵌目标"',
        'if "%c%"=="内嵌复制内容" (echo C12_OK) else (echo C12_FAIL)',
    ])),
]

PS_SCRIPT = r'''param([string]$ListFile, [string]$OutFile)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$rows = Get-Content -LiteralPath $ListFile -Encoding UTF8
$sb = New-Object System.Text.StringBuilder
foreach ($line in $rows) {
    if ([string]::IsNullOrWhiteSpace($line)) { continue }
    $parts = $line -split "`t", 3
    $label = $parts[0]
    $path  = $parts[1]
    [Console]::OutputEncoding = [Text.Encoding]::GetEncoding([int]$parts[2])
    Push-Location -LiteralPath (Split-Path -Parent $path)
    try {
        $o = & $path 2>&1 | Out-String
    } finally {
        Pop-Location
    }
    [void]$sb.AppendLine("### " + $label)
    [void]$sb.AppendLine($o.TrimEnd())
}
[IO.File]::WriteAllText($OutFile, $sb.ToString(), (New-Object Text.UTF8Encoding($false)))
'''

failures = []
print('BatFix v%s  变量 / 复制 / 参数 行为一致性测试' % VER)
print('=' * 64)


def write_case(path, data, extra):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)
    for name, content in (extra or {}).items():
        with open(os.path.join(d, name), 'wb') as f:
            f.write(content)


runs = []          # (case_name, mode, dir)
for name, data, *rest in CASES:
    extra = rest[0] if rest else None
    for mode, args in (('raw', None), ('ansi', []), ('utf8', ['--utf8'])):
        d = os.path.join(W, name, mode)
        bat = os.path.join(d, name + '.bat')
        write_case(bat, data, extra)
        if args is not None:
            r = subprocess.run([EXE, '--cli', '--no-backup'] + args + [bat],
                               capture_output=True, timeout=40)
            if r.returncode != 0:
                failures.append('%s/%s 转换失败 exit=%d' % (name, mode, r.returncode))
        runs.append((name, mode, bat))


with open(PS, 'w', encoding='utf-8-sig', newline='\r\n') as f:
    f.write(PS_SCRIPT)

list_file = os.path.join(W, 'list.txt')
with open(list_file, 'w', encoding='utf-8', newline='\n') as f:
    for name, mode, bat in runs:
        cp = 936 if mode == 'ansi' else 65001
        f.write('%s|%s\t%s\t%d\n' % (name, mode, bat, cp))

out_file = os.path.join(W, 'results.txt')
subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                '-File', PS, '-ListFile', list_file, '-OutFile', out_file],
               check=True, timeout=300)

raw_txt = open(out_file, 'r', encoding='utf-8').read()
got = {}
cur = None
buf = []
for ln in raw_txt.split('\n'):
    ln = ln.rstrip('\r')
    if ln.startswith('### '):
        if cur is not None:
            got[cur] = '\n'.join(buf)
        cur = ln[4:]
        buf = []
    else:
        buf.append(ln)
if cur is not None:
    got[cur] = '\n'.join(buf)

print('执行了 %d 次 bat（%d 用例 × 3 形态）\n' % (len(runs), len(CASES)))
for name, *_ in CASES:
    r_out = got.get('%s|raw' % name, '').strip()
    a_out = got.get('%s|ansi' % name, '').strip()
    u_out = got.get('%s|utf8' % name, '').strip()
    def clean(s):
        # `copy` prints its own progress line ("1 file(s) copied." under 65001,
        # "已复制 1 个文件。" under 936). That is a code-page effect, not a
        # behaviour difference, so drop it before comparing.
        return '\n'.join(ln for ln in s.split('\n')
                         if 'file(s) copied' not in ln and '已复制' not in ln).strip()

    r_out, a_out, u_out = clean(r_out), clean(a_out), clean(u_out)
    base_ok = ('FAIL' not in r_out and 'MISSING' not in r_out
               and 'not recognized' not in r_out and r_out != '')
    same_a = (a_out == r_out)
    same_u = (u_out == r_out)
    if name.startswith('V08b'):
        # cmd prints an extra error line for CJK labels in cp 65001, yet the
        # jump lands. Judge on the marker; ANSI output is the clean one.
        same_a = (a_out.split('\n')[-1] == r_out.split('\n')[-1])
        same_u = (u_out.split('\n')[-1] == r_out.split('\n')[-1])
        base_ok = ('OK' in r_out and 'OK' in a_out and 'OK' in u_out)
    ok = same_a and same_u and base_ok
    print('  %-4s %-26s raw=%-22r ansi=%-22r utf8=%r' % (
        'OK' if ok else 'FAIL', name, r_out.strip(), a_out.strip(), u_out.strip()))
    if not ok:
        failures.append('%s 行为不一致: raw=%r ansi=%r utf8=%r' %
                        (name, r_out, a_out, u_out))

print('=' * 64)
if failures:
    for f in failures:
        print('  FAIL: ' + f)
    sys.exit(1)
print('ALL VARS / COPY BEHAVIOUR CHECKS PASSED')
