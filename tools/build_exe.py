"""
# Name:        build_exe
# Purpose:     build the Windows application (release/coquille_explorer) with PyInstaller
#
# Usage (from the project folder, conda env venv-shellfish):
#     python tools/build_exe.py
#
# One-folder build (Spira.exe + _internal/), which starts much faster than a
# one-file exe: nothing has to be unpacked to a temporary folder at each start.
# The application reads config/, database/ and ui/ next to the exe (Config.get_app_path):
#   - ui/ (icon, world map, user manual) is refreshed at each build;
#   - config/ and database/ are copied only when missing, so that a rebuild never
#     overwrites the settings or the collection of an existing release.
"""

import os
import sys
import shutil
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "Spira"                                      # Spira.exe
RELEASE = os.path.join(ROOT, "release", "coquille_explorer")
OLD_EXES = ["coquille_explorer.exe"]                # earlier names, removed from the release
BUILD = os.path.join(ROOT, "build")                 # PyInstaller work files (git-ignored)
STAGE = os.path.join(BUILD, "dist")

# modules that PyInstaller may pull in but the application never uses
EXCLUDES = ["tkinter", "matplotlib", "IPython", "pytest", "scipy"]

# program files copied next to the exe at each build (relative to the project folder)
UI_FILES = [os.path.join("ui", "icon.ico"), os.path.join("ui", "world_map.json")]
UI_FOLDERS = [os.path.join("ui", "manual")]

# user files copied only if the release does not have them yet
USER_FOLDERS = ["config", "database"]


def run_pyinstaller():
    args = [sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--clean",
            "--onedir", "--windowed",
            "--noupx",                                  # UPX-packed dlls start slower
            "--name", NAME,
            "--icon", os.path.join(ROOT, "ui", "icon.ico"),
            "--distpath", STAGE,
            "--workpath", os.path.join(BUILD, "work"),
            "--specpath", BUILD,
            "--paths", ROOT]
    for module in EXCLUDES:
        args += ["--exclude-module", module]
    args.append(os.path.join(ROOT, "coquille_explorer.py"))
    subprocess.run(args, check=True, cwd=ROOT, env=conda_env())


def conda_env():
    """
    Environment of an activated conda env: its Library\\bin on PATH. Without it (python.exe of
    the env run directly) PyInstaller does not find the dlls of the conda packages (sqlite3,
    ffi for ctypes, bz2, lzma, expat, openssl) and the exe fails to start.
    """
    env = dict(os.environ)
    prefix = sys.prefix
    folders = [prefix, os.path.join(prefix, "Library", "mingw-w64", "bin"),
               os.path.join(prefix, "Library", "usr", "bin"), os.path.join(prefix, "Library", "bin"),
               os.path.join(prefix, "Scripts")]
    env["PATH"] = os.pathsep.join([f for f in folders if os.path.isdir(f)] + [env.get("PATH", "")])
    return env


def install():
    """
    Staged build -> release folder (program replaced, user files kept)
    """
    built = os.path.join(STAGE, NAME)
    os.makedirs(RELEASE, exist_ok=True)

    # program: exe + _internal, replaced
    exe = NAME + ".exe"
    shutil.copy2(os.path.join(built, exe), os.path.join(RELEASE, exe))
    for old in OLD_EXES:
        if old.lower() != exe.lower() and os.path.exists(os.path.join(RELEASE, old)):
            os.remove(os.path.join(RELEASE, old))
            print(f"  removed old {old}")
    internal = os.path.join(RELEASE, "_internal")
    if os.path.isdir(internal):
        shutil.rmtree(internal)
    shutil.copytree(os.path.join(built, "_internal"), internal)

    # ui files, refreshed
    for name in UI_FILES:
        target = os.path.join(RELEASE, name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(os.path.join(ROOT, name), target)
    for name in UI_FOLDERS:
        target = os.path.join(RELEASE, name)
        if os.path.isdir(target):
            shutil.rmtree(target)
        shutil.copytree(os.path.join(ROOT, name), target)

    # user files, only when missing (backups of the source collection are not copied)
    for name in USER_FOLDERS:
        target = os.path.join(RELEASE, name)
        if os.path.exists(target):
            print(f"  kept existing {name}/")
            continue
        shutil.copytree(os.path.join(ROOT, name), target,
                        ignore=shutil.ignore_patterns("backups", "*.backup", "__pycache__"))
        print(f"  copied {name}/")


def main():
    run_pyinstaller()
    install()
    print(f"Application ready: {RELEASE}")


if __name__ == '__main__':
    main()
