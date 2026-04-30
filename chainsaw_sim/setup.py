#!/usr/bin/env python3
"""
Setup script для компиляции C++ модуля и установки пакета
"""

import os
import subprocess
import sys
from pathlib import Path

def install_pybind11():
    """Установка pybind11"""
    print("Installing pybind11...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pybind11"])

def compile_cpp_module():
    """Компиляция C++ модуля с помощью pybind11"""
    print("Compiling C++ module...")
    
    # Проверяем наличие pybind11
    try:
        import pybind11
    except ImportError:
        install_pybind11()
        import pybind11
    
    pybind11_dir = Path(pybind11.__file__).parent
    include_dir = pybind11_dir / "include"
    
    # Пути
    base_dir = Path(__file__).parent
    src_dir = base_dir / "src"
    include_path = base_dir / "include"
    
    # Команда компиляции
    cmd = [
        "g++",
        "-O3",
        "-std=c++17",
        "-shared",
        f"-I{include_dir}",
        f"-I{include_path}",
        f"-I/usr/include/python{sys.version_info.major}.{sys.version_info.minor}",
        "-fPIC",
        str(src_dir / "bindings.cpp"),
        "-o", str(base_dir / "chainsaw_cpp.cpython-{}{}-x86_64-linux-gnu.so".format(
            sys.version_info.major, sys.version_info.minor
        )),
    ]
    
    # Добавляем флаги Python
    import sysconfig
    python_libs = sysconfig.get_config_var('LIBDIR')
    if python_libs:
        cmd.insert(-2, f"-L{python_libs}")
        cmd.insert(-2, "-lpython{}.{}".format(sys.version_info.major, sys.version_info.minor))
    
    print(f"Running: {' '.join(cmd)}")
    
    try:
        subprocess.check_call(cmd)
        print("C++ module compiled successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Compilation failed: {e}")
        return False

def main():
    print("ChainSaw Simulator Setup")
    print("=" * 50)
    
    # Установка зависимостей
    print("\nInstalling dependencies...")
    subprocess.check_call([
        sys.executable, "-m", "pip", "install", 
        "numpy", "pyaudio", "PyQt5", "scipy", "matplotlib"
    ])
    
    # Компиляция C++ модуля
    print("\nCompiling C++ backend...")
    if compile_cpp_module():
        print("\n✓ Setup completed successfully!")
        print("\nTo run the GUI:")
        print("  python gui/chainsaw_sim_gui.py")
    else:
        print("\n⚠ C++ compilation failed, but Python version will work")
        print("\nTo run the GUI (Python-only mode):")
        print("  python gui/chainsaw_sim_gui.py")

if __name__ == "__main__":
    main()
