"""Gera o executável WorklogAI.exe com PyInstaller.

Uso:
    pip install -r requirements.txt pyinstaller
    python build_exe.py

Resultado:
    executavel/WorklogAI.exe  (arquivo único, não precisa de Python instalado)

O build inclui a pasta `templates/` dentro do executável (via --add-data),
pois o Flask precisa dela para renderizar a interface. Os dados do usuário
(config.json, data/, logs/) NÃO vão dentro do .exe: são criados ao lado dele
em tempo de execução (ver paths.py).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "WorklogAI"
OUT_DIR = ROOT / "executavel"


def main() -> int:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller não encontrado. Instale com: pip install pyinstaller")
        return 1

    # No Windows o separador do --add-data é ';'; nos demais, ':'.
    sep = ";" if os.name == "nt" else ":"

    work = ROOT / "build"
    # Garante que a pasta de trabalho exista (evita erro ao criar base_library.zip).
    (work / NAME).mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--onefile",
        "--name", NAME,
        f"--add-data=templates{sep}templates",
        *( [f"--add-data=static{sep}static"] if (ROOT / "static").exists() else [] ),
        *( [f"--icon={ROOT / 'icon.ico'}"] if (ROOT / "icon.ico").exists() else [] ),
        # Garante que módulos importados dinamicamente entrem no bundle.
        "--hidden-import=settings",
        "--hidden-import=paths",
        "--hidden-import=storage",
        "--hidden-import=logger",
        "--hidden-import=gemini",
        "--hidden-import=config",
        "--distpath", str(OUT_DIR),
        "--workpath", str(work),
        "--specpath", str(ROOT),
        "app.py",
    ]

    print("Executando:\n ", " ".join(cmd), "\n")
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        print("\nFalha no build.")
        return result.returncode

    exe = OUT_DIR / (f"{NAME}.exe" if os.name == "nt" else NAME)
    if exe.exists():
        size_mb = exe.stat().st_size / (1024 * 1024)
        print(f"\nOK -> {exe}  ({size_mb:.1f} MB)")
    else:
        print("\nBuild terminou mas o executável não foi encontrado.")
        return 1

    # Limpeza de artefatos intermediários.
    shutil.rmtree(ROOT / "build", ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
