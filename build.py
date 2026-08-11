"""
Build script v0.3.0 for packaging Smart Video Analyzer into a single-file Windows Executable (.exe)
using PyInstaller.
"""

import os
import sys
import subprocess
import shutil

def build_exe():
    print("==================================================")
    print(" Building Smart Video Analyzer v0.3.0 (.exe) ")
    print("==================================================")

    try:
        import PyInstaller
        print(f"Using PyInstaller version {PyInstaller.__version__}")
    except ImportError:
        print("PyInstaller não encontrado. Instalando via pip...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    base_dir = os.path.dirname(os.path.abspath(__file__))
    main_script = os.path.join(base_dir, "main.py")
    dist_dir = os.path.join(base_dir, "dist")

    cmd = [
        sys.executable,
        "-m", "PyInstaller",
        "--noconsole",                 # Windows GUI app (hide CMD window)
        "--onefile",                   # Bundle into single executable file
        "--name=SmartVideoAnalyzer",   # Output Executable Name
        "--hidden-import=windnd",      # Windows Drag and Drop module
        "--hidden-import=tkinterdnd2",
        "--hidden-import=whisper",     # Whisper AI module
        "--clean",                     # Clean cache
        main_script
    ]

    print(f"Executando comando: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=base_dir)

    if result.returncode == 0:
        exe_path = os.path.join(dist_dir, "SmartVideoAnalyzer.exe")
        print("\n==================================================")
        print(" BUILD CONCLUÍDO COM SUCESSO (v0.3.0)! ")
        print(f" Executável gerado em: {exe_path}")
        print("==================================================")
    else:
        print("\n[ERRO] Falha ao gerar o executável com PyInstaller.")
        sys.exit(1)

if __name__ == "__main__":
    build_exe()
