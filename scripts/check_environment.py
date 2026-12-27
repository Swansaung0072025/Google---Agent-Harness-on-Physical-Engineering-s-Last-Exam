"""Check what competition resources are available in this environment."""

import os
import shutil
import subprocess
import sys


def check(name, fn):
    try:
        result = fn()
        print(f"  {name}: {result}")
        return True
    except Exception as e:
        print(f"  {name}: MISSING ({e})")
        return False


def main():
    print("=== BEAM 1.0 Environment Check ===\n")

    print("Execution:")
    check("Docker CLI", lambda: shutil.which("docker") or "not found")
    try:
        r = subprocess.run(["docker", "info"], capture_output=True, text=True, timeout=10)
        print(f"  Docker daemon: {'running' if r.returncode == 0 else 'not running'}")
    except Exception:
        print("  Docker daemon: not available")
    check("sudo", lambda: shutil.which("sudo") or "not found")
    check("root", lambda: "yes" if os.getuid() == 0 else "no (uid=%d)" % os.getuid())

    print("\nData:")
    print(f"  HF_TOKEN: {'set' if os.environ.get('HF_TOKEN') else 'NOT SET'}")
    print(f"  Pre-downloaded tasks: ", end="")
    import pathlib
    found = list(pathlib.Path("/").glob("**/task.toml")) if False else []
    # Check common locations
    for p in [pathlib.Path.home() / ".cache" / "plebench", pathlib.Path("/tmp/ple-tasks"), pathlib.Path("/data/tasks")]:
        if p.exists():
            print(f"found at {p}")
            break
    else:
        print("none found")

    print("\nModel:")
    for v in ["MODEL_PROXY_URL", "MODEL_PROXY_KEY", "MODEL_NAME", "MODEL_BASE_URL", "MODEL_API_KEY"]:
        print(f"  {v}: {'set' if os.environ.get(v) else 'NOT SET'}")
    for v in ["OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"]:
        print(f"  {v}: {'set' if os.environ.get(v) else 'NOT SET'}")

    print("\nGoogle Cloud:")
    check("gcloud", lambda: shutil.which("gcloud") or "not found")
    gc = pathlib.Path.home() / ".config" / "gcloud"
    print(f"  gcloud config: {'exists' if gc.exists() else 'not found'}")

    print("\nTools:")
    check("uv", lambda: shutil.which("uv") or "not found")
    check("harbor", lambda: shutil.which("harbor") or "not found")
    check("git", lambda: shutil.which("git") or "not found")
    check("python3", lambda: sys.version)

    print("\nGitHub:")
    print(f"  Remote: ", end="")
    try:
        r = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True)
        print(r.stdout.strip() if r.returncode == 0 else "none")
    except Exception:
        print("none")

    print("\n=== Done ===")


if __name__ == "__main__":
    main()