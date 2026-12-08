import json
import re
import html
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
AUDITED_RESULTS_DIR = RESULTS_DIR / "results_rescored_20261202_audited75_v2"
OUTPUT = Path(__file__).resolve().parent / "index.html"


def load_reports():
    # Audited reports take precedence over historical reports with the same filename.
    # Original reports without an audited counterpart remain visible (including new runs).
    reports_by_file = {}

    for directory, is_audited in (
        (RESULTS_DIR, False),
        (RESULTS_DIR.parent / "manual_benchmark" / "imported_runs", False),
        (RESULTS_DIR / "webchat_rescored_20261204", False),
        (RESULTS_DIR / "webchat_rescored_20261205", False),
        (AUDITED_RESULTS_DIR, True),
    ):
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("score_*.json"), reverse=True):
            try:
                with path.open("r", encoding="utf-8-sig") as file:
                    report = json.load(file)
                report["_file"] = path.name
                report["_is_audited"] = is_audited
                reports_by_file[path.name] = report
            except (OSError, json.JSONDecodeError) as exc:
                print(f"Skipping {path.name}: {exc}")

    def report_sort_timestamp(report):
        source = report.get("_file") or report.get("source_file") or ""
        match = re.search(r"(?:^|_)(\d{8})_(\d{6})(?:_|\.|$)", str(source))
        if match:
            try:
                return datetime.strptime(
                    "".join(match.groups()), "%Y%m%d%H%M%S"
                ).timestamp()
            except ValueError:
                pass
        return 0

    return sorted(
        reports_by_file.values(),
        key=report_sort_timestamp,
        reverse=True
    )


def main():
    reports = load_reports()
    data = json.dumps(reports, ensure_ascii=False)
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

    template = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TrendScope В· Local LLM Benchmark</title>
<style>
:root {
  color-scheme: dark;
  --bg:#0b0e14; --panel:#121722; --panel2:#171e2b;
  --border:#252e3d; --text:#e8edf5; --muted:#8491a5;
  --accent:#8b9cff; --green:#49d6a0; --yellow:#f3c969;
  --red:#f07883; --radius:14px;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
  font:14px/1.5 Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1440px;margin:auto;padding:38px 34px 60px}
header{display:flex;justify-content:space-between;align-items:center;
  gap:20px;margin-bottom:30px}
.eyebrow{color:var(--accent);font-size:11px;font-weight:700;
  letter-spacing:2px;text-transform:uppercase}
h1{font-size:28px;letter-spacing:-.8px;margin:5px 0}
.subtitle{color:var(--muted)}
.version{border:1px solid var(--border);border-radius:30px;padding:7px 12px;
  color:var(--muted);font-size:12px}
.section-title{font-size:15px;font-weight:700;margin:30px 0 13px}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}
.card,.panel{background:var(--panel);border:1px solid var(--border);
  border-radius:var(--radius)}
.metric{padding:18px 20px}
.metric-label{color:var(--muted);font-size:12px}
.metric-value{font-size:27px;font-weight:700;letter-spacing:-.7px;margin-top:5px}
.metric-note{font-size:11px;color:var(--muted);margin-top:3px}
.layout{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(320px,1fr);
  gap:14px}
.panel{padding:20px;min-width:0}
.panel-head{display:flex;align-items:center;justify-content:space-between;
  gap:12px;margin-bottom:16px}
.panel-title{font-weight:700;font-size:14px}
.panel-note{font-size:11px;color:var(--muted)}
.leaderboard-mode-control{display:flex;align-items:center;gap:8px;
  color:var(--muted);font-size:11px}
.leaderboard-mode-control select{background:var(--panel2);color:var(--text);
  border:1px solid var(--border);border-radius:7px;padding:6px 9px;font:inherit}
table{width:100%;border-collapse:collapse;text-align:left}
th{font-size:10px;text-transform:uppercase;letter-spacing:1px;
  color:var(--muted);font-weight:600;padding:10px 9px;border-bottom:1px solid var(--border)}
