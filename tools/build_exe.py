"""
# Name:        build_exe
# Purpose:     build the Windows application (release/spira) with PyInstaller
#
# Usage (from the project folder, conda env venv-shellfish):
#     python tools/build_exe.py            build, then zip the release
#     python tools/build_exe.py --no-zip   build only
#
# One-folder build (Spira.exe + _internal/), which starts much faster than a
# one-file exe: nothing has to be unpacked to a temporary folder at each start.
# The application reads config/, database/ and ui/ next to the exe (Config.get_app_path):
#   - ui/ (icon, world map, user manual) and LICENSE are refreshed at each build;
#   - config/ is copied only when missing, so that a rebuild never overwrites the
#     settings of an existing release;
#   - database/ is created empty when missing (the application creates the database at
#     its first start); the project's databases are never copied, and an existing
#     release's collection is kept.
# The zip (release/spira_v<major>.<minor>.zip, version read from spira.py) holds the
# spira/ folder with an empty database/ and without the log of a test run.
"""

import os
import re
import sys
import shutil
import zipfile
import fnmatch
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "Spira"                                      # Spira.exe
RELEASE = os.path.join(ROOT, "release", "spira")
OLD_EXES = ["coquille_explorer.exe"]                # earlier names, removed from the release
BUILD = os.path.join(ROOT, "build")                 # PyInstaller work files (git-ignored)
STAGE = os.path.join(BUILD, "dist")

# modules that PyInstaller may pull in but the application never uses
EXCLUDES = ["tkinter", "matplotlib", "IPython", "pytest", "scipy"]

# program files copied next to the exe at each build (relative to the project folder)
UI_FILES = [os.path.join("ui", "icon.ico"), os.path.join("ui", "world_map.json")]
UI_FOLDERS = [os.path.join("ui", "manual")]
# the GPL text must go with every copy of the program
LEGAL_FILES = ["LICENSE"]

# user files copied only if the release does not have them yet
USER_FOLDERS = ["config"]
# user folders created empty if the release does not have them yet: nothing of the
# project's database/ (real collections, test databases) goes into a release
EMPTY_FOLDERS = ["database"]

# in the zip, these folders are empty (relative to the release folder): the collection
# and its backups of a test-run release are never distributed
ZIP_EMPTY_FOLDERS = ["database"]
# left out of the zip: caches, backups before a delete or an upgrade, and the log,
# which is rewritten at each start
ZIP_SKIP_FOLDERS = ["__pycache__"]
ZIP_SKIP_FILES = ["*.backup", "debug.log"]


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
    args.append(os.path.join(ROOT, "spira.py"))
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

    # ui and license files, refreshed
    for name in UI_FILES + LEGAL_FILES:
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
    for name in EMPTY_FOLDERS:
        target = os.path.join(RELEASE, name)
        if os.path.exists(target):
            print(f"  kept existing {name}/")
            continue
        os.makedirs(target)
        print(f"  created empty {name}/")


def app_version():
    """
    "2.1" from VERSION_MAJOR / VERSION_MINOR in spira.py (read as text: no Qt import)
    """
    with open(os.path.join(ROOT, "spira.py"), encoding="utf-8") as f:
        text = f.read()
    major = re.search(r"^VERSION_MAJOR\s*=\s*(\d+)", text, re.M).group(1)
    minor = re.search(r"^VERSION_MINOR\s*=\s*(\d+)", text, re.M).group(1)
    return f"{major}.{minor}"


def make_zip():
    """
    release/spira -> release/spira_v<version>.zip, with spira/ as its top folder.
    Written to a temporary file first, so an existing zip is only replaced by a complete one.
    """
    parent, top = os.path.split(RELEASE)
    target = os.path.join(parent, f"{top}_v{app_version()}.zip")
    partial = target + ".part"
    skipped = 0
    with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for folder, dirs, files in os.walk(RELEASE):
            relative = os.path.relpath(folder, RELEASE)
            if os.path.normpath(relative) in ZIP_EMPTY_FOLDERS:
                # the folder itself, without anything in it
                skipped += len(dirs) + len(files)
                dirs[:] = []
                files = []
            kept = []
            for d in dirs:
                if os.path.normpath(os.path.join(relative, d)) in ZIP_SKIP_FOLDERS or d in ZIP_SKIP_FOLDERS:
                    skipped += 1
                else:
                    kept.append(d)
            dirs[:] = kept                                  # os.walk does not go into the skipped ones
            name = top if relative == "." else os.path.join(top, relative)
            z.write(folder, name.replace(os.sep, "/") + "/")
            for f in files:
                if any(fnmatch.fnmatch(f, pattern) for pattern in ZIP_SKIP_FILES):
                    skipped += 1
                    continue
                z.write(os.path.join(folder, f), os.path.join(name, f).replace(os.sep, "/"))
    os.replace(partial, target)
    print(f"  {skipped} database / backup / log item(s) left out")
    print(f"Zip ready: {target} ({os.path.getsize(target) / 2**20:.0f} MB)")


def main():
    run_pyinstaller()
    install()
    print(f"Application ready: {RELEASE}")
    if "--no-zip" not in sys.argv[1:]:
        make_zip()


if __name__ == '__main__':
    main()
