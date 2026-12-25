"""首次启动自动创建隔离环境和示例数据。用 python start.py 运行。"""
import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    if sys.version_info < (3, 10):
        raise SystemExit("请安装 Python 3.10 或更高版本，推荐 3.14。")
    os.chdir(ROOT)
    env = ROOT / ".venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        print("正在创建本项目的虚拟环境……", flush=True)
        venv.EnvBuilder(with_pip=True).create(env)

    def run(*args):
        subprocess.run([str(python), "-X", "utf8", *args], check=True)

    requirements = (ROOT / "requirements.txt").read_bytes()
    installed = env / ".installed-requirements"
    if not installed.exists() or installed.read_bytes() != requirements:
        run("-m", "pip", "install", "--disable-pip-version-check", "-r", "requirements.txt")
        installed.write_bytes(requirements)
    run("manage.py", "migrate", "--noinput")
    if not os.environ.get("BLOG_DB"):
        run("manage.py", "shell", "-v", "0", "-c",
            "from django.contrib.auth import get_user_model; "
            "from django.core.management import call_command; "
            "from blogs.models import BlogPost; "
            "call_command('setup_demo') if not get_user_model().objects.exists() "
            "and not BlogPost.objects.exists() else None")
    print("打开 http://127.0.0.1:8000/ 访问博客。按 Ctrl+C 停止。", flush=True)
    run("manage.py", "runserver", "127.0.0.1:8000", "--noreload")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
