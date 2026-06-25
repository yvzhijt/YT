"""运通(YT)语言编译器 - 命令行工具"""

import sys
import os
import subprocess
import tempfile
import shutil
import time
import platform

# Windows: 强制 UTF-8 编码，避免中文显示乱码
if platform.system() == "Windows":
    import ctypes
    kernel32 = ctypes.windll.kernel32
    kernel32.SetConsoleOutputCP(65001)
    kernel32.SetConsoleCP(65001)
    # 同时设置 Python 的 stdout/stderr 编码
    if sys.stdout.encoding != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    if sys.stderr.encoding != "utf-8":
        sys.stderr.reconfigure(encoding="utf-8")

from . import compile_source, __version__

VERSION = __version__

class Color:
    RESET  = "\033[0m"
    BOLD   = "\033[1m"
    DIM    = "\033[2m"
    RED    = "\033[91m"
    GREEN  = "\033[92m"
    YELLOW = "\033[93m"
    BLUE   = "\033[94m"
    CYAN   = "\033[96m"
    WHITE  = "\033[97m"

    @staticmethod
    def enable():
        if platform.system() == "Windows":
            os.system("")

def c(text, color):
    return f"{color}{text}{Color.RESET}"

def logo():
    Color.enable()
    print(f"  {c('运通语言编译器', Color.BOLD)} {c('v' + VERSION, Color.YELLOW)}  "
          f"{c('AOT -> Native', Color.BLUE)}")
    print(f"  {c('-' * 36, Color.DIM)}")

def step_ok(num, total, text):
    Color.enable()
    check = c("✓", Color.GREEN)
    num_s = c(f"[{num}/{total}]", Color.BLUE)
    print(f"  {check} {num_s} {text}")

def step_fail(text):
    Color.enable()
    cross = c("✗", Color.RED)
    print(f"  {cross} {c(text, Color.RED)}")

def step_err(text):
    Color.enable()
    print(f"    {c(text, Color.RED)}")

def info(text):
    Color.enable()
    print(f"  {c('->', Color.CYAN)} {text}")

def warn(text):
    Color.enable()
    print(f"  {c('!', Color.YELLOW)} {c(text, Color.YELLOW)}")

def find_nasm():
    paths = ["nasm", r"C:\Program Files\NASM\nasm.exe", r"C:\nasm\nasm.exe"]
    for path in paths:
        try:
            subprocess.run([path, "-v"], capture_output=True, check=True)
            return path
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
    return None

def find_gcc():
    paths = [
        "gcc",
        r"D:\ruanjiank\ruanc\MinGW64\bin\gcc.exe",
        r"C:\MinGW\bin\gcc.exe",
        r"C:\msys64\mingw64\bin\gcc.exe",
    ]
    for path in paths:
        try:
            subprocess.run([path, "--version"], capture_output=True, check=True)
            return path
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
    return None