th[data-sort]{cursor:pointer;white-space:nowrap;user-select:none}
th[data-sort]:hover{color:var(--text)}
.sort-indicator{color:var(--accent);margin-left:4px}
td{padding:13px 9px;border-bottom:1px solid #202938;font-size:12px}
tr:last-child td{border-bottom:0}
tbody tr{cursor:pointer}
tbody tr:hover{background:var(--panel2)}
tbody tr.active{background:#202944}
.rank{color:var(--muted);width:30px}
.model{font-weight:650;color:var(--text)}
.score{font-weight:750;font-size:14px}
.good{color:var(--green)} .mid{color:var(--yellow)} .low{color:var(--red)}
.muted{color:var(--muted)}
.pill{display:inline-block;border:1px solid var(--border);border-radius:20px;
  padding:3px 8px;color:var(--muted);font-size:10px}
.bar-row{display:grid;grid-template-columns:105px 1fr 42px;gap:10px;
  align-items:center;margin:13px 0}
.bar-label{font-size:12px;color:#b8c3d3;overflow:hidden;text-overflow:ellipsis}
.track{height:7px;background:#252e3d;border-radius:10px;overflow:hidden}
.fill{height:100%;background:var(--accent);border-radius:10px}
.bar-value{text-align:right;font-size:11px;color:var(--muted)}
.empty{padding:35px 15px;text-align:center;color:var(--muted)}
.run-list{display:flex;flex-direction:column;gap:8px}
.run{display:flex;justify-content:space-between;align-items:center;
  gap:12px;background:var(--panel2);padding:12px 14px;border-radius:10px}
.run-name{font-size:12px;font-weight:650}
.run-meta{font-size:11px;color:var(--muted);margin-top:3px}
.run-score{font-size:14px;font-weight:700;white-space:nowrap}

.run{cursor:pointer;border:1px solid transparent;border-radius:8px;padding:9px}
.run:hover{background:var(--surface-2)}
.run.active{border-color:var(--accent);background:var(--surface-2)}
.inspection-grid{display:grid;grid-template-columns:minmax(220px,0.8fr) minmax(0,2fr);gap:20px}
.inspection-file{font-size:11px;color:var(--muted);margin-top:4px;overflow-wrap:anywhere}
.attempt-status{display:inline-block;font-size:10px;font-weight:700;margin-top:5px}
.status-passed{color:#4ade80}.status-failed{color:#f87171}
.status-partial{color:#fbbf24}.status-incomplete{color:#fbbf24}
.status-request_failed{color:#f87171}.status-skipped{color:var(--muted)}
.attempt-list{display:flex;flex-direction:column;gap:8px;max-height:560px;overflow:auto}
.attempt-category{border:1px solid var(--border);border-radius:8px;overflow:hidden;background:var(--surface);flex:0 0 auto}
.attempt-category>summary{padding:12px;cursor:pointer;font-size:12px;font-weight:700;display:flex;align-items:center;justify-content:space-between;gap:10px;list-style:none}
.attempt-category>summary::-webkit-details-marker{display:none}
.attempt-category>summary::after{content:"";width:7px;height:7px;border-right:1.5px solid var(--muted);border-bottom:1.5px solid var(--muted);transform:rotate(45deg);transition:transform .15s;flex:0 0 auto}
.attempt-category[open]>summary{border-bottom:1px solid var(--border)}
.attempt-category[open]>summary::after{transform:rotate(225deg)}
.attempt-category-stats{display:flex;align-items:center;gap:10px;margin-left:auto;white-space:nowrap}
.attempt-category-score{font-size:12px;font-weight:750;border:1px solid transparent;border-radius:6px;padding:4px 8px;font-variant-numeric:tabular-nums}
.attempt-score-excellent{color:#4ade80;background:rgba(74,222,128,.12);border-color:rgba(74,222,128,.3)}
.attempt-score-good{color:#60a5fa;background:rgba(96,165,250,.12);border-color:rgba(96,165,250,.3)}
.attempt-score-medium{color:#fbbf24;background:rgba(251,191,36,.12);border-color:rgba(251,191,36,.3)}
.attempt-score-low{color:#f87171;background:rgba(248,113,113,.12);border-color:rgba(248,113,113,.3)}
.attempt-score-none{color:var(--muted);background:var(--surface-2);border-color:var(--border)}
.attempt-category-pass{font-size:11px;color:var(--muted);font-weight:500;font-variant-numeric:tabular-nums}
.attempt-category-items{display:flex;flex-direction:column;gap:6px;padding:8px;flex:0 0 auto}
.attempt{width:100%;flex:0 0 auto;text-align:left;background:var(--surface-2);color:var(--text);border:1px solid var(--border);border-radius:8px;padding:10px;cursor:pointer;font:inherit}
.attempt:hover,.attempt.active{border-color:var(--accent)}
.attempt-title{font-size:12px;font-weight:650}
.attempt-meta{font-size:11px;color:var(--muted);margin-top:4px}
.detail-block{margin-top:16px}
.detail-label{font-size:11px;color:var(--muted);font-weight:700;text-transform:uppercase;letter-spacing:.05em;margin-bottom:7px}
.detail-pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--surface-2);border:1px solid var(--border);border-radius:8px;padding:12px;font:12px/1.55 ui-monospace,SFMono-Regular,Consolas,monospace;max-height:360px;overflow:auto}

.markdown-body{
  padding:13px 15px;background:var(--surface-2);color:var(--text);
  font-size:13px;line-height:1.65;overflow-wrap:anywhere;max-height:560px;overflow:auto
}
.markdown-body>:first-child{margin-top:0}
.markdown-body>:last-child{margin-bottom:0}
.markdown-body p{margin:9px 0}
.markdown-body h1,.markdown-body h2,.markdown-body h3,
.markdown-body h4,.markdown-body h5,.markdown-body h6{
  margin:17px 0 8px;line-height:1.3;color:var(--text)
}
.markdown-body h1{font-size:19px}.markdown-body h2{font-size:17px}
.markdown-body h3{font-size:15px}.markdown-body h4{font-size:14px}
.markdown-body ul,.markdown-body ol{padding-left:23px;margin:9px 0}
.markdown-body li{margin:3px 0}
.markdown-body blockquote{
  margin:10px 0;padding:7px 13px;border-left:3px solid var(--accent);
  background:var(--surface);color:var(--muted)
}
.markdown-body table{border-collapse:collapse;width:100%;margin:12px 0;font-size:12px}
.markdown-body th,.markdown-body td{
  border:1px solid var(--border);padding:7px 9px;text-align:left;vertical-align:top
}
.markdown-body th{background:var(--surface);font-weight:700}
.markdown-body a{color:var(--accent);text-decoration:underline}
.markdown-body code{
  font:12px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace;
  background:var(--surface);border:1px solid var(--border);
  border-radius:4px;padding:1px 4px
}
.markdown-body pre{
  margin:11px 0;padding:12px;background:var(--surface);
  border:1px solid var(--border);border-radius:7px;overflow:auto;
  white-space:pre;max-height:420px
}
.markdown-body pre code{padding:0;border:0;background:none;border-radius:0}
.markdown-body hr{border:0;border-top:1px solid var(--border);margin:15px 0}
.markdown-body img{max-width:100%}
.markdown-body .hl-comment{color:#8b949e}
.markdown-body .hl-string{color:#a5d6ff}
.markdown-body .hl-keyword{color:#ff9bce}
.markdown-body .hl-number{color:#d2a8ff}
.markdown-body .hl-tag{color:#7ee787}
.markdown-body .hl-attribute{color:#d2a8ff}
.markdown-body .hl-function{color:#79c0ff}
.markdown-body .hl-operator{color:#ff9bce}

.detail-metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(105px,1fr));gap:8px}
.detail-metric{background:var(--surface-2);border-radius:8px;padding:10px}
.detail-metric strong{display:block;font-size:16px}
.detail-metric span{font-size:10px;color:var(--muted)}
.footer{margin-top:28px;color:var(--muted);font-size:11px;text-align:center}
@media(max-width:900px){.layout{grid-template-columns:1fr}}
@media(max-width:650px){main{padding:24px 14px}.metrics{grid-template-columns:repeat(2,1fr)}
  .inspection-grid{grid-template-columns:1fr}
  header{align-items:flex-start;flex-direction:column}h1{font-size:23px}
  .panel{padding:14px}td,th{padding:10px 5px}.bar-row{grid-template-columns:85px 1fr 38px}}

/* Task inspector run selector and collapsible detail shell */
.inspection-header{align-items:center;gap:16px;flex-wrap:wrap}
.inspection-run-control{display:flex;flex-direction:column;gap:5px;min-width:220px}
.inspection-run-control label{font-size:10px;color:var(--muted);font-weight:650}
.inspection-run-select{
  max-width:360px;width:100%;padding:9px 30px 9px 10px;
  border:1px solid var(--border);border-radius:7px;
  background:var(--surface-2);color:var(--text);
  font:inherit;font-size:11px;
}
.inspection-run-select:disabled{opacity:.5;cursor:not-allowed}
.inspection-detail-shell{
  margin-top:14px;border:1px solid var(--border);
  border-radius:9px;background:var(--surface);overflow:hidden;
}
.inspection-detail-shell>summary{
  padding:12px 14px;cursor:pointer;font-size:12px;
  font-weight:700;color:var(--text);list-style:none;
  display:flex;align-items:center;justify-content:space-between;
}
.inspection-detail-shell>summary::-webkit-details-marker{display:none}
.inspection-detail-shell>summary::after{content:"+";color:var(--muted);font-size:16px;font-weight:400}
.inspection-detail-shell[open]>summary{border-bottom:1px solid var(--border)}
.inspection-detail-shell[open]>summary::after{content:"?"}
.inspection-detail-shell>#attempt-details{padding:12px}
@media(max-width:650px){
  .inspection-run-control{width:100%;min-width:0}
  .inspection-run-select{max-width:none}
}

/* Task inspection disclosures */
.detail-disclosure{
  border:1px solid var(--border);
  border-radius:8px;
  margin-top:10px;
  overflow:hidden;
  background:var(--surface);
}
.detail-disclosure summary{
  cursor:pointer;
  padding:11px 13px;
  color:var(--text);
  font-size:12px;
  font-weight:650;
  list-style:none;
  display:flex;
  align-items:center;
  justify-content:space-between;
  gap:12px;
}
.detail-disclosure summary::-webkit-details-marker{display:none}
.detail-disclosure summary::after{
  content:"+";
  color:var(--muted);
  font-size:16px;
  font-weight:400;
}
.detail-disclosure[open] summary{
  border-bottom:1px solid var(--border);
}
.detail-disclosure[open] summary::after{content:"?"}
.detail-disclosure .detail-pre{
  margin:0;
  border:0;
  border-radius:0;
}

/* Combined run history and task inspection */
[hidden]{display:none!important}
.inspection-run-list{display:flex;flex-direction:column;gap:9px;margin-top:15px}
.inspection-run-card{
  width:100%;display:flex;align-items:center;justify-content:space-between;
  gap:16px;padding:14px 16px;text-align:left;
  background:var(--surface-2);border:1px solid var(--border);
  border-radius:9px;color:var(--text);cursor:pointer;font:inherit;
}
.inspection-run-card:hover{border-color:var(--accent);background:var(--surface)}
.inspection-run-card-main{display:flex;flex-direction:column;gap:5px;min-width:0}
.inspection-run-card-main strong{font-size:13px}
.inspection-run-card-main span{font-size:10px;color:var(--muted);overflow-wrap:anywhere}
.inspection-run-card-main small{font-size:10px;color:var(--muted)}
.inspection-run-card-score{font-size:18px;font-weight:750;white-space:nowrap}
.inspection-title-link{padding:0;border:0;background:transparent;color:var(--text);font:inherit;font-weight:700;text-align:left;cursor:pointer}
.inspection-title-link:hover{color:var(--accent)}

.inspection-delete-button{
  border:1px solid var(--border);border-radius:8px;padding:9px 13px;
  background:var(--surface-2);color:var(--muted);cursor:pointer;
  font:inherit;font-size:11px;font-weight:650
}
.inspection-delete-button:hover{
  border-color:var(--danger,var(--border));color:var(--text)
}
.inspection-delete-button:disabled{opacity:.5;cursor:wait}

.inspection-selected-header{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
.inspection-overview-metrics{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin-top:18px}
.inspection-overview-metric{padding:12px;background:var(--surface-2);border:1px solid var(--border);border-radius:8px;min-width:0}
.inspection-overview-metric strong{display:block;font-size:17px;overflow-wrap:anywhere}
.inspection-overview-metric span{display:block;margin-top:5px;color:var(--muted);font-size:10px}
.inspection-workspace{margin-top:18px;border:1px solid var(--border);border-radius:9px;overflow:hidden}
.inspection-workspace>summary{padding:14px 16px;cursor:pointer;font-size:12px;font-weight:700;list-style:none;display:flex;justify-content:space-between;align-items:center}
.inspection-workspace>summary::-webkit-details-marker{display:none}
.inspection-workspace>summary::after{content:"+";font-size:17px;color:var(--muted);font-weight:400}
.inspection-workspace[open]>summary{border-bottom:1px solid var(--border)}
.inspection-workspace[open]>summary::after{content:"?"}
.inspection-workspace .inspection-grid{padding:14px}
@media(max-width:900px){.inspection-overview-metrics{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:600px){.inspection-overview-metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.inspection-run-card{padding:11px}}

/* Application navigation */
.app-shell{display:flex;min-height:100vh}
.sidebar{width:230px;min-width:230px;background:#101521;border-right:1px solid var(--border);padding:22px 14px;display:flex;flex-direction:column;gap:7px}
.sidebar-brand{display:flex;align-items:center;gap:11px;padding:4px 8px 22px;margin-bottom:12px;border-bottom:1px solid var(--border)}
.brand-icon{width:34px;height:34px;border-radius:10px;background:#2563eb;color:white;display:grid;place-items:center;font-size:19px;font-weight:800}
.sidebar-brand strong{display:block;font-size:14px}
.sidebar-brand small{display:block;color:var(--muted);font-size:9px;letter-spacing:1px;margin-top:3px}
.nav-label{font-size:9px;font-weight:750;letter-spacing:1px;color:var(--muted);padding:17px 10px 5px}
.nav-item{display:flex;align-items:center;gap:11px;width:100%;border:1px solid transparent;background:transparent;color:var(--muted);padding:10px;border-radius:7px;text-align:left;font:inherit;font-size:12px;cursor:pointer}
.nav-item span{width:17px;text-align:center;font-size:14px}
.nav-item:hover{background:var(--surface-2);color:var(--text)}
.nav-item.active{background:rgba(59,130,246,.13);border-color:rgba(59,130,246,.25);color:#60a5fa;font-weight:700}
.sidebar-spacer{flex:1;min-height:20px}
.sidebar-footer{font-size:10px;color:var(--muted);padding:15px 9px 3px;border-top:1px solid var(--border);margin-top:10px}
.main-content{flex:1;min-width:0;width:calc(100% - 230px)}
.page{display:none}
.page.active{display:block}
.overview-welcome{margin-top:22px}
.overview-description,.placeholder-panel p{color:var(--muted);font-size:12px;line-height:1.7}
.overview-links{display:flex;gap:9px;flex-wrap:wrap;margin-top:16px}
.overview-link{background:var(--surface-2);border:1px solid var(--border);color:var(--text);border-radius:7px;padding:9px 12px;font:inherit;font-size:11px;cursor:pointer}
.overview-link:hover{border-color:var(--accent)}
.placeholder-panel{max-width:850px;padding:30px}
.placeholder-icon{font-size:26px;color:#60a5fa;margin-bottom:16px}
.placeholder-note{font-size:11px;color:var(--muted);margin-top:18px}
@media(max-width:800px){
  .app-shell{display:block}
  .sidebar{width:auto;min-width:0;padding:12px;position:relative;border-right:0;border-bottom:1px solid var(--border)}
  .sidebar-brand{padding-bottom:12px;margin-bottom:4px}
  .nav-label,.sidebar-spacer,.sidebar-footer{display:none}
  .nav-item{display:inline-flex;width:auto;padding:9px 10px;margin:2px}
  .main-content{width:100%}
}


/* Compact homepage */
#page-dashboard.page.active{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);
  gap:8px 14px;align-content:start}
#page-dashboard>.metrics{grid-column:1/-1}
.home-grid-cell{display:flex;flex-direction:column;min-width:0;gap:8px;align-self:start}
#page-dashboard .home-section-title{margin:3px 0 0}
.main-content{max-width:1240px;padding:18px 24px 28px;margin:0 auto}
.main-content header{margin-bottom:14px}
#page-dashboard .section-title{font-size:13px;margin:13px 0 7px}
#page-dashboard .metrics{gap:9px}
#page-dashboard .metric{padding:10px 13px}
#page-dashboard .metric-value{font-size:22px;margin-top:2px}
#page-dashboard .metric-note{margin-top:1px}
#page-dashboard .home-hero{position:relative;height:auto;min-height:0;
  display:flex;flex-direction:column;padding:15px 18px;
  background:linear-gradient(115deg,#171f31,#121722 65%);border:1px solid var(--border);
  border-radius:12px;overflow:visible}
.home-hero-top{display:flex;justify-content:space-between;align-items:center;gap:12px}
.home-hero-label{font-size:11px;color:var(--accent);font-weight:750;
  letter-spacing:1.1px;text-transform:uppercase}
.home-hero-controls{display:flex;gap:6px}
.home-hero-controls button{width:27px;height:27px;border:1px solid var(--border);
  border-radius:7px;background:var(--panel2);color:var(--text);cursor:pointer}
.home-hero-controls button:hover{border-color:var(--accent)}
.home-hero-model{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;
  overflow:hidden;min-height:2.5em;max-height:2.5em;font-size:clamp(18px,2vw,25px);
  line-height:1.25;font-weight:750;letter-spacing:-.4px;margin-top:10px;
  overflow-wrap:anywhere}
.home-hero-value{display:inline-block;font-size:14px;font-weight:700;color:var(--green);margin-top:5px}
.home-hero-note{display:block;color:var(--muted);font-size:11px;margin-top:2px;
  min-height:1.4em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.home-hero-bottom{display:flex;align-items:center;justify-content:space-between;
  margin-top:auto;padding-top:8px}
.home-hero-dots{display:flex;gap:5px}
.home-hero-dots button{width:20px;height:4px;padding:0;border:0;border-radius:5px;
  background:var(--border);cursor:pointer}
.home-hero-dots button.active{background:var(--accent)}
.home-hero-hint{font-size:9px;color:var(--muted)}
.home-hero-progress{height:3px;background:var(--border);border-radius:4px;
  overflow:hidden;margin-top:11px}
.home-hero-progress span{display:block;width:0;height:100%;background:var(--accent)}
.home-hero-progress span.running{animation:homeHeroProgress 6.5s linear forwards}
.home-hero.paused .home-hero-progress span{animation-play-state:paused}
@keyframes homeHeroProgress{from{width:0}to{width:100%}}
.home-chart-panel{padding:12px 15px}
.home-chart-head{display:block;margin-bottom:8px}
.home-chart-head .panel-note{margin-top:2px}
.home-chart-tabs{display:flex;gap:5px;overflow-x:auto;padding:2px 0 7px;
  scrollbar-width:thin}
.home-chart-tab{flex:0 0 auto;border:1px solid var(--border);border-radius:7px;
  background:var(--panel2);color:var(--muted);padding:5px 9px;font:inherit;
  font-size:10px;cursor:pointer;white-space:nowrap}
.home-chart-tab:hover{color:var(--text);border-color:var(--accent)}
.home-chart-tab.active{background:rgba(139,156,255,.14);border-color:var(--accent);color:var(--text)}
.home-chart-wrap{height:auto;min-height:190px;position:relative;margin-top:2px}
#home-chart{display:block;width:100%;height:190px}
.home-chart-empty{position:absolute;inset:0;display:grid;place-items:center;
  color:var(--muted);font-size:12px;pointer-events:none}
.home-text-link{background:none;border:0;color:var(--accent);font:inherit;font-size:10px;cursor:pointer}
.home-text-link:hover{text-decoration:underline}

.analytics-panel{padding:18px}
.analytics-controls{display:flex;flex-wrap:wrap;gap:12px;margin-bottom:20px}
.analytics-filter{display:flex;flex-direction:column;gap:5px;min-width:170px;
  color:var(--muted);font-size:11px}
.analytics-filter select{background:var(--panel2);color:var(--text);
  border:1px solid var(--border);border-radius:7px;padding:8px 10px;font:inherit}
.analytics-chart-head{margin-bottom:8px}
.analytics-chart-head .panel-note{margin-top:3px}
.analytics-tabs{display:flex;gap:5px;overflow-x:auto;padding:2px 0 9px;
  scrollbar-width:thin}
.analytics-tab{flex:0 0 auto;border:1px solid var(--border);border-radius:7px;
  background:var(--panel2);color:var(--muted);padding:6px 11px;font:inherit;
  font-size:11px;cursor:pointer;white-space:nowrap}
.analytics-tab:hover{color:var(--text);border-color:var(--accent)}
.analytics-tab.active{background:rgba(139,156,255,.14);
  border-color:var(--accent);color:var(--text)}
.analytics-chart-wrap{height:340px;position:relative}
#analytics-chart{display:block;width:100%;height:340px;touch-action:pan-y}
.analytics-chart-tooltip{position:absolute;z-index:5;max-width:min(280px,calc(100% - 16px));padding:8px 10px;border:1px solid var(--border);border-radius:8px;background:var(--panel2);color:var(--text);font-size:11px;line-height:1.45;white-space:pre-line;box-shadow:0 5px 18px rgba(0,0,0,.28);pointer-events:none}
.analytics-chart-empty{position:absolute;inset:0;display:grid;place-items:center;
  color:var(--muted);font-size:12px;pointer-events:none}
@media(max-width:600px){
  .analytics-panel{padding:12px}
  .analytics-filter{flex:1;min-width:130px}
  .analytics-chart-wrap,#analytics-chart{height:280px}
}

#page-dashboard .home-leaderboard-panel{padding:9px 14px}
#page-dashboard .home-leaderboard-panel .panel-head{margin-bottom:4px}
#page-dashboard .home-leaderboard-panel th{padding:5px 8px}
#page-dashboard .home-leaderboard-panel td{padding:6px 8px;font-size:11px}
#page-dashboard .home-leaderboard-panel .score{font-size:12px}
@media(max-width:800px){
  .main-content{width:100%;max-width:none;padding:15px 14px 24px}
  #page-dashboard{grid-template-columns:minmax(0,1fr)}
  #page-dashboard>.metrics,#page-dashboard>.home-grid-cell{grid-column:1;grid-row:auto}
  #page-dashboard .metrics{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media(max-width:600px){
  .home-hero{padding:13px}
  .home-chart-panel{padding:10px}
  .home-chart-tab{padding:5px 7px}
}


.compare-panel{padding:20px}
.compare-run-list{display:flex;flex-direction:column;gap:7px;
  max-height:280px;overflow-y:auto;padding:2px 7px 2px 2px}
.compare-run-option{flex-shrink:0}
.compare-section-row td{background:var(--panel2);color:var(--accent);
  font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.08em}
.compare-category-name{text-transform:capitalize}
.compare-value-note{font-size:10px;color:var(--muted);margin-left:5px}
.compare-value-best{color:var(--success,#22c55e);font-weight:700}
.compare-value-worst{color:var(--danger,#ef4444);font-weight:700}
.compare-run-option{display:flex;align-items:flex-start;gap:10px;
  min-width:0;padding:11px 12px;background:var(--panel2);
  border:1px solid var(--border);border-radius:9px;cursor:pointer}
.compare-run-option:hover{border-color:var(--accent)}
.compare-run-option input{margin:3px 0 0;accent-color:var(--accent);flex-shrink:0}
.compare-run-option input:disabled{cursor:not-allowed}
.compare-run-info{min-width:0}
.compare-run-model{font-size:12px;font-weight:650;overflow-wrap:anywhere}
.compare-run-date{font-size:11px;color:var(--muted);margin-top:3px}
.compare-selection-note{font-size:11px;color:var(--muted);margin-top:12px}
.compare-summary{margin-top:22px;overflow-x:auto}
.compare-summary table{min-width:560px}
.compare-summary th,.compare-summary td{padding:12px 14px}
.compare-summary th:not(:first-child),.compare-summary td:not(:first-child){text-align:right}
.compare-summary th:first-child,.compare-summary td:first-child{width:165px}
.compare-summary td{font-variant-numeric:tabular-nums}
.compare-category-row{cursor:pointer}
.compare-category-row:hover td{background:var(--panel2)}
.compare-category-row.selected td{background:var(--panel2);color:var(--accent)}
.compare-category-row td:first-child::after{content:"  ?";color:var(--muted)}
.compare-task-details{margin-top:18px}

.compare-runtime-details{
  margin-top:16px;
  border:1px solid var(--border);
  border-radius:10px;
  overflow:hidden;
  background:var(--surface);
}
.compare-runtime-details>summary{
  padding:14px 16px;
  cursor:pointer;
  list-style:none;
  display:flex;
  align-items:center;
  justify-content:space-between;
  gap:12px;
  font-size:12px;
  font-weight:750;
  color:var(--text);
  background:var(--panel2);
  transition:background .15s,border-color .15s;
}
.compare-runtime-details>summary::-webkit-details-marker{display:none}
.compare-runtime-details>summary::after{
  content:"+";
  color:var(--accent);
  font-size:19px;
  font-weight:400;
  line-height:1;
}
.compare-runtime-details>summary:hover{
  background:var(--surface);
}
.compare-runtime-details[open]>summary{
  border-bottom:1px solid var(--border);
}
.compare-runtime-details[open]>summary::after{
  content:"›";
}
.compare-runtime-table-wrap{
  width:100%;
  max-width:100%;
  min-width:0;
  overflow-x:auto;
  overscroll-behavior-x:contain;
}
.compare-runtime-table-wrap>table{
  width:100%;
  min-width:760px;
  margin:0;
}
.compare-runtime-table-wrap>table th{
  position:sticky;
  top:0;
}
.compare-runtime-table-wrap>table th:first-child,
.compare-runtime-table-wrap>table td:first-child{
  position:sticky;
  left:0;
  z-index:1;
  background:var(--surface);
}
.compare-runtime-table-wrap>table th:first-child{
  z-index:2;
  background:var(--panel2);
}

.compare-task-details table{min-width:650px}
.compare-task-details th,.compare-task-details td{padding:10px 12px}
.compare-task-cell{display:flex;flex-direction:column;gap:3px;align-items:flex-end}
.compare-task-cell strong{font-size:12px}
.compare-task-cell span{font-size:10px;color:var(--muted)}
.compare-task-cell small{font-size:10px;color:var(--muted)}
.compare-task-id{font-family:monospace;font-size:11px;color:var(--muted)}
.compare-summary .compare-model-heading{font-size:12px;color:var(--text);
  text-transform:none;letter-spacing:0;font-weight:700}
.compare-summary .compare-run-heading{font-size:10px;color:var(--muted);
  text-transform:none;letter-spacing:0;font-weight:400;margin-top:3px}
@media(max-width:760px){
  .compare-run-list{grid-template-columns:1fr}
}

</style>
</head>
<body>
<div class="app-shell">
<aside class="sidebar">
  <div class="sidebar-brand">
    <div class="brand-icon">T</div>
    <div><strong>TrendScope</strong><small>LOCAL LLM LAB</small></div>
  </div>
  <div class="nav-label">OVERVIEW</div>
  <button class="nav-item active" data-page="dashboard"><span aria-hidden="true">&#9635;</span> Dashboard</button>
  <div class="nav-label">MODELS</div>
  <button class="nav-item" data-page="leaderboard"><span aria-hidden="true">&#9733;</span> Leaderboard</button>
  <button class="nav-item" data-page="compare"><span aria-hidden="true">&#8646;</span> Compare</button>
  <div class="nav-label">BENCHMARK</div>
  <button class="nav-item" data-page="tasks"><span aria-hidden="true">&#9776;</span> Task inspection</button>
  <button class="nav-item" data-page="analytics"><span aria-hidden="true">&#9636;</span> Analytics</button>
  <div class="sidebar-spacer"></div>
  <div class="nav-label">PREFERENCES</div>
  <button class="nav-item" data-page="settings"><span aria-hidden="true">&#9881;</span> Settings</button>
  <div class="sidebar-footer">TrendScope Benchmark v2.1</div>
</aside>
<main class="main-content">
<header>
  <div>
    <div class="eyebrow">TrendScope / Research</div>
    <h1>Local LLM Benchmark</h1>
    <div class="subtitle">Model performance, answer quality and execution reliability</div>
  </div>
  <div class="version">Benchmark v2.1</div>
</header>

<div class="page active" id="page-dashboard">
<section class="metrics" id="metrics"></section>


<div class="home-grid-cell home-benchmark-cell"><div id="home-benchmark-slot"></div></div>
<div class="home-grid-cell home-leaderboard-cell">
<div class="section-title home-section-title" id="home-leaderboard-heading">Top models</div>
<section class="panel home-leaderboard-panel">
  <div class="panel-head">
    <div class="panel-title">Leaderboard</div>
    <button class="home-text-link" data-go-page="leaderboard">Full leaderboard &#8594;</button>
  </div>
  <div style="overflow-x:auto">
    <table>
      <thead><tr><th>Model</th><th>Quality</th></tr></thead>
      <tbody id="home-leaderboard"></tbody>
    </table>
  </div>
  <div class="empty" id="home-no-data" hidden>No benchmark reports found yet.</div>
</section>
</div>
<div class="home-grid-cell home-comparison-cell">
<div class="section-title home-section-title" id="home-hero-heading">Model comparison</div>
<section class="home-hero" id="home-insights" aria-live="polite">
  <div class="home-hero-top">
    <span class="home-hero-label" id="home-hero-label">Best quality</span>
    <div class="home-hero-controls">
      <button type="button" id="home-hero-prev" aria-label="Previous comparison">&#8592;</button>
      <button type="button" id="home-hero-next" aria-label="Next comparison">&#8594;</button>
    </div>
  </div>
  <strong class="home-hero-model" id="home-hero-model">Waiting for benchmark data</strong>
  <span class="home-hero-value" id="home-hero-value">?</span>
  <small class="home-hero-note" id="home-hero-note">Benchmark comparison</small>
  <div class="home-hero-bottom">
    <div class="home-hero-dots" id="home-hero-dots"></div>
    <span class="home-hero-hint">Auto-rotates В· hover or focus to pause</span>
  </div>
  <div class="home-hero-progress"><span id="home-hero-progress-fill"></span></div>
</section>
</div>
<div class="home-grid-cell home-chart-cell">
<div class="section-title home-section-title" id="home-chart-heading">Performance trends</div>
<section class="panel home-chart-panel">
  <div class="panel-head home-chart-head">
    <div class="panel-title">Model performance</div>
    <div class="panel-note" id="home-chart-description">Average benchmark score by model</div>
  </div>
  <div class="home-chart-tabs" role="group" aria-label="Performance chart type">
    <button class="home-chart-tab active" type="button" data-chart-mode="efficiency">Efficiency</button>
    <button class="home-chart-tab" type="button" data-chart-mode="quality">Quality</button>
    <button class="home-chart-tab" type="button" data-chart-mode="speed">Speed</button>
    <button class="home-chart-tab" type="button" data-chart-mode="average-rank">Average Rank</button>
  </div>
  <div class="home-chart-wrap">
    <canvas id="home-chart" role="img" aria-label="Selected model performance chart"></canvas>
    <div class="home-chart-empty" id="home-chart-empty" hidden>No data available for this chart yet.</div>
  </div>
</section>
</div>
</div>

<div class="page" id="page-leaderboard">
<div class="section-title">Model performance</div>
<div class="layout">
  <section class="panel">
    <div class="panel-head">
      <div>
        <div class="panel-title">Leaderboard</div>
        <div class="panel-note">Click a model to inspect categories</div>
      </div>
      <label class="leaderboard-mode-control">Results
        <select id="leaderboard-mode">
          <option value="best" selected>Best run</option>
          <option value="median">Median runs</option>
        </select>
      </label>
    </div>
    <div style="overflow-x:auto">
      <table>
        <thead><tr>
          <th>#</th>
          <th data-sort="model" data-label="Model">Model</th>
          <th data-sort="quality" data-label="Quality">Quality</th>
          <th data-sort="speed" data-label="Tokens/sec">Tokens/sec</th>
          <th data-sort="completion" data-label="Completion">Completion</th>
          <th data-sort="coverage" data-label="Coverage">Coverage</th>
          <th data-sort="runs" data-label="Runs">Runs</th>
        </tr></thead>
        <tbody id="leaderboard"></tbody>
      </table>
    </div>
    <div class="empty" id="no-data" style="display:none">No score reports found. Score a benchmark run first.</div>
  </section>

  <section class="panel">
    <div class="panel-head">
      <div class="panel-title" id="category-title">Category breakdown</div>
      <div class="panel-note">Selected model</div>
    </div>
    <div id="categories"><div class="empty">Select a model to inspect its category scores.</div></div>
  </section>
</div>

</div>

<div class="page" id="page-runs">
<div class="section-title">Benchmark runs</div>
<section class="panel">
  <div class="panel-head">
    <div class="panel-title">Run history</div>
    <div class="panel-note" id="run-count"></div>
  </div>
  <div class="run-list" id="runs"></div>
</section>
</div>

<div class="page" id="page-tasks">
<div class="section-title">Run history / Task inspection</div>

<section class="panel" id="inspection-picker">
  <div class="panel-head">
    <div>
      <div class="panel-title">Select a benchmark run</div>
      <div class="panel-note">Choose a run to inspect its tasks and model responses.</div>
    </div>
    <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap"><div class="panel-note" id="inspection-picker-count"></div><button class="inspection-delete-button" id="inspection-rescore-all" type="button">Rescore all results</button></div>
  </div>
  <div class="inspection-run-list" id="inspection-run-list">
    <div class="empty">No benchmark runs available.</div>
  </div>
</section>

<section class="panel" id="inspection-selected" hidden>
  <div class="inspection-selected-header">
    <div>
      <button class="panel-title inspection-title-link" id="inspection-title" type="button" aria-label="Return to benchmark run selection">Selected model</button>
      <div class="inspection-file" id="inspection-file"></div>
    </div>
    <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="inspection-delete-button" id="inspection-rescore-selected" type="button">Rescore selected run</button><button class="inspection-delete-button" id="inspection-delete" type="button">Delete result</button></div>
  </div>

  <div class="inspection-overview-metrics" id="inspection-overview-metrics"></div>

  <details class="inspection-workspace" id="inspection-workspace">
    <summary>Inspect tasks and model responses</summary>
    <div class="inspection-grid">
      <div>
        <div class="detail-label">Task attempts</div>
        <div class="attempt-list" id="attempts">
          <div class="empty">Select a benchmark run.</div>
        </div>
      </div>
      <div id="attempt-details">
        <div class="empty">Select a task attempt to inspect its details.</div>
      </div>
    </div>
  </details>
</section>
</div>

<div class="page" id="page-compare">
  <div class="section-title">Model comparison</div>
  <section class="panel compare-panel">
    <div class="panel-head">
      <div>
        <div class="panel-title">Select benchmark runs</div>
        <div class="panel-note">Compare 2–4 individual reports, including different runs of the same model</div>
      </div>
    </div>
    <div class="compare-run-list" id="compare-run-list"></div>
    <div class="compare-selection-note" id="compare-selection-note"></div>
    <div class="compare-summary" id="compare-summary">
      <div class="empty">Select at least two reports to compare.</div>
    </div>
  </section>
</div>

<div class="page" id="page-analytics">
  <div class="section-title">Performance analytics</div>

  <section class="panel analytics-panel">
    <div class="analytics-controls">
      <label class="analytics-filter">
        <span>Model</span>
        <select id="analytics-model">
          <option value="all">All models</option>
        </select>
      </label>
      <label class="analytics-filter">
        <span>Time range</span>
        <select id="analytics-range">
          <option value="7">Last 7 days</option>
          <option value="30" selected>Last 30 days</option>
          <option value="90">Last 90 days</option>
          <option value="all">All time</option>
        </select>
      </label>
    </div>

    <div class="analytics-chart-head">
      <div>
        <div class="panel-title">Performance history</div>
        <div class="panel-note" id="analytics-chart-description">Average benchmark score over time</div>
      </div>
    </div>

    <div class="analytics-tabs" role="group" aria-label="Analytics metric">
      <button class="analytics-tab active" type="button" data-analytics-mode="quality">Quality</button>
      <button class="analytics-tab" type="button" data-analytics-mode="speed">Speed</button>
      <button class="analytics-tab" type="button" data-analytics-mode="efficiency">Efficiency</button>
      <button class="analytics-tab" type="button" data-analytics-mode="average-rank">Average Rank</button>
      <button class="analytics-tab" type="button" data-analytics-mode="scatter">Quality vs. Speed</button>
      <button class="analytics-tab" type="button" data-analytics-mode="history">Score History</button>
      <button class="analytics-tab" type="button" data-analytics-mode="latency">Latency</button>
      <button class="analytics-tab" type="button" data-analytics-mode="reliability">Reliability</button>
    </div>

    <div class="analytics-chart-wrap">
      <canvas id="analytics-chart" role="img" aria-label="Model performance history"></canvas>
      <div class="analytics-chart-tooltip" id="analytics-chart-tooltip" hidden></div>
      <div class="analytics-chart-empty" id="analytics-chart-empty" hidden>
        No data available for this selection.
      </div>
    </div>
  </section>


</div>

<div class="page" id="page-settings">
  <div class="section-title">Settings</div>
  <section class="panel placeholder-panel">
    <div class="placeholder-icon" aria-hidden="true">&#9670;</div>
    <div class="panel-title">Benchmark configuration</div>
    <p>Manage benchmark execution settings, model connection and evaluation configuration.</p>
    <div class="placeholder-note">Coming soon</div>
  </section>
</div>

<div class="footer">TrendScope Local LLM Benchmark В· Generated <span id="generated"></span></div>
</main>
</div>

<script>
const reports = __DATA__;
let selectedCompareIndices = [];
let selectedCompareCategory = null;

const $ = id => document.getElementById(id);
const esc = value => String(value ?? "").replace(/[&<>"']/g, c =>
  ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pct = value => value == null ? "—" : Number(value).toFixed(1) + "%";
const scoreClass = value => value == null ? "muted" : value >= 80 ? "good" : value >= 50 ? "mid" : "low";

function reportModelKey(report) {
  const executionType = report.execution_type || "local";
  const identity = [
    executionType,
    executionType === "hosted_agent" ? (report.agent || "Hosted agent") : "",
    report.model || "Unknown model"
  ];

  if (
    executionType === "hosted_agent" &&
    String(report.agent || "").toLowerCase() !== "antigravity"
  ) {
    identity.push(report.reasoning_effort || report.runtime_metadata?.thinking || "Unspecified");
  }

  return JSON.stringify(identity);
}

function reportModelLabel(report) {
  const model = report.model || "Unknown model";
  if (report.execution_type !== "hosted_agent") return model;

  const agent = String(report.agent || "Hosted agent");
  const normalizedAgent = agent.toLowerCase();

  if (normalizedAgent === "antigravity") {
    const antigravityNames = {
      "gemini-4-hydrogen-high": "Gemini 4 Hydrogen (High)",
      "gemini-4-hydrogen-xhigh": "Gemini 4 Hydrogen (XHigh)",
      "gemini-4-hydrogen-medium": "Gemini 4 Hydrogen (Medium)",
      "gemini-4-hydrogen-low": "Gemini 4 Hydrogen (Low)"
    };
    return `Antigravity | ${antigravityNames[model] || model}`;
  }

  const effort = report.reasoning_effort || report.runtime_metadata?.thinking || "Unspecified";
  return `${agent} | ${model} | ${effort}`;
}

// Cloud only: retain the newest result for each task ID.
// Results without task IDs remain separate records.
function latestCloudResults(sourceReports) {
  const orderedReports = sourceReports
    .map((report, index) => ({
      report,
      index,
      timestamp: analyticsReportTimestamp(report)
    }))
    .sort((a, b) => {
      if (a.timestamp != null && b.timestamp != null &&
          a.timestamp !== b.timestamp) {
        return b.timestamp - a.timestamp;
      }
      return a.index - b.index;
    });

  const byTask = new Map();
  const withoutTaskId = [];

  for (const entry of orderedReports) {
    for (const item of entry.report.results || []) {
      const taskId = item.task_id == null ? "" : String(item.task_id);

      if (!taskId) {
        withoutTaskId.push(item);
      } else if (!byTask.has(taskId)) {
        byTask.set(taskId, item);
      }
    }
  }

  return [...byTask.values(), ...withoutTaskId];
}

// Build one pooled report from the newest result for each Cloud task.
function combinedCloudReport(runs) {
  const results = latestCloudResults(runs);
  const scores = results
    .map(item => Number(item.evaluation?.score))
    .filter(value => Number.isFinite(value));
  const completed = results.filter(item => item.status === "success").length;
  const scored = scores.length;

  return {
    results,
    attempt_count: results.length,
    automatically_scored: scored,
    average_score: scored
      ? scores.reduce((sum, value) => sum + value, 0) / scored
      : null,
    response_completion_rate_percent: results.length
      ? 100 * completed / results.length
      : null,
    scoring_coverage_percent: results.length
      ? 100 * scored / results.length
      : null
  };
}

// Comparison entries preserve individual Local reports but combine Cloud
// reports sharing the same agent, model, and reasoning effort.
function buildComparisonEntries() {
  const entries = [];
  const cloudGroups = new Map();

  for (const report of reports) {
    if (report.execution_type !== "hosted_agent") {
      entries.push({
        report,
        label: reportModelLabel(report),
        dateLabel: compareRunLabel(report)
      });
      continue;
    }

    const key = reportModelKey(report);
    if (!cloudGroups.has(key)) cloudGroups.set(key, []);
    cloudGroups.get(key).push(report);
  }

  for (const groupReports of cloudGroups.values()) {
    const newestReport = [...groupReports].sort((a, b) =>
      (analyticsReportTimestamp(b) * -Infinity) -
      (analyticsReportTimestamp(a) * -Infinity)
    )[0];

    const results = latestCloudResults(groupReports);
    const scoredResults = results.filter(item =>
      item.evaluation?.score != null &&
      Number.isFinite(Number(item.evaluation.score))
    );
    const completed = results.filter(item => item.status === "success").length;
    const scores = scoredResults.map(item => Number(item.evaluation.score));

    const combinedReport = {
      ...newestReport,
      results,
      attempt_count: results.length,
      automatically_scored: scoredResults.length,
      average_score: scores.length
        ? scores.reduce((sum, value) => sum + value, 0) / scores.length
        : null,
      response_completion_rate_percent: results.length
        ? 100 * completed / results.length
        : null,
      scoring_coverage_percent: results.length
        ? 100 * scoredResults.length / results.length
        : null,
      _comparison_label: `Combined В· ${groupReports.length} runs`,
      _source_files: groupReports.filter(report => !report._is_audited).map(report => report._file).filter(Boolean),
      _is_combined_cloud: true,
      _is_audited: groupReports.every(report => report._is_audited)
    };

    entries.push({
      report: combinedReport,
      label: reportModelLabel(newestReport),
      dateLabel: combinedReport._comparison_label
    });
  }

  return entries;
}

const comparisonEntries = buildComparisonEntries();
selectedCompareIndices = comparisonEntries.length >= 2
  ? [0, 1]
  : comparisonEntries.map((_, index) => index);

function aggregate() {
  const groups = new Map();

  for (const report of reports) {
    const key = reportModelKey(report);
    const name = reportModelLabel(report);
    const isCloud = report.execution_type === "hosted_agent";

    if (!groups.has(key)) groups.set(key, {
      key,
      model: name,
      isCloud,
      scores: [],
      attempts: 0,
      completed: 0,
      scored: 0,
      runs: [],
      categories: {}
    });

    const group = groups.get(key);
    group.runs.push(report);

    // Preserve the existing Local aggregation path.
    if (!isCloud) {
      group.attempts += Number(report.attempt_count || 0);
      group.completed += Math.round(
        (Number(completionRate(report) || 0) *
          Number(report.attempt_count || 0)) / 100
      );
      group.scored += Number(report.automatically_scored || 0);

      for (const item of report.results || []) {
        const value = item.evaluation?.score;
        if (value == null || !Number.isFinite(Number(value))) continue;

        group.scores.push(Number(value));
        const category = item.category || "unknown";
        if (!group.categories[category]) group.categories[category] = [];
        group.categories[category].push(Number(value));
      }
    }
  }

  return [...groups.values()].map(group => {
    if (group.isCloud) {
      const results = latestCloudResults(group.runs);
      group.attempts = results.length;
      group.completed = results.filter(
        item => item.status === "success"
      ).length;
      group.scored = 0;
      group.scores = [];
      group.categories = {};

      for (const item of results) {
        const value = item.evaluation?.score;
        if (value == null || !Number.isFinite(Number(value))) continue;

        group.scored += 1;
        group.scores.push(Number(value));

        const category = item.category || "unknown";
        if (!group.categories[category]) group.categories[category] = [];
        group.categories[category].push(Number(value));
      }
    }

    return {
      ...group,
      quality: group.scores.length
        ? group.scores.reduce((a, b) => a + b, 0) / group.scores.length
        : null,
      completion: group.attempts
        ? 100 * group.completed / group.attempts
        : null,
      coverage: group.attempts
        ? 100 * group.scored / group.attempts
        : null
    };
  }).sort((a, b) => (b.quality * -1) - (a.quality * -1));
}

const models = aggregate();
let selected = models[0]?.model;
let leaderboardMode = "best";

function median(values) {
  const sorted = values.filter(Number.isFinite).sort((a,b)=>a-b);
  if (!sorted.length) return null;
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

function compareRunLabel(report) {
  if (report?._comparison_label) return report._comparison_label;
  const match = String(report.source_file || "").match(/run_(\d{8})_(\d{6})_/i);
  if (!match) return "Run date unavailable";
  const value = match[1] + match[2];
  const date = new Date(
    Number(value.slice(0,4)), Number(value.slice(4,6))-1,
    Number(value.slice(6,8)), Number(value.slice(8,10)),
    Number(value.slice(10,12)), Number(value.slice(12,14))
  );
  return Number.isNaN(date.getTime()) ? "Run date unavailable" : date.toLocaleString();
}

function compareValueTone(value, values, higherIsBetter = true) {
  if (value == null || !Number.isFinite(Number(value))) return "";
  const valid = values.filter(v => v != null && Number.isFinite(Number(v)));
  if (valid.length < 2) return "";
  const min = Math.min(...valid);
  const max = Math.max(...valid);
  if (min === max) return "";
  if (Number(value) === (higherIsBetter ? max : min)) return "compare-value-best";
  if (Number(value) === (higherIsBetter ? min : max)) return "compare-value-worst";
  return "";
}

function compareDisplayValue(value, decimals = 1, suffix = "") {
  if (value == null || !Number.isFinite(Number(value))) return "?";
  return `${Number(value).toFixed(decimals)}${suffix}`;
}

function reportMetric(report, key) {
  if (report[key] == null) return null;
  const value = Number(report[key]);
  return Number.isFinite(value) ? value : null;
}

function completionRate(report) {
  const value = report.response_completion_rate_percent ??
    report.completion_rate_percent;
  if (value == null) return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function runSpeed(report) {
  const speeds = (report.results || [])
    .map(item => Number(item.generation_tokens_per_second))
    .filter(value => Number.isFinite(value) && value > 0);
  return speeds.length
    ? speeds.reduce((a,b)=>a+b,0) / speeds.length
    : null;
}

function bestRunFor(model) {
  return model.runs.reduce((best, run) => {
    const score = reportMetric(run, "average_score");
    if (score == null) return best;
    return !best || score > Number(best.average_score) ? run : best;
  }, null);
}

function leaderboardMetrics(model) {
  if (model.isCloud) {
    const combined = combinedCloudReport(model.runs);
    return {
      quality: reportMetric(combined, "average_score"),
      speed: runSpeed(combined),
      completion: completionRate(combined),
      coverage: reportMetric(combined, "scoring_coverage_percent")
    };
  }

  if (leaderboardMode === "best") {
    const bestRun = bestRunFor(model);
    return bestRun ? {
      quality:reportMetric(bestRun, "average_score"),
      speed:runSpeed(bestRun),
      completion:completionRate(bestRun),
      coverage:reportMetric(bestRun, "scoring_coverage_percent")
    } : {quality:null, speed:null, completion:null, coverage:null};
  }

  return {
    quality:median(model.runs.map(run => reportMetric(run, "average_score"))),
    speed:median(model.runs.map(run => runSpeed(run)).filter(value => value != null)),
    completion:median(model.runs.map(run => completionRate(run))),
    coverage:median(model.runs.map(run => reportMetric(run, "scoring_coverage_percent")))
  };
}

function renderMetrics() {
  const attempts = reports.reduce((n,r)=>n+Number(r.attempt_count||0),0);
  const scored = reports.reduce((n,r)=>n+Number(r.automatically_scored||0),0);
  const qualityValues = reports.flatMap(r=>(r.results||[])
    .map(x=>x.evaluation?.score).filter(x=>x!=null).map(Number));
  const quality = qualityValues.length ? qualityValues.reduce((a,b)=>a+b,0)/qualityValues.length : null;
  const completionCount = reports.reduce((n,r)=>n+
    Math.round(Number(completionRate(r)||0)*Number(r.attempt_count||0)/100),0);
  const values = [
    ["Models tested",new Set(reports.map(r=>r.model)).size,"Distinct model names"],
    ["Benchmark runs",reports.length,"Scored result files"],
    ["Average quality",quality==null?"—":quality.toFixed(1), "Across scored attempts"],
    ["Scoring coverage",attempts?pct(100*scored/attempts):"—",`${scored} of ${attempts} attempts scored`]
  ];
  $("metrics").innerHTML = values.map(([label,value,note])=>`
    <div class="card metric"><div class="metric-label">${esc(label)}</div>
    <div class="metric-value">${esc(value)}</div><div class="metric-note">${esc(note)}</div></div>
  `).join("");
}

let leaderboardSortKey = "quality";
let leaderboardSortDirection = "desc";

function renderLeaderboard() {
  $("no-data").style.display = reports.length ? "none" : "block";

  const rows = models.map(model => ({
    ...model,
    ...leaderboardMetrics(model)
  }));

  rows.sort((a,b) => {
    const av = leaderboardSortKey === "runs" ? a.runs.length : a[leaderboardSortKey];
    const bv = leaderboardSortKey === "runs" ? b.runs.length : b[leaderboardSortKey];

    if (av == null && bv == null) return a.model.localeCompare(b.model);
    if (av == null) return 1;
    if (bv == null) return -1;

    const comparison = leaderboardSortKey === "model"
      ? String(av).localeCompare(String(bv), undefined, {sensitivity:"base"})
      : Number(av) - Number(bv);

    if (comparison === 0) return a.model.localeCompare(b.model);
    return leaderboardSortDirection === "asc" ? comparison : -comparison;
  });

  document.querySelectorAll("th[data-sort]").forEach(th => {
    const active = th.dataset.sort === leaderboardSortKey;
    th.textContent = th.dataset.label + (active
      ? (leaderboardSortDirection === "asc" ? " ?" : " ?")
      : "");
    th.setAttribute("aria-sort", active
      ? (leaderboardSortDirection === "asc" ? "ascending" : "descending")
      : "none");
  });

  $("leaderboard").innerHTML = rows.map((m,i)=>`
    <tr data-model="${esc(m.model)}" class="${m.model===selected?"active":""}">
      <td class="rank">${i+1}</td>
      <td><span class="model">${esc(m.model)}</span></td>
      <td class="score ${scoreClass(m.quality)}">${m.quality==null?"?":m.quality.toFixed(1)}</td>
      <td>${m.speed==null?"?":m.speed.toFixed(1)}</td>
      <td>${pct(m.completion)}</td>
      <td>${pct(m.coverage)}</td>
      <td>${m.runs.length}</td>
    </tr>`).join("");

  document.querySelectorAll("#leaderboard tr").forEach(row =>
    row.addEventListener("click",()=>{
      selected=row.dataset.model;
      renderLeaderboard();
      renderCategories();
    }));
}

$("leaderboard-mode").addEventListener("change", event => {
  leaderboardMode = event.target.value === "median" ? "median" : "best";
  renderLeaderboard();
  renderCategories();
});

document.querySelectorAll("th[data-sort]").forEach(th => {
  th.addEventListener("click", () => {
    const key = th.dataset.sort;
    if (leaderboardSortKey === key) {
      leaderboardSortDirection = leaderboardSortDirection === "asc" ? "desc" : "asc";
    } else {
      leaderboardSortKey = key;
      leaderboardSortDirection = key === "model" ? "asc" : "desc";
    }
    renderLeaderboard();
  });
});

function categoryAverages(report) {
  const categories = {};
  for (const item of report?.results || []) {
    const score = item.evaluation?.score;
    if (score == null || !Number.isFinite(Number(score))) continue;
    const name = item.category || "unknown";
    if (!categories[name]) categories[name] = [];
    categories[name].push(Number(score));
  }

  return Object.fromEntries(Object.entries(categories).map(([name,values]) => [
    name, values.reduce((a,b)=>a+b,0) / values.length
  ]));
}

function analyticsReportTimestamp(report) {
  const file = String(report?._file || "");
  const match = file.match(/(?:^|_)(\d{8})_(\d{6})(?:_|\.|$)/);
  if (!match) return null;

  const datePart = match[1];
  const timePart = match[2];

  const year = Number(datePart.slice(0, 4));
  const month = Number(datePart.slice(4, 6));
  const day = Number(datePart.slice(6, 8));
  const hour = Number(timePart.slice(0, 2));
  const minute = Number(timePart.slice(2, 4));
  const second = Number(timePart.slice(4, 6));

  const timestamp = Date.UTC(year, month - 1, day, hour, minute, second);
  const date = new Date(timestamp);

  if (
    date.getUTCFullYear() !== year ||
    date.getUTCMonth() !== month - 1 ||
    date.getUTCDate() !== day
  ) return null;

  return timestamp;
}

function analyticsFilteredReports() {
  const model = $("analytics-model").value;
  const range = $("analytics-range").value;
  const now = Date.now();
  const cutoff = range === "all"
    ? null
    : now - Number(range) * 24 * 60 * 60 * 1000;

  return reports.filter(report => {
    if (model !== "all" && reportModelKey(report) !== model) return false;

    const timestamp = analyticsReportTimestamp(report);
    if (timestamp == null) return false;
    return cutoff == null || timestamp >= cutoff;
  });
}

let analyticsMode = "quality";
let analyticsChartHitTargets = [];
let analyticsChartPinned = false;
let selectedAnalyticsCategory = "";

function analyticsMetricValue(report, mode) {
  if (mode === "quality") {
    if (report.average_score == null) return null;
    const value = Number(report.average_score);
    return Number.isFinite(value) ? value : null;
  }

  if (mode === "reliability") {
    return completionRate(report);
  }

  if (mode === "efficiency") {
    return runEfficiency(report);
  }

  const field = mode === "speed"
    ? "generation_tokens_per_second"
    : "latency_seconds";

  const values = (report.results || [])
    .map(item => Number(item[field]))
    .filter(value => Number.isFinite(value) && value > 0);

  return values.length
    ? values.reduce((sum, value) => sum + value, 0) / values.length
    : null;
}

function analyticsModelSummaries(filteredReports) {
  const groups = new Map();

  for (const report of filteredReports) {
    const key = reportModelKey(report);
    if (!groups.has(key)) groups.set(key, {
      label: reportModelLabel(report),
      isCloud: report.execution_type === "hosted_agent",
      runs: []
    });
    groups.get(key).runs.push(report);
  }

  const summaries = [...groups.values()].map(({label, isCloud, runs}) => {
    if (isCloud) {
      const combined = combinedCloudReport(runs);
      return {
        label,
        quality: analyticsMetricValue(combined, "quality"),
        speed: runSpeed(combined),
        efficiency: null,
        efficiencySource: "Unknown",
        latency: analyticsMetricValue(combined, "latency"),
        reliability: analyticsMetricValue(combined, "reliability"),
        categories: categoryAverages(combined)
      };
    }

    let quality, speed, efficiency, efficiencySource;
    let latency, reliability;

    if (leaderboardMode === "best") {
      const best = runs.reduce((current, run) => {
        const score = analyticsMetricValue(run, "quality");
        if (score == null) return current;
        return !current ||
          score > analyticsMetricValue(current, "quality")
          ? run : current;
      }, null);

      quality = best ? analyticsMetricValue(best, "quality") : null;
      speed = best ? runSpeed(best) : null;
      latency = best ? analyticsMetricValue(best, "latency") : null;
      reliability = best ? analyticsMetricValue(best, "reliability") : null;

      efficiency = best ? runEfficiency(best) : null;
      efficiencySource = best
        ? efficiencyMemorySource(best)
        : "Unknown";
    } else {
      quality = median(runs.map(run =>
        analyticsMetricValue(run, "quality")
      ).filter(value => value != null));

      speed = median(runs.map(run => runSpeed(run))
        .filter(value => value != null));
      latency = median(runs.map(run => analyticsMetricValue(run, "latency"))
        .filter(value => value != null));
      reliability = median(runs.map(run => analyticsMetricValue(run, "reliability"))
        .filter(value => value != null));

      efficiency = median(runs.map(run => runEfficiency(run))
        .filter(value => value != null));
      efficiencySource = combinedEfficiencyMemorySource(runs);
    }

    const categories = {};
    for (const run of runs) {
      for (const item of run.results || []) {
        const score = item.evaluation?.score;
        if (score == null || !Number.isFinite(Number(score))) continue;

        const category = item.category || "unknown";
        if (!categories[category]) categories[category] = [];
        categories[category].push(Number(score));
      }
    }

    return {
      label,
      quality,
      speed,
      efficiency,
      efficiencySource,
      latency,
      reliability,
      categories: Object.fromEntries(
        Object.entries(categories).map(([category, values]) => [
          category,
          values.reduce((a, b) => a + b, 0) / values.length
        ])
      )
    };
  });

  const assignRanks = (key, descending = true, target = key + "Rank") => {
    const sorted = summaries
      .filter(item => Number.isFinite(item[key]))
      .sort((a, b) => descending
        ? b[key] - a[key]
        : a[key] - b[key]);

    for (let i = 0; i < sorted.length;) {
      let j = i + 1;
      while (j < sorted.length && sorted[j][key] === sorted[i][key]) j++;

      const rank = (i + 1 + j) / 2;
      for (let k = i; k < j; k++) sorted[k][target] = rank;
      i = j;
    }
  };

  assignRanks("quality");
  assignRanks("speed");
  assignRanks("efficiency");
  assignRanks("latency", false);
  assignRanks("reliability");

  const categoryNames = [...new Set(
    summaries.flatMap(item => Object.keys(item.categories))
  )];

  for (const category of categoryNames) {
    const sorted = summaries
      .filter(item => Number.isFinite(item.categories[category]))
      .sort((a, b) => b.categories[category] - a.categories[category]);

    for (let i = 0; i < sorted.length;) {
      let j = i + 1;
      while (
        j < sorted.length &&
        sorted[j].categories[category] === sorted[i].categories[category]
      ) j++;

      const rank = (i + 1 + j) / 2;
      for (let k = i; k < j; k++) {
        if (!sorted[k].categoryRanks) sorted[k].categoryRanks = {};
        sorted[k].categoryRanks[category] = rank;
      }
      i = j;
    }
  }

  for (const item of summaries) {
    const ranks = [
      item.qualityRank,
      item.speedRank,
      item.efficiencyRank,
      item.latencyRank,
      item.reliabilityRank,
      ...Object.values(item.categoryRanks || {})
    ].filter(Number.isFinite);

    item.averageRank = ranks.length
      ? ranks.reduce((sum, rank) => sum + rank, 0) / ranks.length
      : null;
  }

  return summaries;
}

function drawAnalyticsChart(filteredReports) {
  const canvas = $("analytics-chart");
  const empty = $("analytics-chart-empty");
  const wrap = document.querySelector(".analytics-chart-wrap");
  if (!canvas || !wrap) return;

  const mode = analyticsMode;
  analyticsChartHitTargets = [];
  const tooltip = $("analytics-chart-tooltip");
  if (tooltip) tooltip.hidden = true;
  analyticsChartPinned = false;
  const summaries = analyticsModelSummaries(filteredReports);
  const colors = [
    "#8b9cff", "#49d6a0", "#f3c969", "#f07883",
    "#65c7e8", "#c69cff", "#e69a61", "#80c9b0"
  ];

  const categories = [...new Set(summaries.flatMap(item =>
    Object.keys(item.categories)
  ))].sort((a, b) => a.localeCompare(b));

  const historyMode = mode === "history";
  const categoryMode = mode.startsWith("category:");
  const selectedCategory = categoryMode ? mode.slice(9) : "";
  const scatterMode = mode === "scatter";
  const rankMode = mode === "average-rank";
  const barMode = categoryMode || [
    "quality", "speed", "efficiency", "average-rank"
  ].includes(mode);

  const historyGroups = new Map();
  for (const report of filteredReports) {
    const key = reportModelKey(report);
    if (!historyGroups.has(key)) historyGroups.set(key, {
      label: reportModelLabel(report),
      reports: []
    });
    historyGroups.get(key).reports.push(report);
  }

  const historySeries = [...historyGroups.values()].map(({label, reports:runs}) => ({
    label,
    points: runs
      .map(report => ({
        timestamp: analyticsReportTimestamp(report),
        value: analyticsMetricValue(report, "quality")
      }))
      .filter(point => point.timestamp != null && point.value != null)
      .sort((a, b) => a.timestamp - b.timestamp)
  })).filter(series => series.points.length);

  let data;
  if (categoryMode) {
    data = summaries.map(item => ({
      label: item.label,
      value: item.categories[selectedCategory]
    }))
      .filter(item => Number.isFinite(item.value))
      .sort((a, b) => b.value - a.value);
  } else if (scatterMode) {
    data = summaries.filter(item =>
      Number.isFinite(item.speed) && Number.isFinite(item.quality)
    );
  } else if (historyMode) {
    data = historySeries;
  } else if (barMode) {
    const key = rankMode ? "averageRank" : mode;
    data = summaries.map(item => ({
      label: item.label,
      value: item[key]
    })).filter(item => Number.isFinite(item.value))
      .sort((a, b) => rankMode
        ? a.value - b.value
        : b.value - a.value);
  } else {
    const grouped = new Map();

    for (const report of filteredReports) {
      const timestamp = analyticsReportTimestamp(report);
      const value = analyticsMetricValue(report, mode);
      if (timestamp == null || value == null) continue;

      const key = reportModelKey(report);
      if (!grouped.has(key)) grouped.set(key, {
        label: reportModelLabel(report),
        points: []
      });
      grouped.get(key).points.push({ timestamp, value });
    }

    data = [...grouped.values()].map(({label, points}) => ({
      label,
      points: points.sort((a, b) => a.timestamp - b.timestamp)
    })).filter(series => series.points.length);
  }

  const chartWidth = Math.max(
    280,
    Math.floor(canvas.getBoundingClientRect().width)
  );
  const legendColumns = Math.max(1, Math.floor((chartWidth - 16) / 190));
  const legendRows = Math.max(1, Math.ceil(data.length / legendColumns));

  let height = 340;
  if (scatterMode) height = Math.max(280, data.length * 30 + 75);
  else if (barMode) height = Math.max(220, data.length * 29 + 48);
  else if (historyMode || !barMode) {
    height = 340 + Math.max(0, legendRows - 1) * 18;
  }

  wrap.style.height = height + "px";
  canvas.style.height = height + "px";

  const rect = canvas.getBoundingClientRect();
  const width = Math.max(280, Math.floor(rect.width));
  const ratio = window.devicePixelRatio || 1;

  canvas.width = Math.floor(width * ratio);
  canvas.height = Math.floor(height * ratio);

  const ctx = canvas.getContext("2d");
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, width, height);

  const hasData = data.length > 0;

  if (!hasData) {
    empty.hidden = false;
    empty.style.display = "grid";
    return;
  }

  empty.hidden = true;
  empty.style.display = "none";

  const css = getComputedStyle(document.documentElement);
  const muted = css.getPropertyValue("--muted").trim() || "#8491a5";
  const border = css.getPropertyValue("--border").trim() || "#252e3d";

  ctx.font = "11px system-ui";
  ctx.textBaseline = "middle";
  ctx.fillStyle = muted;
  ctx.strokeStyle = border;

  if (scatterMode) {
    const left = 65, right = 22, top = 24, bottom = 48;
    const plotW = Math.max(80, width - left - right);
    const plotH = Math.max(100, height - top - bottom);

    const speeds = data.map(point => point.speed);
    const qualities = data.map(point => point.quality);

    let minX = Math.min(0, ...speeds);
    let maxX = Math.max(...speeds);
    let minY = Math.min(...qualities);
    let maxY = Math.max(...qualities);

    const padX = Math.max(1, (maxX - minX) * 0.12);
    const padY = Math.max(1, (maxY - minY) * 0.12);
    minX = Math.max(0, minX - padX);
    maxX += padX;
    minY = Math.max(0, minY - padY);
    maxY = Math.min(100, maxY + padY);

    if (maxX - minX < 0.001) maxX = minX + 1;
    if (maxY - minY < 0.001) {
      minY = Math.max(0, minY - 1);
      maxY = Math.min(100, maxY + 1);
    }

    for (let i = 0; i <= 4; i++) {
      const x = left + plotW * i / 4;
      const y = top + plotH * (1 - i / 4);

      ctx.beginPath();
      ctx.moveTo(x, top);
      ctx.lineTo(x, top + plotH);
      ctx.moveTo(left, y);
      ctx.lineTo(left + plotW, y);
      ctx.strokeStyle = border;
      ctx.stroke();

      ctx.fillStyle = muted;
      ctx.font = "9px system-ui";
      ctx.textAlign = "center";
      ctx.fillText((minX + (maxX - minX) * i / 4).toFixed(1),
        x, height - bottom + 16);

      ctx.textAlign = "right";
      ctx.fillText((minY + (maxY - minY) * i / 4).toFixed(1),
        left - 9, y);
    }

    data.forEach((point, i) => {
      const x = left + (point.speed - minX) / (maxX - minX) * plotW;
      const y = top + plotH -
        (point.quality - minY) / (maxY - minY) * plotH;

      ctx.beginPath();
      ctx.arc(x, y, 5, 0, Math.PI * 2);
      ctx.fillStyle = colors[i % colors.length];
      ctx.fill();

      ctx.strokeStyle = "#10151f";
      ctx.lineWidth = 1.5;
      ctx.stroke();

      analyticsChartHitTargets.push({
        x,
        y,
        text: `${point.label}\nQuality: ${point.quality.toFixed(2)}\nSpeed: ${point.speed.toFixed(2)} tokens/sec`
      });
    });

    ctx.fillStyle = muted;
    ctx.font = "10px system-ui";
    ctx.textAlign = "center";
    ctx.fillText("Generation speed (tokens/sec)",
      left + plotW / 2, height - 9);

    ctx.save();
    ctx.translate(13, top + plotH / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.fillText("Quality score", 0, 0);
    ctx.restore();
    return;
  }

  if (historyMode || !barMode) {
    const extraLegendHeight = Math.max(0, legendRows - 1) * 18;
    const left = 65, right = 22, top = 20;
    const bottom = 58 + extraLegendHeight;
    const plotW = Math.max(80, width - left - right);
    const plotH = Math.max(100, height - top - bottom);
    const allPoints = data.flatMap(series => series.points);

    let minX = Math.min(...allPoints.map(point => point.timestamp));
    let maxX = Math.max(...allPoints.map(point => point.timestamp));
    let minY = Math.min(...allPoints.map(point => point.value));
    let maxY = Math.max(...allPoints.map(point => point.value));

    if (maxX - minX < 1) {
      minX -= 12 * 60 * 60 * 1000;
      maxX += 12 * 60 * 60 * 1000;
    }

    const pad = Math.max((maxY - minY) * 0.12, Math.abs(maxY) * 0.02, 0.01);
    minY = Math.max(0, minY - pad);
    maxY += pad;
    if (maxY - minY < 0.001) maxY = minY + 1;

    for (let i = 0; i <= 4; i++) {
      const x = left + plotW * i / 4;
      const y = top + plotH * (1 - i / 4);

      ctx.beginPath();
      ctx.moveTo(x, top);
      ctx.lineTo(x, top + plotH);
      ctx.moveTo(left, y);
      ctx.lineTo(left + plotW, y);
      ctx.strokeStyle = border;
      ctx.stroke();

      ctx.fillStyle = muted;
      ctx.font = "9px system-ui";
      ctx.textAlign = "right";
      ctx.fillText((minY + (maxY - minY) * i / 4).toFixed(
        mode === "latency" ? 2 : 1
      ), left - 9, y);

      const date = new Date(minX + (maxX - minX) * i / 4);
      ctx.textAlign = "center";
      ctx.fillText(date.toLocaleDateString(undefined, {
        month: "short", day: "numeric"
      }), x, height - bottom + 15);
    }

    data.forEach((series, i) => {
      const points = series.points;
      ctx.beginPath();

      points.forEach((point, j) => {
        const x = left + (point.timestamp - minX) / (maxX - minX) * plotW;
        const y = top + plotH -
          (point.value - minY) / (maxY - minY) * plotH;
        if (j === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });

      ctx.strokeStyle = colors[i % colors.length];
      ctx.lineWidth = 2;
      ctx.stroke();

      points.forEach(point => {
        const x = left + (point.timestamp - minX) / (maxX - minX) * plotW;
        const y = top + plotH -
          (point.value - minY) / (maxY - minY) * plotH;
        ctx.beginPath();
        ctx.arc(x, y, 3, 0, Math.PI * 2);
        ctx.fillStyle = colors[i % colors.length];
        ctx.fill();

        analyticsChartHitTargets.push({
          x,
          y,
          text: `${series.label}\n${new Date(point.timestamp).toLocaleString()}\nValue: ${point.value.toFixed(2)}`
        });
      });
    });

    const legendY = height - 10;
    const legendColumnWidth = (width - 16) / legendColumns;
    data.forEach((series, i) => {
      const column = i % legendColumns;
      const row = Math.floor(i / legendColumns);
      const x = 8 + column * legendColumnWidth;
      const y = legendY - (legendRows - 1 - row) * 18;

      ctx.fillStyle = colors[i % colors.length];
      ctx.fillRect(x, y - 4, 7, 7);
      ctx.fillStyle = muted;
      ctx.textAlign = "left";
      ctx.font = "9px system-ui";
      ctx.fillText(series.label, x + 11, y,
        Math.max(40, legendColumnWidth - 15));
    });
    return;
  }

  const left = Math.min(225, Math.max(125, width * 0.32));
  const right = 70;
  const top = 12;
  const plotW = Math.max(80, width - left - right);
  const values = data.map(item => Number(item.value));
  let min = Math.min(0, ...values);
  let max = Math.max(...values);
  const pad = Math.max(0.1, (max - min) * 0.2, Math.abs(max) * 0.005);
  min = Math.max(0, min - pad);
  max += pad;
  if (max - min < 0.001) max = min + 1;

  for (let i = 0; i <= 4; i++) {
    const x = left + plotW * i / 4;
    ctx.beginPath();
    ctx.moveTo(x, top - 2);
    ctx.lineTo(x, height - 27);
    ctx.strokeStyle = border;
    ctx.stroke();

    ctx.textAlign = "center";
    ctx.fillStyle = muted;
    ctx.font = "9px system-ui";
    ctx.fillText((min + (max - min) * i / 4).toFixed(
      mode === "speed" || mode === "efficiency" || rankMode ? 2 : 1
    ), x, height - 12);
  }

  data.forEach((item, i) => {
    const y = top + i * 29 + 14.5;
    const value = Number(item.value);
    const barW = Math.max(2, (value - min) / (max - min) * plotW);

    ctx.textAlign = "left";
    ctx.font = "11px system-ui";
    ctx.fillStyle = muted;
    ctx.fillText(item.label, 8, y, Math.max(50, left - 18));

    ctx.fillStyle = colors[i % colors.length];
    if (ctx.roundRect) {
      ctx.beginPath();
      ctx.roundRect(left, y - 6, barW, 12, 5);
      ctx.fill();
    } else {
      ctx.fillRect(left, y - 6, barW, 12);
    }

    ctx.textAlign = "right";
    ctx.fillStyle = muted;
    ctx.fillText(value.toFixed(
      mode === "speed" || mode === "efficiency" || rankMode ? 2 : 1
    ), width - 8, y);
  });
}

function renderAnalytics() {
  const filteredReports = analyticsFilteredReports();
  const summaries = analyticsModelSummaries(filteredReports);
  const categoryNames = [...new Set(
    summaries.flatMap(item => Object.keys(item.categories))
  )].sort((a, b) => a.localeCompare(b));

  if (
    analyticsMode.startsWith("category:") &&
    !categoryNames.includes(analyticsMode.slice(9))
  ) {
    analyticsMode = "quality";
  }

  const tabs = document.querySelector(".analytics-tabs");
  if (!tabs) return;

  tabs.querySelectorAll("[data-analytics-generated]").forEach(button =>
    button.remove()
  );

  const categoryTabs = categoryNames.map(category => {
    const mode = "category:" + category;
    return '<button class="analytics-tab' +
      (analyticsMode === mode ? ' active' : '') +
      '" type="button" data-analytics-mode="' + esc(mode) +
      '" data-analytics-generated="true">' +
      esc(category) + '</button>';
  }).join("");

  tabs.insertAdjacentHTML("beforeend", categoryTabs);

  tabs.querySelectorAll("[data-analytics-mode]").forEach(button =>
    button.classList.toggle(
      "active",
      button.dataset.analyticsMode === analyticsMode
    )
  );

  drawAnalyticsChart(filteredReports);

  const selectedCategory = analyticsMode.startsWith("category:")
    ? analyticsMode.slice(9)
    : "";

  const labels = {
    quality: "Quality by model",
    speed: "Average generation speed by model",
    efficiency: "Equal-weight combination of passed-task rate and normalized generation speed (0–1)",
    "average-rank": "Average rank across quality, speed, efficiency, latency, reliability and benchmark categories (lower is better)",
    scatter: "Generation speed versus benchmark quality",
    history: "Benchmark scores plotted against actual run dates",
    latency: "Average response latency over time",
    reliability: "Completion rate over time"
  };

  const description = selectedCategory
    ? `${selectedCategory} scores by model`
    : labels[analyticsMode];

  $("analytics-chart-description").textContent =
    `${description} В· ${filteredReports.length} benchmark run${filteredReports.length === 1 ? "" : "s"}`;
}


function initAnalyticsChartInteractions() {
  const canvas = $("analytics-chart");
  const wrap = canvas?.parentElement;
  const tooltip = $("analytics-chart-tooltip");
  if (!canvas || !wrap || !tooltip || canvas.dataset.interactionsReady) return;

  canvas.dataset.interactionsReady = "true";

  function findTarget(event) {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    let nearest = null;
    let nearestDistance = 14 * 14;

    analyticsChartHitTargets.forEach(target => {
      const dx = target.x - x;
      const dy = target.y - y;
      const distance = dx * dx + dy * dy;
      if (distance <= nearestDistance) {
        nearest = target;
        nearestDistance = distance;
      }
    });

    return nearest;
  }

  function showTarget(target, event) {
    if (!target) {
      tooltip.hidden = true;
      return;
    }

    tooltip.textContent = target.text;
    tooltip.hidden = false;

    const wrapRect = wrap.getBoundingClientRect();
    const left = event.clientX - wrapRect.left + 12;
    const top = event.clientY - wrapRect.top + 12;

    tooltip.style.left = Math.max(
      8,
      Math.min(left, wrap.clientWidth - tooltip.offsetWidth - 8)
    ) + "px";
    tooltip.style.top = Math.max(
      8,
      Math.min(top, wrap.clientHeight - tooltip.offsetHeight - 8)
    ) + "px";
  }

  canvas.addEventListener("pointermove", event => {
    if (analyticsChartPinned) return;
    showTarget(findTarget(event), event);
  });

  canvas.addEventListener("pointerleave", () => {
    if (!analyticsChartPinned) tooltip.hidden = true;
  });

  canvas.addEventListener("click", event => {
    const target = findTarget(event);
    if (target) {
      analyticsChartPinned = !analyticsChartPinned;
      if (analyticsChartPinned) showTarget(target, event);
      else tooltip.hidden = true;
    } else {
      analyticsChartPinned = false;
      tooltip.hidden = true;
    }
  });
}

function initAnalytics() {
  const select = $("analytics-model");
  const modelOptions = [...models].sort((a, b) =>
    a.model.localeCompare(b.model)
  );

  select.innerHTML = '<option value="all">All models</option>' +
    modelOptions.map(item =>
      `<option value="${esc(item.key)}">${esc(item.model)}</option>`
    ).join("");

  initAnalyticsChartInteractions();
  select.addEventListener("change", renderAnalytics);
  $("analytics-range").addEventListener("change", renderAnalytics);
  const tabs = document.querySelector(".analytics-tabs");
  tabs.addEventListener("click", event => {
    const button = event.target.closest("[data-analytics-mode]");
    if (!button || !tabs.contains(button)) return;

    analyticsMode = button.dataset.analyticsMode;
    renderAnalytics();
  });

  window.addEventListener("resize", renderAnalytics);
  renderAnalytics();
}

function renderCategories() {
  const model = models.find(m=>m.model===selected);
  $("category-title").textContent = selected
    ? `${selected} ? Categories (${leaderboardMode === "best" ? "Best run" : "Median runs"})`
    : "Category breakdown";

  if (!model) {
    $("categories").innerHTML='<div class="empty">No model selected.</div>';
    return;
  }

  let categoryValues = {};

  if (leaderboardMode === "best") {
    const bestRun = bestRunFor(model);
    categoryValues = categoryAverages(bestRun);
  } else {
    const perRun = model.runs.map(categoryAverages);
    const names = [...new Set(perRun.flatMap(run => Object.keys(run)))];

    for (const name of names) {
      const values = perRun
        .map(run => run[name])
        .filter(value => value != null && Number.isFinite(value));
      const value = median(values);
      if (value != null) categoryValues[name] = value;
    }
  }

  const entries = Object.entries(categoryValues)
    .sort((a,b)=>a[0].localeCompare(b[0]));

  if (!entries.length) {
    $("categories").innerHTML='<div class="empty">No scored categories.</div>';
    return;
  }

  $("categories").innerHTML = entries.map(([name,avg])=>`
    <div class="bar-row"><div class="bar-label">${esc(name)}</div>
      <div class="track"><div class="fill" style="width:${Math.max(0,Math.min(100,avg))}%"></div></div>
      <div class="bar-value">${avg.toFixed(1)}</div></div>
  `).join("");
}

function runEfficiency(report) {
  const results = report.results || [];
  const attemptCount = Number(report.attempt_count || results.length);

  if (!results.length || !Number.isFinite(attemptCount) || attemptCount <= 0) {
    return null;
  }

  const passedCount = results.filter(
    item => item.evaluation?.status === "passed"
  ).length;
  const passRate = Math.max(0, Math.min(1, passedCount / attemptCount));

  const speeds = results
    .filter(item => item.status === "success")
    .map(item => Number(item.generation_tokens_per_second))
    .filter(speed => Number.isFinite(speed) && speed > 0);

  if (!speeds.length) return null;

  const averageSpeed = speeds.reduce((sum, speed) => sum + speed, 0) / speeds.length;
  const speedFactor = averageSpeed / (averageSpeed + 20);

  return Math.sqrt(passRate * speedFactor);
}

function efficiencyMemorySource(report) {
  return runEfficiency(report) == null ? "Unknown" : "Quality × speed";
}

function combinedEfficiencyMemorySource(runs) {
  return runs.some(run => runEfficiency(run) != null)
    ? "Quality × speed"
    : "Unknown";
}

function homeStats(model) {
  if (model.isCloud) {
    const combined = combinedCloudReport(model.runs);
    return {
      speed: runSpeed(combined),
      latency: analyticsMetricValue(combined, "latency"),
      reliability: analyticsMetricValue(combined, "reliability"),
      efficiency: null,
      efficiencySource: "Unknown"
    };
  }

  if (leaderboardMode === "best") {
    const run = bestRunFor(model);
    return {
      speed: run ? runSpeed(run) : null,
      latency: run ? analyticsMetricValue(run, "latency") : null,
      reliability: run ? analyticsMetricValue(run, "reliability") : null,
      efficiency: run ? runEfficiency(run) : null,
      efficiencySource: run
        ? efficiencyMemorySource(run)
        : "Unknown"
    };
  }

  return {
    speed: median(model.runs.map(run => runSpeed(run)).filter(value => value != null)),
    latency: median(model.runs.map(run => analyticsMetricValue(run, "latency")).filter(value => value != null)),
    reliability: median(model.runs.map(run => analyticsMetricValue(run, "reliability")).filter(value => value != null)),
    efficiency: median(model.runs.map(run => runEfficiency(run)).filter(value => value != null)),
    efficiencySource: combinedEfficiencyMemorySource(model.runs)
  };
}

function homeCategoryStats(model) {
  if (model.isCloud) {
    return categoryAverages(combinedCloudReport(model.runs));
  }

  if (leaderboardMode === "best") {
    return categoryAverages(bestRunFor(model));
  }

  const perRun = model.runs.map(categoryAverages);
  const names = [...new Set(perRun.flatMap(run => Object.keys(run)))];
  const result = {};

  for (const name of names) {
    const values = perRun
      .map(run => run[name])
      .filter(value => value != null && Number.isFinite(value));
    const value = median(values);
    if (value != null) result[name] = value;
  }

  return result;
}

function homeAverageRankData() {
  const entries = models.map(model => {
    const stats = homeStats(model);
    return {
      label: model.model,
      quality: leaderboardMetrics(model).quality,
      speed: stats.speed,
      efficiency: stats.efficiency,
      latency: stats.latency,
      reliability: stats.reliability,
      categories: homeCategoryStats(model)
    };
  });

  const assignRanks = (key, descending = true, target = key + "Rank") => {
    const sorted = entries
      .filter(item => Number.isFinite(item[key]))
      .sort((a, b) => descending
        ? b[key] - a[key]
        : a[key] - b[key]);

    for (let i = 0; i < sorted.length;) {
      let j = i + 1;
      while (j < sorted.length && sorted[j][key] === sorted[i][key]) j++;

      const rank = (i + 1 + j) / 2;
      for (let k = i; k < j; k++) sorted[k][target] = rank;
      i = j;
    }
  };

  assignRanks("quality");
  assignRanks("speed");
  assignRanks("efficiency");
  assignRanks("latency", false);
  assignRanks("reliability");

  const categoryNames = [...new Set(
    entries.flatMap(item => Object.keys(item.categories))
  )];

  for (const category of categoryNames) {
    const sorted = entries
      .filter(item => Number.isFinite(item.categories[category]))
      .sort((a, b) => b.categories[category] - a.categories[category]);

    for (let i = 0; i < sorted.length;) {
      let j = i + 1;
      while (
        j < sorted.length &&
        sorted[j].categories[category] === sorted[i].categories[category]
      ) j++;

      const rank = (i + 1 + j) / 2;
      for (let k = i; k < j; k++) {
        if (!sorted[k].categoryRanks) sorted[k].categoryRanks = {};
        sorted[k].categoryRanks[category] = rank;
      }
      i = j;
    }
  }

  return entries.map(item => {
    const ranks = [
      item.qualityRank,
      item.speedRank,
      item.efficiencyRank,
      item.latencyRank,
      item.reliabilityRank,
      ...Object.values(item.categoryRanks || {})
    ].filter(Number.isFinite);

    return {
      label: item.label,
      value: ranks.length
        ? ranks.reduce((sum, rank) => sum + rank, 0) / ranks.length
        : null
    };
  }).filter(item => Number.isFinite(item.value))
    .sort((a, b) => a.value - b.value);
}

function renderHomeLeaderboard() {
  $("home-no-data").hidden = reports.length > 0;

  const bestModels = models.map(model => {
    const bestRun = model.isCloud ? null : bestRunFor(model);
    const quality = model.isCloud
      ? leaderboardMetrics(model).quality
      : bestRun ? reportMetric(bestRun, "average_score") : null;
    return { model:model.model, quality };
  }).filter(model => model.quality != null)
    .sort((a,b)=>b.quality-a.quality);

  $("home-leaderboard").innerHTML = bestModels.slice(0,5).map(m=>`
    <tr>
      <td><span class="model" title="${esc(m.model)}">${esc(m.model)}</span></td>
      <td class="score ${scoreClass(m.quality)}">${m.quality.toFixed(1)}</td>
    </tr>
  `).join("");
}



let homeHeroSlides = [];
let homeHeroIndex = 0;
let homeHeroTimer = null;
let homeHeroPaused = false;
let homeHeroBound = false;
let homeChartMode = "efficiency";

function renderHomeInsights() {
  const averageRanked = homeAverageRankData().map(item => ({
    model: item.label,
    value: item.value
  }));

  const definitions = [
    {key:"quality",label:leaderboardMode==="best"?"Best quality":"Median quality",unit:"score",digits:1},
    {key:"speed",label:"Fastest model",unit:"tokens/sec",digits:2},
    {key:"efficiency",label:"Most efficient",unit:"score (0–1)",digits:3},
    {key:"average-rank",label:"Best Average Rank",unit:"avg rank",digits:2}
  ];

  homeHeroSlides = definitions.map(def => {
    const isAverageRank = def.key==="average-rank";
    const ranked = isAverageRank ? averageRanked : models.map(model => ({
      model:model.model,
      value:def.key==="quality" ? leaderboardMetrics(model).quality : homeStats(model)[def.key],
      source:def.key==="efficiency" ? homeStats(model).efficiencySource : null
    })).filter(x=>x.value!=null && Number.isFinite(Number(x.value)))
      .sort((a,b)=>b.value-a.value);

    const winner = ranked[0];
    const runnerUp = ranked[1];
    let note = "No benchmark data available for this metric";
    if (winner && runnerUp) {
      const difference = isAverageRank
        ? runnerUp.value-winner.value
        : winner.value-runnerUp.value;
      note = `${difference.toFixed(def.digits)} ${def.unit} ahead of ${runnerUp.model}`;
    } else if (winner) {
      note = "Only one model has data for this metric";
    }

    return {
      label:def.label,
      model:winner?.model || "No data available",
      value:winner
        ? `${winner.value.toFixed(def.digits)} ${def.unit}${winner.source ? ` В· ${winner.source}` : ""}`
        : "?",
      note
    };
  });

  homeHeroIndex = homeHeroIndex % Math.max(1,homeHeroSlides.length);
  showHomeHero(homeHeroIndex);

  const hero = $("home-insights");
  if (!homeHeroBound && hero) {
    hero.addEventListener("mouseenter",()=>{homeHeroPaused=true;updateHomeHeroPause();});
    hero.addEventListener("mouseleave",()=>{homeHeroPaused=false;updateHomeHeroPause();});
    hero.addEventListener("focusin",()=>{homeHeroPaused=true;updateHomeHeroPause();});
    hero.addEventListener("focusout",()=>{
      if(!hero.contains(document.activeElement)){
        homeHeroPaused=false;
        updateHomeHeroPause();
      }
    });
    $("home-hero-prev").addEventListener("click",()=>showHomeHero(homeHeroIndex-1));
    $("home-hero-next").addEventListener("click",()=>showHomeHero(homeHeroIndex+1));
    document.addEventListener("visibilitychange",updateHomeHeroPause);
    homeHeroBound = true;
  }

  if (!homeHeroTimer) {
    homeHeroTimer = setInterval(()=>{
      if (!homeHeroPaused && !document.hidden && homeHeroSlides.length>1) {
        showHomeHero(homeHeroIndex+1);
      }
    },6500);
  }
}

function updateHomeHeroPause() {
  const hero=$("home-insights");
  if(hero) hero.classList.toggle("paused",homeHeroPaused||document.hidden);
}

function showHomeHero(index) {
  if (!homeHeroSlides.length) return;
  homeHeroIndex = (index + homeHeroSlides.length) % homeHeroSlides.length;
  const slide = homeHeroSlides[homeHeroIndex];
  $("home-hero-label").textContent = slide.label;
  $("home-hero-model").textContent = slide.model;
  $("home-hero-model").title = slide.model;
  $("home-hero-value").textContent = slide.value;
  $("home-hero-note").textContent = slide.note;

  const progress=$("home-hero-progress-fill");
  if(progress){
    progress.classList.remove("running");
    void progress.offsetWidth;
    progress.classList.add("running");
  }
  updateHomeHeroPause();

  $("home-hero-dots").innerHTML = homeHeroSlides.map((_,i)=>`
    <button type="button" data-home-slide="${i}" class="${i===homeHeroIndex?"active":""}"
      aria-label="Show ${esc(homeHeroSlides[i].label)}" aria-current="${i===homeHeroIndex?"true":"false"}"></button>
  `).join("");
  $("home-hero-dots").querySelectorAll("[data-home-slide]").forEach(button=>{
    button.addEventListener("click",()=>showHomeHero(Number(button.dataset.homeSlide)));
  });
}

function homeDate(report) {
  const match = String(report._file || "").match(/(\d{8})_(\d{6})/);
  if (!match) return null;
  const d=match[1], t=match[2];
  const date=new Date(+d.slice(0,4),+d.slice(4,6)-1,+d.slice(6,8),+t.slice(0,2),+t.slice(2,4),+t.slice(4,6));
  return Number.isNaN(date.getTime()) ? null : date;
}

function homeChartData(mode) {
  if (mode==="quality") {
    return models.map(m=>({
      label:m.model,
      value:leaderboardMetrics(m).quality
    })).filter(x=>x.value!=null&&Number.isFinite(x.value))
      .sort((a,b)=>b.value-a.value);
  }

  if (mode==="category") {
    const categories=[...new Set(models.flatMap(m=>
      Object.keys(m.categories||{})))].sort((a,b)=>a.localeCompare(b));

    const series=models.map(m=>({
      label:m.model,
      values:categories.map(category=>{
        const values=m.categories?.[category];
        if(!Array.isArray(values)||!values.length)return null;
        const numbers=values.map(Number).filter(Number.isFinite);
        return numbers.length
          ? numbers.reduce((a,b)=>a+b,0)/numbers.length
          : null;
      })
    })).filter(s=>s.values.some(v=>v!=null));

    return {categories,series};
  }

  if (mode==="speed" || mode==="efficiency") {
    return models.map(m=>({label:m.model,value:homeStats(m)[mode]}))
      .filter(x=>x.value!=null&&Number.isFinite(x.value))
      .sort((a,b)=>b.value-a.value);
  }

  if (mode==="average-rank") {
    return homeAverageRankData();
  }

  if (mode==="scatter") {
    return models.map(m=>({
      label:m.model,
      speed:homeStats(m).speed,
      quality:leaderboardMetrics(m).quality
    })).filter(x=>x.speed!=null&&Number.isFinite(x.speed)&&
      Number.isFinite(x.quality));
  }

  if (mode==="history") {
    return models.map(m=>({
      label:m.model,
      points:(m.runs||[]).map(r=>({
        date:homeDate(r),
        value:r.average_score==null?null:Number(r.average_score)
      })).filter(p=>p.date&&Number.isFinite(p.value))
        .sort((a,b)=>a.date-b.date)
    })).filter(s=>s.points.length);
  }

  return [];
}

function drawHomeChart() {
  const canvas=$("home-chart");
  if(!canvas)return;

  const mode=homeChartMode;
  const data=homeChartData(mode);

  const descriptions={
    quality:leaderboardMode==="best"?"Best run score by model":"Median run score by model",
    category:"Category score comparison across models",
    speed:"Average generation tokens per second",
    efficiency:"Equal-weight combination of passed-task rate and normalized generation speed (0–1)",
    "average-rank":"Average rank across quality, speed, efficiency, latency, reliability and benchmark categories (lower is better)",
    scatter:"Generation speed versus benchmark quality",
    history:"Benchmark scores plotted against actual run dates"
  };
  $("home-chart-description").textContent=descriptions[mode]||"";

  const wrap=document.querySelector(".home-chart-wrap");
  const categoryCount=mode==="category"?data.categories.length:0;
  const scatterCount=mode==="scatter"?data.length:0;
  const historyMode=mode==="history";

  const rowHeight=mode==="category"?48:29;
  let height=190;

  if(mode==="category")height=Math.max(220,categoryCount*rowHeight+75);
  else if(mode==="scatter")height=Math.max(280,scatterCount*30+75);
  else if(historyMode)height=310;
  else height=Math.max(190,data.length*rowHeight+48);

  wrap.style.height=height+"px";
  canvas.style.height=height+"px";

  const rect=canvas.getBoundingClientRect();
  const width=Math.max(280,Math.floor(rect.width));
  const ratio=window.devicePixelRatio||1;

  canvas.width=Math.floor(width*ratio);
  canvas.height=Math.floor(height*ratio);

  const ctx=canvas.getContext("2d");
  ctx.setTransform(ratio,0,0,ratio,0,0);
  ctx.clearRect(0,0,width,height);

  const empty=$("home-chart-empty");
  const hasData=mode==="category"
    ? data.categories.length>0&&data.series.length>0
    : data.length>0;

  if(!hasData){
    empty.hidden=false;
    return;
  }
  empty.hidden=true;

  const css=getComputedStyle(document.documentElement);
  const muted=css.getPropertyValue("--muted").trim()||"#8491a5";
  const border=css.getPropertyValue("--border").trim()||"#252e3d";
  const colors=["#8b9cff","#49d6a0","#f3c969","#f07883",
    "#65c7e8","#c69cff","#e69a61","#80c9b0"];

  ctx.font="11px system-ui";
  ctx.textBaseline="middle";
  ctx.fillStyle=muted;
  ctx.strokeStyle=border;

  // Category comparison: grouped bars, one color per model.
  if(mode==="category"){
    const left=Math.min(180,Math.max(105,width*.25));
    const right=55;
    const plotW=Math.max(80,width-left-right);
    const legendY=height-14;
    const groupH=rowHeight-8;
    const modelCount=data.series.length;
    const barH=Math.max(2,Math.min(8,(groupH-5)/modelCount));

    data.categories.forEach((category,ci)=>{
      const center=12+ci*rowHeight+rowHeight/2;

      ctx.textAlign="left";
      ctx.fillStyle=muted;
      ctx.font="11px system-ui";
      ctx.fillText(category,8,center,Math.max(50,left-16));

      data.series.forEach((series,si)=>{
        const value=series.values[ci];
        if(value==null)return;

        const y=center-(modelCount*barH+(modelCount-1)*2)/2+
          si*(barH+2);
        const barW=Math.max(1,Math.max(0,value)/100*plotW);

        ctx.fillStyle=colors[si%colors.length];
        ctx.fillRect(left,y,barW,barH);
      });
    });

    const legendWidth=(width-16)/Math.max(1,modelCount);
    data.series.forEach((series,i)=>{
      const x=8+i*legendWidth;
      ctx.fillStyle=colors[i%colors.length];
      ctx.fillRect(x,legendY-4,7,7);
      ctx.fillStyle=muted;
      ctx.font="9px system-ui";
      ctx.textAlign="left";
      ctx.fillText(series.label,x+11,legendY,Math.max(20,legendWidth-13));
    });
    return;
  }

  // True 2D scatter: speed on X, quality on Y.
  if(mode==="scatter"){
    const left=65,right=22,top=24,bottom=48;
    const plotW=Math.max(80,width-left-right);
    const plotH=Math.max(100,height-top-bottom);

    const speeds=data.map(p=>p.speed);
    const qualities=data.map(p=>p.quality);

    let minX=Math.min(0,...speeds);
    let maxX=Math.max(...speeds);
    let minY=Math.min(...qualities);
    let maxY=Math.max(...qualities);

    const padX=Math.max(1,(maxX-minX)*.12);
    const padY=Math.max(1,(maxY-minY)*.12);
    minX=Math.max(0,minX-padX);
    maxX+=padX;
    minY=Math.max(0,minY-padY);
    maxY=Math.min(100,maxY+padY);

    if(maxX-minX<.001)maxX=minX+1;
    if(maxY-minY<.001){
      minY=Math.max(0,minY-1);
      maxY=Math.min(100,maxY+1);
    }

    ctx.font="9px system-ui";

    for(let i=0;i<=4;i++){
      const x=left+plotW*i/4;
      const y=top+plotH*(1-i/4);

      ctx.beginPath();
      ctx.moveTo(x,top);
      ctx.lineTo(x,top+plotH);
      ctx.moveTo(left,y);
      ctx.lineTo(left+plotW,y);
      ctx.strokeStyle=border;
      ctx.lineWidth=1;
      ctx.stroke();

      ctx.fillStyle=muted;
      ctx.textAlign="center";
      ctx.fillText((minX+(maxX-minX)*i/4).toFixed(1),x,height-bottom+16);

      ctx.textAlign="right";
      ctx.fillText((minY+(maxY-minY)*i/4).toFixed(1),left-9,y);
    }

    data.forEach((point,i)=>{
      const x=left+(point.speed-minX)/(maxX-minX)*plotW;
      const y=top+plotH-(point.quality-minY)/(maxY-minY)*plotH;

      ctx.beginPath();
      ctx.arc(x,y,5,0,Math.PI*2);
      ctx.fillStyle=colors[i%colors.length];
      ctx.fill();

      ctx.strokeStyle="#10151f";
      ctx.lineWidth=1.5;
      ctx.stroke();

      ctx.fillStyle=muted;
      ctx.font="10px system-ui";
      ctx.textAlign=x>width-115?"right":"left";
      ctx.fillText(point.label,x+(x>width-115?-9:9),y-9,110);
    });

    ctx.fillStyle=muted;
    ctx.font="10px system-ui";
    ctx.textAlign="center";
    ctx.fillText("Generation speed (tokens/sec)",left+plotW/2,height-9);

    ctx.save();
    ctx.translate(13,top+plotH/2);
    ctx.rotate(-Math.PI/2);
    ctx.fillText("Quality score",0,0);
    ctx.restore();
    return;
  }

  // Score history: position points using their actual timestamps.
  if(historyMode){
    const left=65,right=22,top=20,bottom=58;
    const plotW=Math.max(80,width-left-right);
    const plotH=Math.max(100,height-top-bottom);

    const allPoints=data.flatMap(s=>s.points);
    let minDate=Math.min(...allPoints.map(p=>p.date.getTime()));
    let maxDate=Math.max(...allPoints.map(p=>p.date.getTime()));
    let minValue=Math.min(...allPoints.map(p=>p.value));
    let maxValue=Math.max(...allPoints.map(p=>p.value));

    if(maxDate-minDate<1){
      minDate-=12*60*60*1000;
      maxDate+=12*60*60*1000;
    }

    const pad=Math.max(1,(maxValue-minValue)*.12);
    minValue=Math.max(0,minValue-pad);
    maxValue=Math.min(100,maxValue+pad);
    if(maxValue-minValue<.001){
      minValue=Math.max(0,minValue-1);
      maxValue=Math.min(100,maxValue+1);
    }

    ctx.font="9px system-ui";

    for(let i=0;i<=4;i++){
      const x=left+plotW*i/4;
      const y=top+plotH*(1-i/4);

      ctx.beginPath();
      ctx.moveTo(x,top);
      ctx.lineTo(x,top+plotH);
      ctx.moveTo(left,y);
      ctx.lineTo(left+plotW,y);
      ctx.strokeStyle=border;
      ctx.lineWidth=1;
      ctx.stroke();

      ctx.fillStyle=muted;
      ctx.textAlign="right";
      ctx.fillText((minValue+(maxValue-minValue)*i/4).toFixed(1),left-9,y);

      const date=new Date(minDate+(maxDate-minDate)*i/4);
      ctx.textAlign="center";
      ctx.fillText(date.toLocaleDateString(undefined,{
        month:"short",day:"numeric"
      }),x,height-bottom+15);
    }

    data.forEach((series,i)=>{
      const points=series.points;
      ctx.beginPath();

      points.forEach((point,j)=>{
        const x=left+(point.date.getTime()-minDate)/(maxDate-minDate)*plotW;
        const y=top+plotH-(point.value-minValue)/(maxValue-minValue)*plotH;
        if(j===0)ctx.moveTo(x,y);
        else ctx.lineTo(x,y);
      });

      ctx.strokeStyle=colors[i%colors.length];
      ctx.lineWidth=2;
      ctx.stroke();

      points.forEach(point=>{
        const x=left+(point.date.getTime()-minDate)/(maxDate-minDate)*plotW;
        const y=top+plotH-(point.value-minValue)/(maxValue-minValue)*plotH;
        ctx.beginPath();
        ctx.arc(x,y,3,0,Math.PI*2);
        ctx.fillStyle=colors[i%colors.length];
        ctx.fill();
      });
    });

    const legendY=height-10;
    const legendWidth=(width-16)/Math.max(1,data.length);
    data.forEach((series,i)=>{
      const x=8+i*legendWidth;
      ctx.fillStyle=colors[i%colors.length];
      ctx.fillRect(x,legendY-4,7,7);
      ctx.fillStyle=muted;
      ctx.textAlign="left";
      ctx.font="9px system-ui";
      ctx.fillText(series.label,x+11,legendY,Math.max(20,legendWidth-13));
    });
    return;
  }

  // Standard single-series quality, speed, efficiency and average-rank bars.
  const left=Math.min(225,Math.max(125,width*.32));
  const right=70;
  const top=12;
  const plotW=Math.max(80,width-left-right);
  const valueDigits=(mode==="speed"||mode==="efficiency"||mode==="average-rank")?2:1;

  const values=data.map(x=>Number(x.value));
  let min=Math.min(...values);
  let max=Math.max(...values);
  const spread=max-min;
  const pad=Math.max((mode==="speed"||mode==="efficiency"||mode==="average-rank")?.1:.5,spread*.2,Math.abs(max)*.005);

  min=Math.max(0,min-pad);
  max+=pad;
  if(max-min<.001)max=min+1;

  for(let i=0;i<=4;i++){
    const x=left+plotW*i/4;
    ctx.beginPath();
    ctx.moveTo(x,top-2);
    ctx.lineTo(x,height-27);
    ctx.strokeStyle=border;
    ctx.lineWidth=1;
    ctx.stroke();

    ctx.textAlign="center";
    ctx.fillStyle=muted;
    ctx.font="9px system-ui";
    ctx.fillText((min+(max-min)*i/4).toFixed(valueDigits),x,height-12);
  }

  data.forEach((item,i)=>{
    const y=top+i*rowHeight+rowHeight/2;
    const value=Number(item.value);
    const barW=Math.max(2,(value-min)/(max-min)*plotW);

    ctx.textAlign="left";
    ctx.font="11px system-ui";
    ctx.fillStyle=muted;
    ctx.fillText(item.label,8,y,Math.max(50,left-18));

    ctx.fillStyle=colors[i%colors.length];
    if(ctx.roundRect){
      ctx.beginPath();
      ctx.roundRect(left,y-6,barW,12,5);
      ctx.fill();
    }else{
      ctx.fillRect(left,y-6,barW,12);
    }

    ctx.textAlign="right";
    ctx.fillStyle=muted;
    ctx.fillText(value.toFixed(valueDigits),width-8,y);
  });
}
function renderHome() {
  renderHomeInsights();
  renderHomeLeaderboard();
  drawHomeChart();
}

document.querySelectorAll("[data-chart-mode]").forEach(button=>{
  button.addEventListener("click",()=>{
    homeChartMode=button.dataset.chartMode;
    document.querySelectorAll("[data-chart-mode]").forEach(tab=>{
      const active=tab.dataset.chartMode===homeChartMode;
      tab.classList.toggle("active",active);
      tab.setAttribute("aria-pressed",String(active));
    });
    drawHomeChart();
  });
});
window.addEventListener("resize",drawHomeChart);


let selectedReportIndex = -1;
let selectedAttemptIndex = 0;
let inspectionReports = [];

function displayValue(value) {
  if (value === null || value === undefined || value === "") return "Not provided";
  return typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

function highlightCode(code, language) {
  const lang = String(language || "").toLowerCase().replace(/[^a-z0-9+#]/g, "");
  const escaped = String(code);
  const rules = [
    { type: "comment", re: /\/\/[^\n]*|\/\*[\s\S]*?\*\/|#[^\n]*/g },
    { type: "string", re: /"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`/g },
    { type: "tag", re: /<\/?[A-Za-z][^>]*>/g },
    { type: "number", re: /\b\d+(?:\.\d+)?(?:e[+-]?\d+)?\b/gi },
    { type: "keyword", re: /\b(?:const|let|var|function|return|if|else|for|while|class|new|this|async|await|try|catch|throw|import|from|export|default|def|self|pass|in|is|not|and|or|lambda|with|as|yield|None|True|False|null|undefined|true|false|SELECT|FROM|WHERE|JOIN|LEFT|RIGHT|INNER|OUTER|ON|AS|INSERT|INTO|VALUES|UPDATE|SET|DELETE|CREATE|TABLE|ORDER|BY|GROUP|LIMIT|OFFSET|AND|OR|NOT|PRIMARY|KEY|FOREIGN|REFERENCES|DISTINCT|HAVING)\b/gi },
    { type: "function", re: /\b[A-Za-z_$][\w$]*(?=\s*\()/g }
  ];

  // Select the most specific rules for HTML and CSS snippets.
  if (["html", "xml", "svg"].includes(lang)) {
    rules.splice(2, 0, { type: "tag", re: /<\/?[A-Za-z][^>]*>/g });
  }
  if (lang === "css" || lang === "scss") {
    rules.splice(0, 0, { type: "comment", re: /\/\*[\s\S]*?\*\//g });
    rules.push({ type: "attribute", re: /[.#]?[A-Za-z_-][\w-]*(?=\s*:)/g });
  }

  // Tokenize without allowing generated markup to interpret source as HTML.
  const matches = [];
  for (const rule of rules) {
    rule.re.lastIndex = 0;
    let match;
    while ((match = rule.re.exec(escaped)) !== null) {
      if (matches.some(x => match.index < x.end && match.index + match[0].length > x.start)) continue;
      matches.push({ start: match.index, end: match.index + match[0].length, text: match[0], type: rule.type });
      if (!match[0].length) rule.re.lastIndex++;
    }
  }
  matches.sort((a, b) => a.start - b.start);
  let output = "", cursor = 0;
  for (const token of matches) {
    output += esc(escaped.slice(cursor, token.start));
    output += `<span class="hl-${token.type}">${esc(token.text)}</span>`;
    cursor = token.end;
  }
  return output + esc(escaped.slice(cursor));
}

function markdownInline(value) {
  let text = esc(value);
  const protectedParts = [];
  const protect = html => {
    const key = `@@MD${protectedParts.length}@@`;
    protectedParts.push(html);
    return key;
  };

  text = text.replace(/`([^`\n]+)`/g, (_, code) =>
    protect(`<code>${code}</code>`));

  text = text.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label, href) => {
    const safeHref = href.replace(/&amp;/g, "&");
    if (!/^(https?:\/\/|mailto:)/i.test(safeHref)) return label;
    return protect(`<a href="${esc(safeHref)}" target="_blank" rel="noopener noreferrer">${label}</a>`);
  });

  text = text.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  text = text.replace(/__(.+?)__/g, "<strong>$1</strong>");
  text = text.replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");
  text = text.replace(/(^|[^_])_([^_\n]+)_/g, "$1<em>$2</em>");
  text = text.replace(/~~(.+?)~~/g, "<del>$1</del>");

  return text.replace(/@@MD(\d+)@@/g, (_, index) => protectedParts[Number(index)] || "");
}

function renderMarkdown(value) {
  const lines = String(value ?? "").replace(/\r\n?/g, "\n").split("\n");
  const output = [];
  let i = 0;

  const isTableSeparator = line =>
    /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(line);

  const cells = line =>
    line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map(x => x.trim());

  while (i < lines.length) {
    const line = lines[i];

    if (!line.trim()) { i++; continue; }

    const fence = line.match(/^\s*```([\w+#.-]*)\s*$/);
    if (fence) {
      const language = fence[1] || "text";
      const code = [];
      i++;
      while (i < lines.length && !/^\s*```\s*$/.test(lines[i])) code.push(lines[i++]);
      if (i < lines.length) i++;
      output.push(`<pre><code class="language-${esc(language)}">${highlightCode(code.join("\n"), language)}</code></pre>`);
      continue;
    }

    const heading = line.match(/^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$/);
    if (heading) {
      const level = heading[1].length;
      output.push(`<h${level}>${markdownInline(heading[2])}</h${level}>`);
      i++;
      continue;
    }

    if (/^\s*(---+|\*\*\*+|___+)\s*$/.test(line)) {
      output.push("<hr>");
      i++;
      continue;
    }

    if (i + 1 < lines.length && line.includes("|") && isTableSeparator(lines[i + 1])) {
      const headers = cells(line);
      i += 2;
      const rows = [];
      while (i < lines.length && lines[i].trim() && lines[i].includes("|")) {
        rows.push(cells(lines[i++]));
      }
      output.push(`<table><thead><tr>${headers.map(x => `<th>${markdownInline(x)}</th>`).join("")}</tr></thead><tbody>${rows.map(row =>
        `<tr>${headers.map((_, n) => `<td>${markdownInline(row[n] || "")}</td>`).join("")}</tr>`
      ).join("")}</tbody></table>`);
      continue;
    }

    if (/^\s*&gt;/.test(line) || /^\s*>/.test(line)) {
      const quote = [];
      while (i < lines.length && /^\s*>/.test(lines[i])) quote.push(lines[i++].replace(/^\s*>\s?/, ""));
      output.push(`<blockquote>${quote.map(x => `<p>${markdownInline(x)}</p>`).join("")}</blockquote>`);
      continue;
    }

    const listMatch = line.match(/^\s*([-*+]|\d+[.)])\s+(.+)$/);
    if (listMatch) {
      const ordered = /^\d/.test(listMatch[1]);
      const tag = ordered ? "ol" : "ul";
      const items = [];
      while (i < lines.length) {
        const item = lines[i].match(/^\s*([-*+]|\d+[.)])\s+(.+)$/);
        if (!item || /^\d/.test(item[1]) !== ordered) break;
        items.push(`<li>${markdownInline(item[2])}</li>`);
        i++;
      }
      output.push(`<${tag}>${items.join("")}</${tag}>`);
      continue;
    }

    const paragraph = [];
    while (i < lines.length && lines[i].trim() &&
      !/^\s*```/.test(lines[i]) &&
      !/^\s{0,3}#{1,6}\s/.test(lines[i]) &&
      !/^\s*>/.test(lines[i]) &&
      !/^\s*([-*+]|\d+[.)])\s+/.test(lines[i]) &&
      !/^\s*(---+|\*\*\*+|___+)\s*$/.test(lines[i])) {
      paragraph.push(lines[i++].trim());
    }
    if (paragraph.length) output.push(`<p>${paragraph.map(markdownInline).join("<br>")}</p>`);
  }

  return output.join("\n");
}

function detectCodeLanguage(value) {
  const text = String(value ?? "").trim();
  if (!text) return "";

  // Valid JSON, including compact one-line objects and arrays.
  try {
    JSON.parse(text);
    if (/^[\[{]/.test(text)) return "json";
  } catch (_) {}

  // HTML/XML markup.
  if (/^<!doctype\s+html|^<html[\s>]|^<[a-z][\w:-]*(?:\s|>|\/)/i.test(text)) {
    return "html";
  }

  // Python.
  if (/^(?:async\s+)?def\s+\w+\s*\(|^class\s+\w+|^(?:from\s+\S+\s+import|import\s+\S+)|^@[\w.]+/m.test(text) ||
      /^\s*(?:if __name__\s*==|print\s*\(|return\s+.+)$/m.test(text)) {
    return "python";
  }

  // JavaScript / TypeScript.
  if (/^(?:const|let|var)\s+\w+|^(?:export\s+)?(?:async\s+)?function\s+\w+|=>\s*[{(]?|^console\.(?:log|error|warn)\s*\(/m.test(text)) {
    return "javascript";
  }

  // SQL.
  if (/^(?:SELECT|WITH|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|CREATE\s+TABLE)\b/im.test(text)) {
    return "sql";
  }

  // CSS.
  if (/^[.#]?[a-z][\w-]*\s*\{[\s\S]*:[\s\S]*\}/i.test(text)) {
    return "css";
  }

  // Shell commands.
  if (/^(?:#!\/.*(?:sh|bash)|(?:sudo|cd|ls|mkdir|rm|cp|mv|python(?:3)?|pip|npm|git|curl|docker|powershell|Get-\w+)\s+)/im.test(text)) {
    return "bash";
  }

  return "";
}

function renderContent(value) {
  if (value === null || value === undefined || value === "") {
    return '<div class="markdown-body">Not provided</div>';
  }

  if (typeof value !== "string") {
    const json = JSON.stringify(value, null, 2);
    return `<div class="markdown-body"><pre><code class="language-json">${highlightCode(json, "json")}</code></pre></div>`;
  }

  // Keep explicitly fenced Markdown on the normal Markdown path.
  if (!/^\s*```/.test(value) && !value.includes("\n```")) {
    const language = detectCodeLanguage(value);
    if (language) {
      return `<div class="markdown-body"><pre><code class="language-${language}">${highlightCode(value, language)}</code></pre></div>`;
    }
  }

  return `<div class="markdown-body">${renderMarkdown(value)}</div>`;
}


function reportDate(filename) {
  const match = String(filename || "").match(/(\\d{4})(\\d{2})(\\d{2})_(\\d{2})(\\d{2})(\\d{2})/);
  if (!match) return "Date unavailable";
  return `${match[1]}-${match[2]}-${match[3]} ${match[4]}:${match[5]}`;
}

function formatDuration(seconds) {
  if (seconds == null || !Number.isFinite(Number(seconds)) || Number(seconds) < 0) {
    return "Unavailable";
  }
  const total = Math.round(Number(seconds));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const remaining = total % 60;
  if (hours) {
    return `${hours}h ${String(minutes).padStart(2, "0")}m ${String(remaining).padStart(2, "0")}s`;
  }
  if (minutes) return `${minutes}m ${String(remaining).padStart(2, "0")}s`;
  return `${remaining}s`;
}

function reportCard(report, index) {
  const score = report.average_score == null
    ? "?"
    : Number(report.average_score).toFixed(1);

  return `
    <button class="inspection-run-card" type="button" data-inspection-report="${index}">
      <div class="inspection-run-card-main">
        <strong>${esc(reportModelLabel(report))}</strong>
        <span>${report._is_combined_cloud
          ? `${Number(report._source_files?.length || 0)} source cloud runs combined`
          : esc(report._file || "Report filename unavailable")}</span>
        <small>${esc(report._is_combined_cloud ? report._comparison_label : reportDate(report._file))} &middot; ${Number(report.automatically_scored || 0)} scored / ${Number(report.attempt_count || 0)} tasks &middot; ${esc(formatDuration(report.duration_seconds))}</small>
      </div>
      <div class="inspection-run-card-score ${scoreClass(report.average_score)}">${score}</div>
    </button>
  `;
}

function selectReport(index) {
  selectedReportIndex = index;
  selectedAttemptIndex = 0;
  renderRuns();
  renderTaskAttempts();
  showPage("tasks");
}

function bindReportCards(selector) {
  document.querySelectorAll(selector).forEach(el => {
    el.addEventListener("click", () => {
      selectReport(Number(el.dataset.inspectionReport));
    });
  });
}

function renderRuns() {
  inspectionReports = buildComparisonEntries().map(entry => entry.report);
  const count = inspectionReports.length;

  $("run-count").textContent = `${count} configuration${count === 1 ? "" : "s"}`;

  $("runs").innerHTML = count
    ? inspectionReports.map((r, i) => reportCard(r, i)).join("")
    : '<div class="empty">No benchmark runs available.</div>';

  bindReportCards("#runs [data-inspection-report]");
}

function renderInspectionPicker() {
  const count = inspectionReports.length;

  $("inspection-picker-count").textContent =
    `${count} configuration${count === 1 ? "" : "s"}`;

  $("inspection-run-list").innerHTML = count
    ? inspectionReports.map((r, i) => reportCard(r, i)).join("")
    : '<div class="empty">No benchmark runs available yet.</div>';

  bindReportCards("#inspection-run-list [data-inspection-report]");
}

function renderAttemptDetails(item) {
  if (!item) {
    $("attempt-details").innerHTML = '<div class="empty">No task attempts in this run.</div>';
    return;
  }

  const evaluation = item.evaluation || {};
  const metrics = [
    ["Score", evaluation.score == null ? "?" : `${Number(evaluation.score).toFixed(1)} / ${item.max_score * 100}`],
    ["Status", evaluation.status || item.status || "?"],
    ["Latency", item.latency_seconds == null ? "?" : `${Number(item.latency_seconds).toFixed(2)}s`],
    ["Tokens", item.total_tokens ?? "?"],
    ["Tokens/sec", item.generation_tokens_per_second == null ? "?" : Number(item.generation_tokens_per_second).toFixed(2)]
  ];

  const disclosure = (label, value, open = false) => `
    <details class="detail-disclosure"${open ? " open" : ""}>
      <summary>${esc(label)}</summary>
      <div class="detail-markdown">${renderContent(value)}</div>
    </details>
  `;

  $("attempt-details").innerHTML = `
    <div class="detail-metrics">${metrics.map(([label,value])=>`
      <div class="detail-metric"><strong>${esc(value)}</strong><span>${esc(label)}</span></div>
    `).join("")}</div>
    ${disclosure("Prompt", item.prompt)}
    ${disclosure("Expected output", item.expected)}
    ${disclosure("Model response", item.response, true)}
    ${disclosure("Reasoning content", item.reasoning_content)}
    ${disclosure("Evaluation", evaluation)}
    ${item.error || item.reason ? disclosure("Error / reason", item.error || item.reason) : ""}
  `;
}


async function deleteSelectedReport() {
  const report = inspectionReports[selectedReportIndex];
  if (!report || !report._file) return;

  if (report._is_combined_cloud && report._source_files.length > 1) {
    window.alert("This entry combines multiple cloud runs. Delete is disabled to avoid deleting only part of the combined result.");
    return;
  }

  const confirmed = window.confirm(
    `Delete this benchmark result?\n\n${reportModelLabel(report)}\n${report._file}\n\nThe matching raw run file will also be deleted. Task definitions are not affected.`
  );
  if (!confirmed) return;

  const button = $("inspection-delete");
  button.disabled = true;
  button.textContent = "Deleting...";

  try {
    const response = await fetch("/api/delete-report", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        filename: report._file,
        source: report._is_audited ? "audited" : "original"
      })
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "Could not delete result.");
    }
    window.location.reload();
  } catch (error) {
    window.alert(error.message);
    button.disabled = false;
    button.textContent = "Delete result";
  }
}


async function rescoreReports(scope) {
  const report = scope === "selected" ? inspectionReports[selectedReportIndex] : null;

  if (scope === "selected" && !report) {
    window.alert("Select an original, non-audited report to rescore.");
    return;
  }

  const filenames = scope === "selected"
    ? (Array.isArray(report._source_files) && report._source_files.length
        ? report._source_files
        : [report._file]).filter(Boolean)
    : [];

  if (scope === "selected" && !filenames.length) {
    window.alert("No source result files were found for this selection.");
    return;
  }

  const description = scope === "all"
    ? "all eligible raw result files"
    : `${filenames.length} source run(s)`;

  if (!window.confirm(
    `Rescore ${description}?\n\nThis recalculates scores from saved model responses. It does not run models or use hosted quotas.`
  )) return;

  try {
    const response = await fetch("/api/rescore", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        scope,
        filenames,
        source: "original",
        confirmed: true
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not start rescoring.");
    window.alert(`Rescoring started for ${data.count} raw result file(s). Progress is shown in the run status panel.`);
  } catch (error) {
    window.alert(error.message);
  }
}

function renderTaskAttempts() {
  const report = inspectionReports[selectedReportIndex];
  const picker = $("inspection-picker");
  const selected = $("inspection-selected");

  if (!report) {
    picker.hidden = false;
    selected.hidden = true;
    renderInspectionPicker();
    return;
  }

  picker.hidden = true;
  selected.hidden = false;

  const attempts = report.results || [];
  $("inspection-title").textContent = reportModelLabel(report);
  $("inspection-file").textContent = report._file || "";
  $("inspection-delete").hidden = false;

  const metrics = [
    ["Average score", report.average_score == null ? "?" : Number(report.average_score).toFixed(1)],
    ["Response completion", completionRate(report) == null ? "?" : `${completionRate(report).toFixed(1)}%`],
    ["Scoring coverage", report.scoring_coverage_percent == null ? "?" : `${Number(report.scoring_coverage_percent).toFixed(1)}%`],
    ["Task attempts", String(report.attempt_count ?? attempts.length)],
    ["Scored", String(report.automatically_scored ?? 0)],
    ["Benchmark duration", formatDuration(report.duration_seconds)]
  ];

  $("inspection-overview-metrics").innerHTML = metrics.map(([label, value]) => `
    <div class="inspection-overview-metric">
      <strong>${esc(value)}</strong>
      <span>${esc(label)}</span>
    </div>
  `).join("");

  const groupedAttempts = new Map();
  attempts.forEach((item, index) => {
    const category = item.category || "Uncategorized";
    if (!groupedAttempts.has(category)) groupedAttempts.set(category, []);
    groupedAttempts.get(category).push({item, index});
  });

  const categories = [...groupedAttempts.entries()]
    .sort(([a], [b]) => a.localeCompare(b));

  $("attempts").innerHTML = categories.length ? categories.map(([category, items]) => {
    const scores = items
      .map(({item}) => item.evaluation?.score)
      .filter(score => score != null && Number.isFinite(Number(score)))
      .map(Number);
    const average = scores.length
      ? scores.reduce((sum, score) => sum + score, 0) / scores.length
      : null;
    const scoreClass = average == null ? "none"
      : average >= 90 ? "excellent"
      : average >= 75 ? "good"
      : average >= 50 ? "medium"
      : "low";
    const passed = items.filter(({item}) =>
      (item.evaluation?.status || item.status) === "passed"
    ).length;

    return `
      <details class="attempt-category" ${items.some(entry => entry.index === selectedAttemptIndex) ? "open" : ""}>
        <summary>
          <span>${esc(category)}</span>
          <span class="attempt-category-stats">
            <span class="attempt-category-score attempt-score-${scoreClass}">${average == null ? "? / 100" : `${average.toFixed(1)} / 100`}</span>
            <span class="attempt-category-pass">${passed}/${items.length} passed</span>
          </span>
        </summary>
        <div class="attempt-category-items">
          ${items.map(({item, index}) => `
            <button class="attempt ${index === selectedAttemptIndex ? "active" : ""}" data-attempt-index="${index}">
              <div class="attempt-title">${esc(item.title || item.task_id || item.category || `Attempt ${index + 1}`)}</div>
              <div class="attempt-status status-${esc(item.evaluation?.status || item.status || "unknown")}">${esc(item.evaluation?.status || item.status || "unknown").replaceAll("_", " ")}</div>
            </button>
          `).join("")}
        </div>
      </details>
    `;
  }).join("") : '<div class="empty">No task attempts found in this report.</div>';

  document.querySelectorAll("[data-attempt-index]").forEach(el => {
    el.addEventListener("click", () => {
      selectedAttemptIndex = Number(el.dataset.attemptIndex);
      renderTaskAttempts();
    });
  });

  renderAttemptDetails(attempts[selectedAttemptIndex]);
}

$("inspection-delete").addEventListener("click", deleteSelectedReport);
$("inspection-rescore-all").addEventListener("click", () => rescoreReports("all"));
$("inspection-rescore-selected").addEventListener("click", () => rescoreReports("selected"));

$("inspection-title").addEventListener("click", () => {
  selectedReportIndex = -1;
  selectedAttemptIndex = 0;
  renderTaskAttempts();
});


function renderCompareTaskDetails(selectedReports, category) {
  const grouped = new Map();

  selectedReports.forEach((report, reportIndex) => {
    (report.results || []).forEach((item, itemIndex) => {
      if ((item.category || "unknown") !== category) return;

      const taskId = item.task_id
        ? String(item.task_id)
        : `missing-id-${reportIndex}-${itemIndex}`;
      const key = item.task_id ? `id:${taskId}` : taskId;

      if (!grouped.has(key)) {
        grouped.set(key, {
          taskId,
          title: item.title || taskId,
          items: Array(selectedReports.length).fill(null)
        });
      }

      grouped.get(key).items[reportIndex] = item;
    });
  });

  const tasks = [...grouped.values()].sort((a, b) =>
    a.taskId.localeCompare(b.taskId, undefined, {numeric:true})
  );

  if (!tasks.length) {
    return '<div class="empty">No task attempts found in this category.</div>';
  }

  const cell = (item, peers) => {
    if (!item) return '<td class="muted">Missing</td>';

    const evaluation = item.evaluation || {};
    const rawScore = evaluation.score;
    const maxScore = Number(item.max_score || 100);

    const scoreValue = rawScore != null &&
      Number.isFinite(Number(rawScore)) && maxScore > 0
        ? Number(rawScore) / maxScore * 100
        : null;

    const peerScores = peers.map(peer => {
      const value = peer?.evaluation?.score;
      const peerMax = Number(peer?.max_score || 100);

      return value != null &&
        Number.isFinite(Number(value)) &&
        peerMax > 0
          ? Number(value) / peerMax * 100
          : null;
    });

    const score = scoreValue == null
      ? "Not scored"
      : `${Number(rawScore).toFixed(1)} / ${item.max_score * 100}`;

    const scoreTone = compareValueTone(scoreValue, peerScores);
    const status = evaluation.status || item.status || "unknown";

    const latency = item.latency_seconds == null
      ? "Latency ?"
      : `${Number(item.latency_seconds).toFixed(2)}s`;

    const speed = item.generation_tokens_per_second == null
      ? "Speed ?"
      : `${Number(item.generation_tokens_per_second).toFixed(1)} tok/s`;

    return `<td>
      <div class="compare-task-cell">
        <strong class="${scoreTone}">${esc(score)}</strong>
        <span>${esc(status.replaceAll("_", " "))}</span>
        <small>${esc(latency)} В· ${esc(speed)}</small>
      </div>
    </td>`;
  };

  return `
    <div class="panel-head">
      <div>
        <div class="panel-title">${esc(category)} В· task comparison</div>
        <div class="panel-note">${tasks.length} task(s), matched by task ID</div>
      </div>
    </div>
    <table>
      <thead>
        <tr>
          <th>Task</th>
          ${selectedReports.map(report => `
            <th>
              <div class="compare-model-heading">${esc(reportModelLabel(report))}</div>
              <div class="compare-run-heading">${esc(compareRunLabel(report))}</div>
            </th>
          `).join("")}
        </tr>
      </thead>
      <tbody>
        ${tasks.map(task => `
          <tr>
            <td>
              <div>${esc(task.title)}</div>
              <div class="compare-task-id">${esc(task.taskId)}</div>
            </td>
            ${task.items.map(item => cell(item, task.items)).join("")}
          </tr>
        `).join("")}
      </tbody>
    </table>
  `;
}


function renderCompareSummary() {
  const container = $("compare-summary");
  const selectedReports = selectedCompareIndices
    .map(index => comparisonEntries[index]?.report)
    .filter(Boolean);

  if (selectedReports.length < 2) {
    selectedCompareCategory = null;
    container.innerHTML = '<div class="empty">Select at least two reports to compare.</div>';
    return;
  }

  const averageTaskMetric = (report, key) => {
    const values = (report.results || [])
      .map(item => item[key])
      .filter(value => value != null && Number.isFinite(Number(value)))
      .map(Number);
    return values.length
      ? values.reduce((sum, value) => sum + value, 0) / values.length
      : null;
  };

  const categoryNames = [...new Set(
    selectedReports.flatMap(report => Object.keys(categoryAverages(report)))
  )].sort((a, b) => a.localeCompare(b));

  if (!categoryNames.includes(selectedCompareCategory)) {
    selectedCompareCategory = null;
  }

  const categoryCount = (report, category) =>
    (report.results || []).filter(item =>
      (item.category || "unknown") === category &&
      item.evaluation?.score != null &&
      Number.isFinite(Number(item.evaluation.score))
    ).length;

  const runtimeText = value => {
    if (value == null || value === "") return "Unknown";
    if (Array.isArray(value)) return value.length ? value.join(", ") : "Unknown";
    if (typeof value === "boolean") return value ? "Yes" : "No";
    return String(value);
  };

  const sections = [
    {
      title: "Quality",
      rows: [
        ["Overall score", report =>
          compareDisplayValue(reportMetric(report, "average_score"), 1, " / 100")]
      ]
    },
    {
      title: "Runtime performance",
      rows: [
        ["Generation speed", report =>
          compareDisplayValue(runSpeed(report), 1, " tok/s")],
        ["Average latency", report =>
          compareDisplayValue(averageTaskMetric(report, "latency_seconds"), 2, " s")],
        ["Time to first token", report =>
          compareDisplayValue(averageTaskMetric(report, "time_to_first_token_seconds"), 2, " s")]
      ]
    },
    {
      title: "Average token usage per task",
      rows: [
        ["Prompt tokens", report =>
          compareDisplayValue(averageTaskMetric(report, "prompt_tokens"), 0)],
        ["Completion tokens", report =>
          compareDisplayValue(averageTaskMetric(report, "completion_tokens"), 0)],
        ["Total tokens", report =>
          compareDisplayValue(averageTaskMetric(report, "total_tokens"), 0)]
      ]
    },
    {
      title: "Runtime configuration В· server-reported",
      colorable: false,
      rows: [
        ["Model identifier", report => runtimeText(report.model)],
        ["Model alias", report => runtimeText(report.runtime_metadata?.props?.model_alias)],
        ["Model path", report => runtimeText(report.runtime_metadata?.props?.model_path)],
        ["Model file type", report => runtimeText(report.runtime_metadata?.props?.model_ftype)],
        ["Server build", report => runtimeText(report.runtime_metadata?.props?.server_build)],
        ["Server default context", report => runtimeText(report.runtime_metadata?.props?.default_context_size)],
        ["Server slot capacity", report => runtimeText(
          report.runtime_metadata?.props?.total_slots ??
          report.runtime_metadata?.slots?.reported_count
        )],
        ["Slot context sizes", report => runtimeText(report.runtime_metadata?.slots?.context_sizes)],
        ["Slots flagged speculative", report => runtimeText(report.runtime_metadata?.slots?.speculative_slots)],
        ["Processing slots at capture", report => runtimeText(report.runtime_metadata?.slots?.processing_slots)],
        ["Benchmark temperature", report => runtimeText(report.benchmark_request?.temperature)],
        ["Benchmark max tokens", report => runtimeText(report.benchmark_request?.max_tokens)],
        ["Request timeout", report => {
          const value = report.benchmark_request?.timeout_seconds;
          return value == null ? "Unknown" : `${value} s`;
        }],
        ["Server default temperature", report => runtimeText(report.runtime_metadata?.props?.default_temperature)],
        ["Server default max tokens", report => runtimeText(report.runtime_metadata?.props?.default_max_tokens)],
        ["Server speculative default", report => runtimeText(report.runtime_metadata?.props?.speculative_default)],
        ["Server executable", report => runtimeText(report.runtime_metadata?.launch?.executable)],
        ["GPU layers", report => runtimeText(report.runtime_metadata?.launch?.settings?.gpu_layers)],
        ["Launch context size", report => runtimeText(report.runtime_metadata?.launch?.settings?.context_size)],
        ["Parallel slots", report => runtimeText(report.runtime_metadata?.launch?.settings?.parallel_slots)],
        ["Batch size", report => runtimeText(report.runtime_metadata?.launch?.settings?.batch_size)],
        ["Micro-batch size", report => runtimeText(report.runtime_metadata?.launch?.settings?.ubatch_size)],
        ["CPU threads", report => runtimeText(report.runtime_metadata?.launch?.settings?.threads)],
        ["Batch threads", report => runtimeText(report.runtime_metadata?.launch?.settings?.threads_batch)],
        ["Flash Attention", report => runtimeText(report.runtime_metadata?.launch?.settings?.flash_attention)],
        ["KV cache K", report => runtimeText(report.runtime_metadata?.launch?.settings?.cache_type_k)],
        ["KV cache V", report => runtimeText(report.runtime_metadata?.launch?.settings?.cache_type_v)],
        ["Unified KV cache", report => runtimeText(report.runtime_metadata?.launch?.settings?.kv_unified)],
        ["Split mode", report => runtimeText(report.runtime_metadata?.launch?.settings?.split_mode)],
        ["Tensor split", report => runtimeText(report.runtime_metadata?.launch?.settings?.tensor_split)],
        ["Memory mapping", report => runtimeText(report.runtime_metadata?.launch?.settings?.mmap)],
        ["Memory locking", report => runtimeText(report.runtime_metadata?.launch?.settings?.mlock)],
        ["Automatic model fitting", report => runtimeText(report.runtime_metadata?.launch?.settings?.fit)],
        ["Draft model path", report => runtimeText(report.runtime_metadata?.launch?.settings?.draft_model_path)],
        ["Speculative decoding type", report => runtimeText(report.runtime_metadata?.launch?.settings?.speculative_type)],
        ["Maximum draft tokens", report => runtimeText(report.runtime_metadata?.launch?.settings?.speculative_max_draft_tokens)],
        ["Speculative acceptance rate", report => {
          const value = report.runtime_metrics_derived?.speculative_acceptance_rate_percent;
          return value == null ? "Unknown" : `${value}%`;
        }],
        ["GPU", report => {
          const gpus = report.runtime_metadata?.hardware?.gpu;
          return Array.isArray(gpus) && gpus.length
            ? gpus.map(gpu => gpu.name || "Unknown GPU").join(", ")
            : "Unknown";
        }],
        ["GPU VRAM total", report => {
          const gpus = report.runtime_metadata?.hardware?.gpu;
          return Array.isArray(gpus) && gpus.length
            ? gpus.map(gpu => gpu.memory_total_mib == null ? "Unknown" : `${Math.round(gpu.memory_total_mib)} MiB`).join(", ")
            : "Unknown";
        }],
        ["GPU VRAM used at capture", report => {
          const gpus = report.runtime_metadata?.hardware?.gpu;
          return Array.isArray(gpus) && gpus.length
            ? gpus.map(gpu => gpu.memory_used_mib == null ? "Unknown" : `${Math.round(gpu.memory_used_mib)} MiB`).join(", ")
            : "Unknown";
        }],
        ["GPU utilization at capture", report => {
          const gpus = report.runtime_metadata?.hardware?.gpu;
          return Array.isArray(gpus) && gpus.length
            ? gpus.map(gpu => gpu.utilization_percent == null ? "Unknown" : `${gpu.utilization_percent}%`).join(", ")
            : "Unknown";
        }],
        ["CPU", report => runtimeText(report.runtime_metadata?.hardware?.cpu?.name)],
        ["CPU cores / threads", report => {
          const cpu = report.runtime_metadata?.hardware?.cpu;
          return cpu?.cores == null || cpu?.logical_processors == null
            ? "Unknown"
            : `${cpu.cores} / ${cpu.logical_processors}`;
        }],
        ["System RAM total", report => {
          const value = report.runtime_metadata?.hardware?.system_memory?.total_gb;
          return value == null ? "Unknown" : `${value} GB`;
        }],
        ["System RAM free at capture", report => {
          const value = report.runtime_metadata?.hardware?.system_memory?.free_gb;
          return value == null ? "Unknown" : `${value} GB`;
        }],
        ["Modalities", report => {
          const value = report.runtime_metadata?.props?.modalities;
          return value && typeof value === "object"
            ? Object.entries(value).map(([key, enabled]) => `${key}: ${enabled ? "yes" : "no"}`).join(" В· ")
            : "Unknown";
        }]
      ]
    }
  ];

  const renderSectionRows = sectionList => sectionList.map(section => `
    <tr class="compare-section-row">
      <td colspan="${selectedReports.length + 1}">${esc(section.title)}</td>
    </tr>
    ${section.rows.map(([label, format]) => {
      const displayed = selectedReports.map(report => format(report));
      const values = displayed.map(value => {
        const number = Number.parseFloat(value);
        return Number.isFinite(number) ? number : null;
      });
      const higherIsBetter = !/latency|time to first token/i.test(label);
      const colorable = section.colorable !== false && !/tokens/i.test(label);
      return `
        <tr>
          <td class="muted">${esc(label)}</td>
          ${displayed.map((value, index) => `<td><span class="${colorable ? compareValueTone(values[index], values, higherIsBetter) : ""}">${esc(value)}</span></td>`).join("")}
        </tr>
      `;
    }).join("")}
  `).join("");

  const sectionHtml = renderSectionRows(
    sections.filter(section => !section.title.startsWith("Runtime configuration"))
  );

  const runtimeSectionHtml = renderSectionRows(
    sections.filter(section => section.title.startsWith("Runtime configuration"))
  );

  const categoryHtml = categoryNames.length ? `
    <tr class="compare-section-row">
      <td colspan="${selectedReports.length + 1}">Category scores В· click a category to compare tasks</td>
    </tr>
    ${categoryNames.map(category => {
      const categoryValues = selectedReports.map(report =>
        categoryAverages(report)[category] ?? null
      );
      return `
      <tr
        class="compare-category-row ${selectedCompareCategory === category ? "selected" : ""}"
        data-compare-category="${esc(category)}"
        tabindex="0"
        role="button"
        aria-pressed="${selectedCompareCategory === category}"
      >
        <td class="muted compare-category-name">${esc(category)}</td>
        ${selectedReports.map(report => {
          const score = categoryAverages(report)[category];
          const count = categoryCount(report, category);
          const value = score == null
            ? "?"
            : `<span class="${compareValueTone(score, categoryValues)}">${compareDisplayValue(score, 1, " / 100")}</span> <span class="compare-value-note">n=${count}</span>`;
          return `<td>${value}</td>`;
        }).join("")}
      </tr>
      `;
    }).join("")}
  ` : `
    <tr class="compare-section-row">
      <td colspan="${selectedReports.length + 1}">Category scores</td>
    </tr>
    <tr><td colspan="${selectedReports.length + 1}" class="muted">No scored categories available.</td></tr>
  `;

  const taskDetails = selectedCompareCategory
    ? renderCompareTaskDetails(selectedReports, selectedCompareCategory)
    : '<div class="empty">Click a category row above to compare its tasks across the selected reports.</div>';

  container.innerHTML = `
    <table>
      <thead>
        <tr>
          <th>Metric</th>
          ${selectedReports.map(report => `
            <th>
              <div class="compare-model-heading">${esc(reportModelLabel(report))}</div>
              <div class="compare-run-heading">${esc(compareRunLabel(report))}</div>
            </th>
          `).join("")}
        </tr>
      </thead>
      <tbody>
        ${sectionHtml}
        ${categoryHtml}
      </tbody>
    </table>
    <details class="compare-runtime-details">
      <summary>Runtime configuration В· click to expand</summary>
      <div class="compare-runtime-table-wrap">
      <table>
        <thead>
          <tr>
            <th>Configuration</th>
            ${selectedReports.map(report => `
              <th>
                <div class="compare-model-heading">${esc(reportModelLabel(report))}</div>
                <div class="compare-run-heading">${esc(compareRunLabel(report))}</div>
              </th>
            `).join("")}
          </tr>
        </thead>
        <tbody>${runtimeSectionHtml}</tbody>
      </table>
      </div>
    </details>
    <div class="compare-task-details">${taskDetails}</div>
  `;

  container.querySelectorAll("[data-compare-category]").forEach(row => {
    const selectCategory = () => {
      selectedCompareCategory = row.dataset.compareCategory;
      renderCompareSummary();
    };

    row.addEventListener("click", selectCategory);
    row.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        selectCategory();
      }
    });
  });
}
function renderCompare() {
  const list = $("compare-run-list");
  const note = $("compare-selection-note");

  if (!comparisonEntries.length) {
    list.innerHTML = '<div class="empty">No benchmark reports available.</div>';
    note.textContent = "";
    renderCompareSummary();
    return;
  }

  list.innerHTML = comparisonEntries.map((entry, index) => {
    const checked = selectedCompareIndices.includes(index);
    return `
      <label class="compare-run-option">
        <input type="checkbox" data-compare-index="${index}" ${checked ? "checked" : ""}>
        <span class="compare-run-info">
          <div class="compare-run-model">${esc(entry.label)}</div>
          <div class="compare-run-date">${esc(entry.dateLabel)}</div>
        </span>
      </label>
    `;
  }).join("");

  const updateNote = () => {
    const count = selectedCompareIndices.length;
    note.textContent = `${count} of 4 configurations selected. Choose between 2 and 4 configurations to compare.`;
  };

  list.querySelectorAll("[data-compare-index]").forEach(input => {
    input.addEventListener("change", () => {
      const index = Number(input.dataset.compareIndex);

      if (input.checked) {
        if (selectedCompareIndices.length >= 4) {
          input.checked = false;
          note.textContent = "You can compare up to 4 configurations at a time.";
          return;
        }
        selectedCompareIndices.push(index);
      } else {
        selectedCompareIndices = selectedCompareIndices.filter(item => item !== index);
      }

      updateNote();
      renderCompareSummary();
    });
  });

  updateNote();
  renderCompareSummary();
}

function showPage(pageName) {
  document.querySelectorAll(".page").forEach(page => {
    page.classList.toggle("active", page.id === `page-${pageName}`);
  });
  document.querySelectorAll(".nav-item").forEach(item => {
    item.classList.toggle("active", item.dataset.page === pageName);
  });
  window.scrollTo(0, 0);
}

document.querySelectorAll("[data-page]").forEach(item => {
  item.addEventListener("click", () => {
    if (item.dataset.page === "runs") {
      selectedReportIndex = -1;
      selectedAttemptIndex = 0;
      renderTaskAttempts();
      showPage("tasks");
      return;
    }
    showPage(item.dataset.page);
  });
});
document.querySelectorAll("[data-go-page]").forEach(item => {
  item.addEventListener("click", () => {
    if (item.dataset.goPage === "runs") {
      selectedReportIndex = -1;
      selectedAttemptIndex = 0;
      renderTaskAttempts();
      showPage("tasks");
      return;
    }
    showPage(item.dataset.goPage);
  });
});

renderMetrics();renderLeaderboard();renderCategories();renderRuns();renderTaskAttempts();renderHome();renderCompare();initAnalytics();
$("generated").textContent = new Date().toLocaleString();
</script>
</body>
</html>"""

    html = template.replace("__DATA__", data)
    scripts = template.split("<script>", 1)[1].split("</script>", 1)[0]
    scripts = scripts.replace("Quality \u00d7 speed", "")
    if "\u00d7" in scripts:
        raise SystemExit("BUILD BLOCKED: suspicious multiplication sign in JavaScript.")
    for marker in ("\u0413\u2014", "\u0432\u0402", "\u0420\u2019"):
        if marker in html:
            raise SystemExit("BUILD BLOCKED: possible mojibake detected.")
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"Loaded {len(reports)} score report(s).")
    print(f"Dashboard generated: {OUTPUT}")


if __name__ == "__main__":
    main()









