import json
import os
import queue
import subprocess
import threading
from pathlib import Path
from tempfile import TemporaryFile

CODEX = Path.home() / "AppData" / "Local" / "Programs" / "OpenAI" / "Codex" / "bin" / "codex.exe"
CODEX_HOME = Path("C:/TrendScopeBenchmark/codex-home")
WORKSPACE = Path("C:/TrendScopeBenchmark/workspace")


def main():
    if not CODEX.is_file():
        raise SystemExit(f"Codex executable not found: {CODEX}")
    if not CODEX_HOME.is_dir():
        raise SystemExit(f"Isolated CODEX_HOME not found: {CODEX_HOME}")
    if not WORKSPACE.is_dir():
        raise SystemExit(f"Isolated workspace not found: {WORKSPACE}")

    env = os.environ.copy()
    env["CODEX_HOME"] = str(CODEX_HOME)

    lines = queue.Queue()
    stderr_file = TemporaryFile(mode="w+b")

    process = subprocess.Popen(
        [str(CODEX), "app-server", "--stdio"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=stderr_file,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        env=env,
        cwd=str(WORKSPACE),
    )

    def read_stdout():
        try:
            for line in process.stdout:
                lines.put(line)
        finally:
            lines.put(None)

    reader = threading.Thread(target=read_stdout, daemon=True)
    reader.start()

    try:
        request = {
            "id": 1,
            "method": "initialize",
            "params": {
                "clientInfo": {
                    "name": "trendscope_benchmark",
                    "title": "TrendScope Benchmark Protocol Probe",
                    "version": "2.1",
                },
                "capabilities": None,
            },
        }

        process.stdin.write(json.dumps(request) + "\n")
        process.stdin.flush()

        response_line = lines.get(timeout=30)
        if response_line is None:
            raise RuntimeError("App server closed stdout before initialization response.")

        response = json.loads(response_line)

        if response.get("id") != 1:
            raise RuntimeError(f"Unexpected JSON-RPC response ID: {response!r}")
        if "error" in response:
            raise RuntimeError(f"Initialization failed: {response['error']}")
        if not isinstance(response.get("result"), dict):
            raise RuntimeError(f"Invalid initialization response: {response!r}")

        result = response["result"]

        notification = {"method": "initialized"}
        process.stdin.write(json.dumps(notification) + "\n")
        process.stdin.flush()

        print("Initialization handshake succeeded.")
        for key in ("userAgent", "codexHome", "platformFamily", "platformOs"):
            print(f"{key}: {result.get(key)}")

    finally:
        if process.stdin and not process.stdin.closed:
            process.stdin.close()

        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        stderr_file.seek(0)
        stderr_text = stderr_file.read().decode("utf-8", errors="replace").strip()
        if stderr_text:
            print("\nApp-server stderr:")
            print(stderr_text)

        stderr_file.close()

    if process.returncode != 0:
        raise SystemExit(f"App server exited with code {process.returncode}")


if __name__ == "__main__":
    main()