def build(input_path: str, output_path: str = None, run: bool = False, asm_only: bool = False):
    Color.enable()
    base = os.path.splitext(os.path.abspath(input_path))[0]
    filename = os.path.basename(input_path)

    print()
    logo()
    print()
    info(f"编译 {c(filename, Color.WHITE)}")
    print()

    t0 = time.perf_counter()

    if asm_only:
        if output_path is None:
            output_path = base + ".asm"
        with open(input_path, 'r', encoding='utf-8') as f:
            source = f.read()
        asm_code = compile_source(source)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(asm_code)
        elapsed = (time.perf_counter() - t0) * 1000
        step_ok(1, 1, f"生成汇编  {c(output_path, Color.DIM)}")
        print()
        info(f"完成  {c(f'{elapsed:.1f}ms', Color.YELLOW)}")
        print()
        return 0

    tmpdir = tempfile.mkdtemp(prefix="yt_")
    asm_path = os.path.join(tmpdir, "yt_main.asm")
    obj_path = os.path.join(tmpdir, "yt_main.obj")
    exe_path = os.path.join(tmpdir, "yt_main.exe")

    try:
        with open(input_path, 'r', encoding='utf-8') as f:
            source = f.read()
        try:
            asm_code = compile_source(source)
        except Exception as e:
            step_fail("编译失败")
            step_err(str(e))
            print()
            return 1
        with open(asm_path, 'w', encoding='utf-8') as f:
            f.write(asm_code)
        step_ok(1, 4, f"YT -> NASM  {c(f'{len(asm_code)} bytes', Color.DIM)}")

        nasm = find_nasm()
        if not nasm:
            step_fail("未找到 NASM 汇编器")
            step_err("请安装 NASM: https://www.nasm.us/")
            print()
            return 1
        r = subprocess.run([nasm, "-f", "win64", "-o", obj_path, asm_path], capture_output=True, text=True)
        if r.returncode != 0:
            step_fail("汇编失败")
            for line in r.stderr.strip().split('\n'):
                step_err(line)
            print()
            return 1
        obj_size = os.path.getsize(obj_path)
        step_ok(2, 4, f"NASM -> OBJ  {c(f'{obj_size} bytes', Color.DIM)}")

        gcc = find_gcc()
        if not gcc:
            step_fail("未找到 GCC 链接器")
            step_err("请安装 MinGW64: https://www.mingw-w64.org/")
            print()
            return 1
        r = subprocess.run([gcc, obj_path, "-o", exe_path, "-nostartfiles", "-Wl,--entry,main"], capture_output=True, text=True)
        if r.returncode != 0:
            step_fail("链接失败")
            for line in r.stderr.strip().split('\n'):
                step_err(line)
            print()
            return 1
        exe_size = os.path.getsize(exe_path)
        step_ok(3, 4, f"GCC -> EXE  {c(f'{exe_size:,} bytes', Color.DIM)}")

        if run:
            r = subprocess.run([exe_path], capture_output=True, text=True, timeout=10, encoding='utf-8', errors='replace')
            elapsed = (time.perf_counter() - t0) * 1000
            step_ok(4, 4, f"运行  {c(f'{elapsed:.1f}ms', Color.DIM)}")
            print()
            if r.stdout.strip():
                print(f"  {c('---', Color.DIM)} {c('输出', Color.GREEN)}")
                for line in r.stdout.strip().split('\n'):
                    print(f"  {c('|', Color.DIM)} {line}")
                print(f"  {c('---', Color.DIM)}")
            if r.returncode != 0:
                warn(f"退出码: {r.returncode}")
                if r.stderr.strip():
                    for line in r.stderr.strip().split('\n'):
                        step_err(line)
            print()
        else:
            if output_path is None:
                output_path = base + ".exe"
            shutil.copy2(exe_path, output_path)
            elapsed = (time.perf_counter() - t0) * 1000
            step_ok(4, 4, f"输出  {c(output_path, Color.WHITE)}")
            print()
            info(f"完成  {c(f'{elapsed:.1f}ms', Color.YELLOW)}")
            print()

        return 0

    except Exception as e:
        step_fail(str(e))
        print()
        return 1

    finally:
        try:
            shutil.rmtree(tmpdir)
        except Exception:
            pass

def print_help():
    Color.enable()
    print()
    logo()
    print()
    print(f"  {c('用法', Color.BOLD)}")
    print(f"    yt {c('<文件.yt>', Color.WHITE)}              编译为可执行文件")
    print(f"    yt {c('<文件.yt>', Color.WHITE)} {c('--run', Color.GREEN)}        编译并运行")
    print(f"    yt {c('<文件.yt>', Color.WHITE)} {c('-s', Color.GREEN)}           只生成 NASM 汇编代码")
    print(f"    yt {c('<文件.yt>', Color.WHITE)} {c('-o', Color.GREEN)} {c('<名称>', Color.WHITE)}    指定输出文件名")
    print(f"    yt {c('--version', Color.GREEN)}              显示版本号")
    print(f"    yt {c('--help', Color.GREEN)}                 显示帮助信息")
    print()
    print(f"  {c('示例', Color.BOLD)}")
    print(f"    yt hello.yt               -> hello.exe")
    print(f"    yt hello.yt {c('--run', Color.GREEN)}         -> 编译并运行")
    print(f"    yt hello.yt {c('-s', Color.GREEN)}            -> hello.asm")
    print(f"    yt hello.yt {c('-o', Color.GREEN)} app.exe    -> app.exe")
    print()
    print(f"  {c('编译流程', Color.BOLD)}")
    print(f"    YT源码 {c('->', Color.CYAN)} NASM汇编 {c('->', Color.CYAN)} 目标文件 {c('->', Color.CYAN)} 原生可执行文件")
    print()

def main():
    args = sys.argv[1:]

    if not args or "--help" in args or "-h" in args:
        print_help()
        return 0

    if "--version" in args or "-v" in args:
        Color.enable()
        print(f"  运通(YT) v{VERSION}")
        return 0

    input_path = None
    output_path = None
    run_flag = False
    asm_only = False

    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--run" or arg == "-r":
            run_flag = True
        elif arg == "-s" or arg == "--asm":
            asm_only = True
        elif arg == "-o" or arg == "--output":
            i += 1
            if i < len(args):
                output_path = args[i]
            else:
                step_fail("-o 需要指定输出文件名")
                return 1
        elif not arg.startswith("-"):
            input_path = arg
        i += 1

    if input_path is None:
        Color.enable()
        print()
        step_fail("请指定输入文件")
        print(f"    用法: yt {c('<文件.yt>', Color.WHITE)} {c('[--run]', Color.GREEN)} {c('[-s]', Color.GREEN)} {c('[-o 输出]', Color.GREEN)}")
        print()
        return 1

    if not os.path.exists(input_path):
        Color.enable()
        print()
        step_fail(f"文件不存在: {input_path}")
        print()
        return 1

    return build(input_path, output_path, run_flag, asm_only)