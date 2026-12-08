
import json
import re
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

DASHBOARD_DIR = Path(__file__).resolve().parent
ROOT = DASHBOARD_DIR.parent
REPO_ROOT = ROOT.parents[2]
RUNNER = ROOT / "runner" / "run_benchmark.py"
ANTIGRAVITY_RUNNER = ROOT / "runner" / "run_hosted_agent.py"
CODEX_RUNNER = ROOT / "runner" / "run_codex.py"
VIBE_RUNNER = ROOT / "runner" / "run_vibe.py"
TASKS_DIR = ROOT / "tasks"
CODEX_HOME = Path(r"C:\TrendScopeBenchmark\codex-home")
CODEX_MODELS_CACHE = CODEX_HOME / "models_cache.json"
SCORER = ROOT / "runner" / "score_results.py"
BUILDER = DASHBOARD_DIR / "build_dashboard.py"
RESULTS = ROOT / "results"
IMPORTED_RUNS = ROOT / "manual_benchmark" / "imported_runs"
AUDITED_RESULTS = RESULTS / "results_rescored_20261202_audited75_v2"
HOST = "127.0.0.1"
PORT = 8765

lock = threading.RLock()
state = {
    "running": False,
    "phase": "idle",
    "message": "Ready",
    "progress": None,
    "logs": [],
    "error": None,
    "started_at": None,
    "finished_at": None,
}
active_process = None



ANTIGRAVITY_MODELS = [
    {"id": "gemini-4-hydrogen-high", "label": "Gemini 4 Hydrogen (High)", "effort": "high"},
    {"id": "gemini-4-hydrogen-xhigh", "label": "Gemini 4 Hydrogen (XHigh)", "effort": "xhigh"},
    {"id": "gemini-4-hydrogen-medium", "label": "Gemini 4 Hydrogen (Medium)", "effort": "medium"},
    {"id": "gemini-4-hydrogen-low", "label": "Gemini 4 Hydrogen (Low)", "effort": "low"},
]


def load_cloud_agent_catalog():
    if not CODEX_MODELS_CACHE.is_file():
        raise RuntimeError(
            f"Codex model cache was not found: {CODEX_MODELS_CACHE}"
        )

    cache = json.loads(CODEX_MODELS_CACHE.read_text(encoding="utf-8"))
    codex_models = []

    for model in cache.get("models", []):
        if model.get("visibility") != "list" or model.get("supported_in_api") is not True:
            continue

        efforts = [
            item["effort"]
            for item in model.get("supported_reasoning_levels", [])
            if isinstance(item, dict) and isinstance(item.get("effort"), str)
        ]

        if not efforts:
            continue

        codex_models.append({
            "id": model["slug"],
            "label": model.get("display_name") or model["slug"],
            "efforts": efforts,
        })

    if not codex_models:
        raise RuntimeError("No visible API-supported Codex models were found in the model cache.")

    return [
        {
            "id": "antigravity",
            "label": "Antigravity",
            "models": [
                {
                    "id": model["id"],
                    "label": model["label"],
                    "efforts": [model["effort"]],
                }
                for model in ANTIGRAVITY_MODELS
            ],
        },
        {
            "id": "codex",
            "label": "Codex",
            "models": codex_models,
        },
        {
            "id": "mistral",
            "label": "Mistral Vibe",
            "models": [{
                "id": "zai-glm-5-3-flash-vibe-free",
                "label": "GLM 5.3 Flash (Mistral Hosted)",
                "efforts": ["low", "high", "max"],
            }],
        },
    ]


def load_task_catalog():
    tasks = []

    for task_file in sorted(TASKS_DIR.glob("*.jsonl")):
        with task_file.open("r", encoding="utf-8-sig") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue

                task = json.loads(line)
                task.setdefault("category", task_file.stem)
                task.setdefault(
                    "task_id",
                    task.get("id") or f"{task_file.stem}_{line_number:03d}",
                )
                tasks.append({
                    "task_id": task["task_id"],
                    "category": task["category"],
                })

    return tasks


def log(message):
    with lock:
        state["logs"].append(str(message))
        state["logs"] = state["logs"][-300:]
        state["message"] = str(message)


