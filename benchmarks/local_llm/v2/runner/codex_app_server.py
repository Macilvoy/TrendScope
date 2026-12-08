import json
import queue
import subprocess
import threading
import time
from collections import deque


class CodexAppServer:
    def __init__(self, command, cwd, env):
        self.process = subprocess.Popen(
            command,
            cwd=str(cwd),
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        self.messages = queue.Queue()
        self.stderr_lines = deque(maxlen=100)
        self.next_request_id = 1
        self.backlog = deque()
        self.server_requests = []
        self.closed = False

        self.stdout_thread = threading.Thread(
            target=self._read_stdout, daemon=True
        )
        self.stderr_thread = threading.Thread(
            target=self._read_stderr, daemon=True
        )
        self.stdout_thread.start()
        self.stderr_thread.start()

    def _read_stdout(self):
        try:
            for line in self.process.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    message = json.loads(line)
                    if isinstance(message, dict):
                        message["_received_monotonic"] = time.monotonic()
                except json.JSONDecodeError as exc:
                    self.messages.put({
                        "_transport_error": f"Invalid JSONL from Codex: {exc}",
                        "_raw": line[:2000],
                    })
                    continue
                self.messages.put(message)
        finally:
            self.messages.put(None)

    def _read_stderr(self):
        for line in self.process.stderr:
            self.stderr_lines.append(line.rstrip())

    def send(self, message):
        if self.closed or self.process.poll() is not None:
            raise RuntimeError("Codex App Server is not running.")
        self.process.stdin.write(
            json.dumps(message, ensure_ascii=False) + "\n"
        )
        self.process.stdin.flush()

    def notify(self, method, params=None):
        message = {"method": method}
        if params is not None:
            message["params"] = params
        self.send(message)

    def receive(self, timeout):
        if self.backlog:
            return self.backlog.popleft()
        try:
            message = self.messages.get(timeout=max(0, timeout))
        except queue.Empty:
            raise TimeoutError("Timed out waiting for Codex App Server.")
        if message is None:
            detail = "\n".join(self.stderr_lines)
            raise RuntimeError(
                "Codex App Server closed stdout."
                + (f"\n{detail}" if detail else "")
            )
        if "_transport_error" in message:
            raise RuntimeError(message["_transport_error"])
        return message

    def request(self, method, params, timeout):
        request_id = self.next_request_id
        self.next_request_id += 1
        self.send({
            "id": request_id,
            "method": method,
            "params": params,
        })

        deadline = time.monotonic() + timeout
        deferred = []
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(
                        f"Timed out waiting for response to {method}."
                    )
                try:
                    message = self.messages.get(timeout=remaining)
                except queue.Empty:
                    raise TimeoutError(
                        f"Timed out waiting for response to {method}."
                    )
                if message is None:
                    detail = "\\n".join(self.stderr_lines)
                    raise RuntimeError(
                        "Codex App Server closed stdout."
                        + (f"\\n{detail}" if detail else "")
                    )
                if "_transport_error" in message:
                    raise RuntimeError(message["_transport_error"])

                if "id" in message and isinstance(message.get("method"), str):
                    self.reject_server_request(message)
                    self.server_requests.append({
                        "method": message["method"],
                        "id": message["id"],
                    })
                    raise RuntimeError(
                        "Codex sent an unsupported server request: "
                        + message["method"]
                    )

                if message.get("id") == request_id:
                    if "error" in message:
                        error = message["error"]
                        raise RuntimeError(
                            f"{method} failed: "
                            f"{error.get('message', error)}"
                        )
                    if "result" not in message:
                        raise RuntimeError(
                            f"{method} returned neither result nor error."
                        )
                    return message["result"]

                deferred.append(message)
        finally:
            self.backlog.extend(deferred)

    def next_event(self, timeout):
        message = self.receive(timeout)
        if "id" in message and isinstance(message.get("method"), str):
            self.reject_server_request(message)
            self.server_requests.append({
                "method": message["method"],
                "id": message["id"],
            })
            raise RuntimeError(
                "Codex sent an unsupported server request: "
                + message["method"]
            )
        return message

    def reject_server_request(self, message):
        if not isinstance(message, dict):
            raise ValueError("Invalid server request message.")
        if "id" not in message or not isinstance(message.get("method"), str):
            raise ValueError("Message is not a server-initiated request.")

        self.send({
            "id": message["id"],
            "error": {
                "code": -32000,
                "message": (
                    "TrendScope benchmark client does not permit "
                    "server-initiated requests."
                ),
            },
        })

    def initialize(self, client_name, client_title, client_version,
                   timeout=30):
        result = self.request(
            "initialize",
            {
                "clientInfo": {
                    "name": client_name,
                    "title": client_title,
                    "version": client_version,
                },
                "capabilities": {"experimentalApi": True},
            },
            timeout,
        )
        self.notify("initialized")
        return result

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            if self.process.stdin:
                self.process.stdin.close()
        except OSError:
            pass
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        for stream in (self.process.stdout, self.process.stderr):
            try:
                stream.close()
            except OSError:
                pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
