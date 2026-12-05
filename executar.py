from pathlib import Path
import os
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))
if os.name == "nt":
    VENV_PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
else:
    VENV_PYTHON = ROOT / ".venv" / "bin" / "python"

python = str(VENV_PYTHON) if VENV_PYTHON.is_file() else sys.executable
env = os.environ.copy()
env["PYTHONPATH"] = os.pathsep.join(
    str(path) for path in (SRC, env.get("PYTHONPATH", "")) if path
)

subprocess.run(
    [python, "-m", "uvicorn", "main:app", "--reload"],
    cwd=ROOT,
    env=env,
    check=True,
)