def run_command(command, phase):
    global active_process

    with lock:
        state["phase"] = phase
        state["message"] = phase
        state["progress"] = None

    process = subprocess.Popen(
        command,
        cwd=REPO_ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    with lock:
        active_process = process

    for line in process.stdout:
        line = line.rstrip()
        if not line:
            continue

        log(line)

        # Parse runner progress lines such as [3/6] task_003 ...
        if line.startswith("[") and "/" in line:
            try:
                part = line.split("]", 1)[0][1:]
                current, total = part.split("/", 1)
                with lock:
                    state["progress"] = {
                        "current": int(current),
                        "total": int(total),
                    }
            except (ValueError, IndexError):
                pass

    return_code = process.wait()

    with lock:
        if active_process is process:
            active_process = None

    if return_code != 0:
        raise RuntimeError(
            f"{phase} exited with code {return_code}."
        )


def benchmark_worker():
    global active_process

    try:
        RESULTS.mkdir(parents=True, exist_ok=True)

        before = {
            path.name for path in RESULTS.glob("run_*.json")
        }

        log("Starting benchmark...")
        run_command(
            [sys.executable, "-u", str(RUNNER)],
            "benchmark",
        )

        new_runs = [
            path for path in RESULTS.glob("run_*.json")
            if path.name not in before
        ]

        if not new_runs:
            raise RuntimeError(
                "Runner finished but no new raw result file was found."
            )

        raw_result = max(new_runs, key=lambda path: path.stat().st_mtime)

        log(f"Scoring {raw_result.name}...")
        run_command(
            [
                sys.executable,
                str(SCORER),
                str(raw_result),
            ],
            "scoring",
        )

        log("Rebuilding dashboard...")
        run_command(
            [sys.executable, str(BUILDER)],
            "dashboard",
        )

        with lock:
            state["phase"] = "completed"
            state["message"] = "Benchmark and scoring completed."
            state["running"] = False
            state["finished_at"] = time.time()

        log("All steps completed successfully.")

    except Exception as exc:
        with lock:
            state["phase"] = "error"
            state["error"] = str(exc)
            state["message"] = str(exc)
            state["running"] = False
            state["finished_at"] = time.time()
            active_process = None

        log(f"ERROR: {exc}")



def rescore_worker(raw_files):
    global active_process

    try:
        total = len(raw_files)
        for index, raw_file in enumerate(raw_files, 1):
            with lock:
                state["phase"] = "scoring"
                state["progress"] = {"current": index, "total": total}
            log(f"Rescoring [{index}/{total}] {raw_file.name}...")
            run_command(
                [sys.executable, str(SCORER), str(raw_file)],
                "scoring",
            )

        log("Rebuilding dashboard...")
        run_command([sys.executable, str(BUILDER)], "dashboard")

        with lock:
            state["phase"] = "completed"
            state["message"] = f"Rescored {total} raw result file(s)."
            state["running"] = False
            state["finished_at"] = time.time()
        log("Rescoring completed successfully.")

    except Exception as exc:
        with lock:
            state["phase"] = "error"
            state["error"] = str(exc)
            state["message"] = str(exc)
            state["running"] = False
            state["finished_at"] = time.time()
            active_process = None
        log(f"ERROR: {exc}")

def cloud_worker(config):
    global active_process

    try:
        agent = config["agent"]
        model = config["model"].strip()
        effort = config["effort"]
        task_ids = config["task_ids"]

        if config.get("confirmed") is not True:
            raise RuntimeError("Explicit Cloud run confirmation is required.")
        if agent not in ("antigravity", "codex", "mistral"):
            raise RuntimeError("Unsupported hosted agent.")
        if not model:
            raise RuntimeError("A model ID is required.")
        if not isinstance(task_ids, list) or not task_ids:
            raise RuntimeError("Select at least one task.")
        if len(task_ids) != len(set(task_ids)):
            raise RuntimeError("Duplicate task IDs are not allowed.")

        agent_catalog = next(
            item for item in load_cloud_agent_catalog()
            if item["id"] == agent
        )
        model_entry = next(
            (item for item in agent_catalog["models"] if item["id"] == model),
            None,
        )
        if model_entry is None:
            raise RuntimeError("Selected model is not currently available.")
        if effort not in model_entry["efforts"]:
            raise RuntimeError("Unsupported reasoning effort for this model.")

        available_tasks = {
            task["task_id"] for task in load_task_catalog()
        }
        unknown_ids = [item for item in task_ids if item not in available_tasks]
        if unknown_ids:
            raise RuntimeError("Unknown task ID(s): " + ", ".join(unknown_ids))

        runner = {
            "antigravity": ANTIGRAVITY_RUNNER,
            "codex": CODEX_RUNNER,
            "mistral": VIBE_RUNNER,
        }[agent]
        if not runner.is_file():
            raise RuntimeError(f"Hosted runner was not found: {runner}")

        RESULTS.mkdir(parents=True, exist_ok=True)
        before = {
            path.name for path in RESULTS.glob("run_hosted_*.json")
        }

        command = [
            sys.executable,
            "-u",
            str(runner),
            "--model",
            model,
        ]

        effort_flag = {
            "antigravity": "--effort",
            "codex": "--reasoning-effort",
            "mistral": "--thinking",
        }[agent]
        command.extend([effort_flag, effort])

        for task_id in task_ids:
            command.extend(["--task-id", task_id])

        command.append("--confirm-run")

        log(
            f"Starting {agent} Cloud run: {model}, {effort}, "
            f"{len(task_ids)} selected task(s)."
        )
        run_command(command, "benchmark")

        new_runs = [
            item for item in RESULTS.glob("run_hosted_*.json")
            if item.name not in before
        ]
        if not new_runs:
            raise RuntimeError(
                "Hosted runner finished but no new raw result file was found."
            )

        raw_result = max(
            new_runs,
            key=lambda item: item.stat().st_mtime_ns,
        )

        log(f"Scoring {raw_result.name}...")
        run_command(
            [sys.executable, str(SCORER), str(raw_result)],
            "scoring",
        )

        log("Rebuilding dashboard...")
        run_command(
            [sys.executable, str(BUILDER)],
            "dashboard",
        )

        with lock:
            state["phase"] = "completed"
            state["message"] = "Cloud run and scoring completed."
            state["running"] = False
            state["finished_at"] = time.time()

        log("Cloud run completed successfully.")

    except Exception as exc:
        with lock:
            state["phase"] = "error"
            state["error"] = str(exc)
            state["message"] = str(exc)
            state["running"] = False
            state["finished_at"] = time.time()
            active_process = None

        log(f"ERROR: {exc}")


def dashboard_html():
    path = DASHBOARD_DIR / "index.html"
    if not path.exists():
        subprocess.run(
            [sys.executable, str(BUILDER)],
            cwd=REPO_ROOT,
            check=True,
        )

    content = path.read_text(encoding="utf-8")

    toolbar = """
<div class="section-title home-section-title">Benchmark</div>
<div id="control-panel">
  <div class="control-heading">
    <div class="control-mode">
      <label for="run-mode">Run mode</label>
      <select id="run-mode" onchange="toggleRunMode()">
        <option value="local">Local</option>
        <option value="cloud">Cloud</option>
      </select>
    </div>
    <div class="control-actions">
      <button id="run-button" onclick="startBenchmark()">Run benchmark</button>
      <button id="cloud-run-button" onclick="startCloudBenchmark()" hidden>Run selected Cloud tasks</button>
      <button id="stop-button" onclick="stopBenchmark()" disabled>Stop</button>
    </div>
  </div>
  <div id="cloud-panel" hidden>
    <div class="cloud-fields">
      <label>Hosted agent
        <select id="cloud-agent" onchange="loadCloudModels()">
          <option value="antigravity">Antigravity</option>
          <option value="codex">Codex</option>
          <option value="mistral">Mistral Vibe</option>
        </select>
      </label>
      <label>Model
        <select id="cloud-model" onchange="loadCloudEfforts()">
          <option value="">Loading available models...</option>
        </select>
      </label>
      <label id="cloud-effort-field">Reasoning effort
        <select id="cloud-effort"></select>
      </label>
    </div>
    <div class="cloud-task-heading">
      <strong>Select tasks</strong>
      <span id="cloud-selected-count">0 selected</span>
    </div>
    <div id="cloud-task-list">Loading task catalogue...</div>
  </div>
  <div class="control-progress">
    <div id="control-status">Ready</div>
    <div class="control-metrics">
      <div class="control-metric">
        <div class="control-metric-label">ELAPSED</div>
        <div class="control-metric-value" id="elapsed-value">00:00</div>
      </div>
      <div class="control-metric">
        <div class="control-metric-label">EST. REMAINING</div>
        <div class="control-metric-value" id="eta-value">Р Р†Р вЂљРІР‚Сњ</div>
      </div>
      <div class="control-metric">
        <div class="control-metric-label">TASKS COMPLETED</div>
        <div class="control-metric-value" id="tasks-value">0 / 0</div>
      </div>
    </div>
    <div class="progress-track"><div id="progress-fill"></div></div>
  </div>
  <details class="control-activity">
    <summary>Activity log</summary>
    <textarea id="control-log" readonly aria-label="Benchmark activity log">Dashboard server ready.</textarea>
  </details>
</div>
"""
    styles = """
#control-panel{background:var(--panel);border:1px solid var(--border);
  border-radius:var(--radius);padding:14px 16px;margin:0;min-width:0;box-sizing:border-box}
.control-heading{display:flex;justify-content:space-between;align-items:center;
  gap:16px;flex-wrap:wrap}
.control-mode{display:flex;align-items:center;gap:9px;font-size:12px;color:var(--muted)}
.control-mode select,.cloud-fields select,.cloud-fields input{
  border:1px solid var(--border);border-radius:7px;padding:8px 10px;
  background:var(--panel2);color:var(--text);font:inherit;font-size:12px;
  min-width:0;box-sizing:border-box}
#cloud-panel{margin-top:16px;padding-top:14px;border-top:1px solid var(--border)}
.cloud-fields{display:grid;grid-template-columns:1fr 2fr 1fr;gap:12px}
.cloud-fields label{display:flex;flex-direction:column;gap:6px;
  color:var(--muted);font-size:11px;font-weight:650;min-width:0}
.cloud-task-heading{display:flex;justify-content:space-between;gap:12px;
  margin:16px 0 9px;font-size:12px}
#cloud-selected-count{color:var(--muted);font-weight:400}
#cloud-task-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));
  gap:10px;max-height:260px;overflow:auto}
.cloud-task-category{border:1px solid var(--border);border-radius:8px;
  padding:10px;background:var(--panel2);min-width:0}
.cloud-task-category strong{display:block;font-size:11px;margin-bottom:8px;
  color:var(--text);text-transform:capitalize}
.cloud-task-item{display:flex;align-items:center;gap:7px;margin:6px 0;
  font-size:11px;color:var(--muted);overflow-wrap:anywhere}
.cloud-task-item input{accent-color:var(--accent);margin:0}
#cloud-run-button{background:var(--accent);color:#0b0e14;
  border-color:var(--accent);font-weight:700}
#cloud-run-button:disabled{opacity:.4;cursor:not-allowed}
.control-actions{display:flex;gap:8px;flex-wrap:wrap}
.control-actions button{border:1px solid var(--border);border-radius:8px;
  padding:9px 14px;background:var(--panel2);color:var(--text);
  cursor:pointer;font:inherit;font-size:12px}
#run-button{background:var(--accent);color:#0b0e14;border-color:var(--accent);
  font-weight:700}
.control-actions button:disabled{opacity:.4;cursor:not-allowed}
.control-progress{margin-top:18px;min-width:0}
#control-status{font-size:15px;font-weight:700;color:var(--text);
  overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.control-metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));
  gap:10px;margin-top:12px}
.control-metric{min-width:0;padding:12px 14px;border:1px solid var(--border);
  border-radius:9px;background:var(--panel2)}
.control-metric-label{font-size:10px;font-weight:750;letter-spacing:.09em;
  color:var(--muted);margin-bottom:6px}
.control-metric-value{font-size:22px;font-weight:800;color:var(--text);
  font-variant-numeric:tabular-nums;line-height:1.25;white-space:nowrap}
#eta-value{color:var(--accent)}
#tasks-value{color:var(--text)}
.progress-track{height:10px;background:var(--panel2);border-radius:8px;
  overflow:hidden;margin-top:12px}
#progress-fill{height:100%;width:0;background:var(--accent);transition:width .2s}
.control-activity{margin-top:12px;font-size:10px;color:var(--muted)}
.control-activity summary{cursor:pointer;user-select:none}
#control-log{display:block;width:100%;height:150px;box-sizing:border-box;
  resize:vertical;overflow:auto;white-space:pre;overflow-wrap:normal;
  background:#090c12;border:0;border-radius:8px;
  padding:10px;margin:10px 0 0;color:var(--muted);font:11px/1.5 monospace}
@media(max-width:600px){
  #control-panel{padding:14px}
  .control-heading{gap:10px}
  .cloud-fields{grid-template-columns:1fr}
  .control-mode{width:100%}
  .control-metrics{gap:6px}
  .control-metric{padding:10px 8px}
  .control-metric-label{font-size:9px}
  .control-metric-value{font-size:17px}
}
"""
    script = """
<script>
const controlStatus = document.getElementById("control-status");
const controlLog = document.getElementById("control-log");
const progressFill = document.getElementById("progress-fill");
const runButton = document.getElementById("run-button");
const stopButton = document.getElementById("stop-button");
let wasRunning = false;

function formatDuration(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return "--:--";
  seconds = Math.floor(seconds);
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const remainder = seconds % 60;
  return hours > 0
    ? `${hours}:${String(minutes).padStart(2, "0")}:${String(remainder).padStart(2, "0")}`
    : `${String(minutes).padStart(2, "0")}:${String(remainder).padStart(2, "0")}`;
}

async function api(path, method="GET", body=null) {
  const options = {method};
  if (body !== null) {
    options.headers = {"Content-Type": "application/json"};
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}

const runMode = document.getElementById("run-mode");
const cloudPanel = document.getElementById("cloud-panel");
const cloudRunButton = document.getElementById("cloud-run-button");
const cloudAgent = document.getElementById("cloud-agent");
const cloudModel = document.getElementById("cloud-model");
const cloudEffort = document.getElementById("cloud-effort");
const cloudTaskList = document.getElementById("cloud-task-list");
const cloudSelectedCount = document.getElementById("cloud-selected-count");

let cloudOptions = null;

function toggleRunMode() {
  const isCloud = runMode.value === "cloud";
  cloudPanel.hidden = !isCloud;
  runButton.hidden = isCloud;
  cloudRunButton.hidden = !isCloud;
}

function loadCloudModels() {
  if (!cloudOptions) return;

  const agent = cloudOptions.agents.find(item => item.id === cloudAgent.value);
  cloudModel.replaceChildren();

  if (!agent || !agent.models.length) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "No models available";
    cloudModel.appendChild(option);
    cloudEffort.replaceChildren();
    cloudRunButton.disabled = true;
    return;
  }

  for (const model of agent.models) {
    const option = document.createElement("option");
    option.value = model.id;
    option.textContent = model.label;
    cloudModel.appendChild(option);
  }

  cloudModel.value = agent.models[0].id;
  loadCloudEfforts();
}

function loadCloudEfforts() {
  if (!cloudOptions) return;

  const agent = cloudOptions.agents.find(item => item.id === cloudAgent.value);
  const selectedModel = agent?.models.find(
    item => item.id === cloudModel.value
  );

  cloudEffort.replaceChildren();

  if (!agent || !selectedModel) return;

  const effortField = document.getElementById("cloud-effort-field");
  effortField.hidden = agent.id === "antigravity";

  for (const effort of selectedModel.efforts) {
    const option = document.createElement("option");
    option.value = effort;
    option.textContent = effort;
    cloudEffort.appendChild(option);
  }
}

function updateCloudSelectedCount() {
  const count = cloudTaskList.querySelectorAll(
    'input[type="checkbox"]:checked'
  ).length;
  cloudSelectedCount.textContent = count + " selected";
  cloudRunButton.disabled = count === 0;
}

function renderCloudTasks(tasks) {
  cloudTaskList.replaceChildren();

  const categories = new Map();
  for (const task of tasks) {
    if (!categories.has(task.category)) categories.set(task.category, []);
    categories.get(task.category).push(task);
  }

  for (const [category, items] of categories) {
    const group = document.createElement("div");
    group.className = "cloud-task-category";

    const heading = document.createElement("strong");
    heading.textContent = category;
    group.appendChild(heading);

    for (const task of items) {
      const label = document.createElement("label");
      label.className = "cloud-task-item";

      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.value = task.task_id;
      checkbox.addEventListener("change", updateCloudSelectedCount);

      const text = document.createElement("span");
      text.textContent = task.task_id;

      label.append(checkbox, text);
      group.appendChild(label);
    }

    cloudTaskList.appendChild(group);
  }

  updateCloudSelectedCount();
}

async function loadCloudOptions() {
  try {
    cloudOptions = await api("/api/cloud-options");
    renderCloudTasks(cloudOptions.tasks);
    loadCloudModels();
  } catch (error) {
    cloudTaskList.textContent = "Could not load tasks: " + error.message;
    cloudRunButton.disabled = true;
  }
}

async function startCloudBenchmark() {
  const taskIds = Array.from(
    cloudTaskList.querySelectorAll('input[type="checkbox"]:checked')
  ).map(input => input.value);

  const agent = cloudAgent.value;
  const model = cloudModel.value;
  const agentEntry = cloudOptions?.agents.find(item => item.id === agent);
  const modelEntry = agentEntry?.models.find(item => item.id === model);
  const effort = agent === "antigravity"
    ? modelEntry?.efforts[0]
    : cloudEffort.value;

  if (!modelEntry || !effort) {
    controlStatus.textContent = "Select an available model and reasoning effort.";
    return;
  }

  if (taskIds.length === 0) {
    controlStatus.textContent = "Select at least one task.";
    return;
  }

  const confirmed = window.confirm(
    "Start a Cloud benchmark?\\n\\n" +
    "Agent: " + agent + "\\n" +
    "Model: " + model + "\\n" +
    "Reasoning effort: " + effort + "\\n" +
    "Tasks (" + taskIds.length + "): " + taskIds.join(", ") +
    "\\n\\nEach selected task will be run once. No automatic retries."
  );

  if (!confirmed) return;

  try {
    await api("/api/cloud-run", "POST", {
      agent,
      model,
      effort,
      task_ids: taskIds,
      confirmed: true
    });
    await updateStatus();
  } catch (error) {
    controlStatus.textContent = "Could not start Cloud benchmark: " + error.message;
  }
}

async function startBenchmark() {
  try {
    await api("/api/run", "POST");
    await updateStatus();
  } catch (error) {
    controlStatus.textContent = "Could not start benchmark: " + error.message;
  }
}

async function stopBenchmark() {
  try {
    await api("/api/stop", "POST");
    await updateStatus();
  } catch (error) {
    controlStatus.textContent = "Could not stop benchmark: " + error.message;
  }
}

async function updateStatus() {
  try {
    const data = await api("/api/status");
    const running = data.running;

    runButton.disabled = running;
    cloudRunButton.disabled =
      running || cloudTaskList.querySelectorAll('input[type="checkbox"]:checked').length === 0;
    runMode.disabled = running;
    cloudAgent.disabled = running;
    cloudModel.disabled = running;
    cloudEffort.disabled = running;
    document.getElementById("inspection-rescore-all").disabled = running;
    document.getElementById("inspection-rescore-selected").disabled = running;
    cloudTaskList.querySelectorAll("input").forEach(input => {
      input.disabled = running;
    });
    stopButton.disabled = !running;

    controlStatus.textContent = data.message.replace(/^\\[\\d+\\/\\d+\\]\\s*/, "");

    const current = data.progress ? data.progress.current : 0;
    const total = data.progress ? data.progress.total : 0;
    document.getElementById("tasks-value").textContent =
      total > 0 ? `${current} / ${total}` : "0 / 0";



    if (data.started_at) {
      const endTime = data.finished_at || Date.now() / 1000;
      const elapsed = Math.max(0, endTime - data.started_at);
      document.getElementById("elapsed-value").textContent =
        formatDuration(elapsed);

      let etaText = "-";

      if (data.phase === "completed") {
        etaText = "Done";
      } else if (data.phase === "error") {
        etaText = "Stopped";
      } else if (data.running && data.phase === "benchmark") {
        if (data.progress && current >= 2 && total > current) {
          const remaining = (elapsed / current) * (total - current);
          etaText = formatDuration(remaining);
        } else {
          etaText = "Calculating...";
        }
      } else if (data.running) {
        etaText = "Finishing...";
      }

      document.getElementById("eta-value").textContent = etaText;
    } else {
      document.getElementById("elapsed-value").textContent = "00:00";
      document.getElementById("eta-value").textContent = "-";
    }

    if (data.progress && data.progress.total > 0) {
      progressFill.style.width =
        (100 * data.progress.current / data.progress.total) + "%";
    } else if (data.phase === "completed") {
      progressFill.style.width = "100%";
    } else if (!running) {
      progressFill.style.width = "0";
    }

    const nextLog = data.logs.join("\\n") || "Ready";
    if (document.activeElement !== controlLog && controlLog.value !== nextLog) {
      controlLog.value = nextLog;
      controlLog.scrollTop = controlLog.scrollHeight;
    }

    if (wasRunning && !running && data.phase === "completed") {
      setTimeout(() => location.reload(), 1200);
    }

    wasRunning = running;
  } catch (error) {
    controlStatus.textContent = "Server connection lost: " + error.message;
  }
}

toggleRunMode();
loadCloudOptions();
updateStatus();
setInterval(updateStatus, 1000);
</script>
"""

    content = content.replace(
        '<div id="home-benchmark-slot"></div>',
        toolbar,
        1,
    )
    content = content.replace(
        "</style>",
        styles + "\n</style>",
        1,
    )
    content = content.replace("</body>", script + "\n</body>", 1)
    return content.encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        payload = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/api/status":
            with lock:
                snapshot = dict(state)
            self.send_json(snapshot)
            return

        if path == "/api/cloud-options":
            try:
                self.send_json({
                    "agents": load_cloud_agent_catalog(),
                    "tasks": load_task_catalog(),
                })
            except Exception as exc:
                self.send_json({"error": str(exc)}, 500)
            return

        if path == "/":
            try:
                payload = dashboard_html()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload)
            except Exception as exc:
                self.send_json({"error": str(exc)}, 500)
            return

        self.send_error(404)

    def do_POST(self):
        global active_process

        path = urlparse(self.path).path

        if path == "/api/run":
            with lock:
                if state["running"]:
                    self.send_json({"error": "A benchmark is already running."}, 409)
                    return

                state.update({
                    "running": True,
                    "phase": "starting",
                    "message": "Starting benchmark...",
                    "progress": None,
                    "logs": [],
                    "error": None,
                    "started_at": time.time(),
                    "finished_at": None,
                })

            threading.Thread(
                target=benchmark_worker,
                daemon=True,
            ).start()

            self.send_json({"started": True}, 202)
            return

        if path == "/api/cloud-run":
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
                if content_length <= 0 or content_length > 32768:
                    self.send_json({"error": "Invalid request size."}, 400)
                    return

                payload = json.loads(self.rfile.read(content_length))
                if not isinstance(payload, dict):
                    raise ValueError("Request body must be a JSON object.")

                agent = payload.get("agent")
                model = payload.get("model")
                effort = payload.get("effort")
                task_ids = payload.get("task_ids")

                if payload.get("confirmed") is not True:
                    raise ValueError("Explicit confirmation is required.")
                if agent not in ("antigravity", "codex", "mistral"):
                    raise ValueError("Select a supported hosted agent.")
                if not isinstance(model, str) or not model.strip() or len(model) > 200:
                    raise ValueError("Select an available model.")
                if any(ord(char) < 32 for char in model):
                    raise ValueError("Model ID contains invalid control characters.")

                agent_catalog = next(
                    item for item in load_cloud_agent_catalog()
                    if item["id"] == agent
                )
                model_entry = next(
                    (item for item in agent_catalog["models"] if item["id"] == model.strip()),
                    None,
                )
                if model_entry is None:
                    raise ValueError("Selected model is not currently available.")
                if not isinstance(task_ids, list) or not task_ids:
                    raise ValueError("Select at least one task.")
                if any(not isinstance(item, str) or not item for item in task_ids):
                    raise ValueError("Task IDs must be non-empty strings.")
                if len(task_ids) != len(set(task_ids)):
                    raise ValueError("Duplicate task IDs are not allowed.")

                if effort not in model_entry["efforts"]:
                    raise ValueError("Select a reasoning effort supported by this model.")

                available_tasks = {
                    task["task_id"] for task in load_task_catalog()
                }
                unknown_ids = [
                    item for item in task_ids
                    if item not in available_tasks
                ]
                if unknown_ids:
                    raise ValueError(
                        "Unknown task ID(s): " + ", ".join(unknown_ids)
                    )

                config = {
                    "agent": agent,
                    "model": model.strip(),
                    "effort": effort,
                    "task_ids": task_ids,
                    "confirmed": True,
                }

            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                self.send_json({"error": str(exc)}, 400)
                return
            except Exception as exc:
                self.send_json({"error": str(exc)}, 500)
                return

            with lock:
                if state["running"]:
                    self.send_json(
                        {"error": "A benchmark is already running."},
                        409,
                    )
                    return

                state.update({
                    "running": True,
                    "phase": "starting",
                    "message": "Starting Cloud benchmark...",
                    "progress": None,
                    "logs": [],
                    "error": None,
                    "started_at": time.time(),
                    "finished_at": None,
                })

            threading.Thread(
                target=cloud_worker,
                args=(config,),
                daemon=True,
            ).start()

            self.send_json({"started": True}, 202)
            return

        if path == "/api/rescore":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 32768:
                    self.send_json({"error": "Invalid request body."}, 400)
                    return

                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict) or payload.get("confirmed") is not True:
                    raise ValueError("Explicit rescore confirmation is required.")

                scope = payload.get("scope")
                raw_files = []

                if scope == "all":
                    raw_files = sorted(
                        list(RESULTS.glob("run_*.json")) +
                        list(IMPORTED_RUNS.glob("run_*.json")),
                        key=lambda item: (str(item.parent), item.name.lower())
                    )
                elif scope == "selected":
                    filenames = payload.get("filenames")
                    if payload.get("source") == "audited":
                        raise ValueError("Audited reports cannot be rescored from the archive.")
                    if not isinstance(filenames, list) or not filenames or len(filenames) > 100:
                        raise ValueError("Select at least one original report.")
                    for filename in filenames:
                        match = re.fullmatch(
                            r"score_(run_(?:hosted_)?\d{8}_\d{6}_\d+|run_webchat_[a-z0-9_-]+_\d{8}_\d{6})\.json",
                            str(filename or "")
                        )
                        if not match:
                            raise ValueError("Invalid score report filename.")
                        raw_name = match.group(1) + ".json"
                        candidates = [
                            RESULTS / raw_name,
                            IMPORTED_RUNS / raw_name,
                        ]
                        raw_file = next((item for item in candidates if item.is_file()), None)
                        if raw_file is None:
                            raise ValueError(f"Raw result file not found: {raw_name}")
                        raw_files.append(raw_file)
                    raw_files = list(dict.fromkeys(raw_files))
                else:
                    raise ValueError("Invalid rescore scope.")

                if not raw_files:
                    raise ValueError("No raw result files were found to rescore.")

            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                self.send_json({"error": str(exc)}, 400)
                return

            with lock:
                if state["running"]:
                    self.send_json({"error": "Another benchmark operation is already running."}, 409)
                    return
                state.update({
                    "running": True,
                    "phase": "starting",
                    "message": f"Preparing to rescore {len(raw_files)} raw file(s)...",
                    "progress": None,
                    "logs": [],
                    "error": None,
                    "started_at": time.time(),
                    "finished_at": None,
                })

            threading.Thread(
                target=rescore_worker,
                args=(raw_files,),
                daemon=True,
            ).start()
            self.send_json({"started": True, "count": len(raw_files)}, 202)
            return
        if path == "/api/delete-report":
            with lock:
                if state["running"]:
                    self.send_json(
                        {"error": "Cannot delete results while a benchmark is running."},
                        409
                    )
                    return

            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 4096:
                    self.send_json({"error": "Invalid request body."}, 400)
                    return

                payload = json.loads(self.rfile.read(length))
                filename = payload.get("filename") if isinstance(payload, dict) else None
                source = payload.get("source", "original") if isinstance(payload, dict) else None

                match = re.fullmatch(
                    r"score_(run_(?:hosted_)?\d{8}_\d{6}_\d+|run_webchat_[a-z0-9_-]+_\d{8}_\d{6})\.json",
                    str(filename or "")
                )
                if not match:
                    self.send_json({"error": "Invalid result filename."}, 400)
                    return

                if source not in ("original", "audited"):
                    self.send_json({"error": "Invalid result source."}, 400)
                    return

                results_root = AUDITED_RESULTS if source == "audited" else RESULTS
                results_dir = results_root.resolve()
                score_path = (results_root / filename).resolve()
                if score_path.parent != results_dir:
                    self.send_json({"error": "Invalid result path."}, 400)
                    return
                if not score_path.is_file():
                    self.send_json({"error": "Score report was not found."}, 404)
                    return

                score_path.unlink()
                raw_deleted = False
                if source == "original":
                    raw_path = (RESULTS / f"{match.group(1)}.json").resolve()
                    if raw_path.parent != RESULTS.resolve():
                        self.send_json({"error": "Invalid raw result path."}, 400)
                        return
                    if raw_path.is_file():
                        raw_path.unlink()
                        raw_deleted = True

                subprocess.run(
                    [sys.executable, str(BUILDER)],
                    cwd=REPO_ROOT,
                    check=True,
                    capture_output=True,
                    text=True
                )

                self.send_json({
                    "deleted": True,
                    "score_file": filename,
                    "raw_file_deleted": raw_deleted
                })
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                self.send_json({"error": f"Invalid delete request: {exc}"}, 400)
            except subprocess.CalledProcessError as exc:
                self.send_json({
                    "error": "Files were deleted, but the dashboard rebuild failed."
                }, 500)
            except OSError as exc:
                self.send_json({"error": f"Could not delete result: {exc}"}, 500)
            return

        if path == "/api/stop":
            with lock:
                process = active_process

            if process and process.poll() is None:
                process.terminate()
                self.send_json({"stopping": True})
            else:
                self.send_json({"stopping": False, "message": "No active process."})

            return

        self.send_error(404)

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    print(f"TrendScope benchmark dashboard: http://{HOST}:{PORT}")
    print("Only accessible from this computer. Press Ctrl+C to stop.")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()










