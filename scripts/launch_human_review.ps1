param(
    [string]$ReportDir = "reports-human-eval-release-v1",
    [string]$SourceReport = "reports-release-run-v1",
    [int]$SampleSize = 20,
    [int]$Port = 7860,
    [switch]$BuildOnly,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $ScriptDir
Set-Location $RepoRoot

function Write-Step($Message) {
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Assert-Command($Name) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Required command '$Name' was not found in PATH."
    }
}

function Test-PortFree($CandidatePort) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect("127.0.0.1", $CandidatePort, $null, $null)
        $connected = $async.AsyncWaitHandle.WaitOne(200, $false)
        if ($connected) {
            $client.EndConnect($async)
            return $false
        }
        return $true
    } catch {
        return $true
    } finally {
        $client.Close()
    }
}

function Find-FreePort($StartPort) {
    for ($candidate = $StartPort; $candidate -le ($StartPort + 30); $candidate++) {
        if (Test-PortFree $candidate) {
            return $candidate
        }
    }
    throw "No free local port found from $StartPort to $($StartPort + 30)."
}

function HtmlEncode([string]$Text) {
    return [System.Net.WebUtility]::HtmlEncode($Text)
}

function Write-HumanReviewHtml($ReportsPath) {
    $packPath = Join-Path $ReportsPath "human_eval_pack.json"
    if (-not (Test-Path $packPath)) {
        throw "Missing human_eval_pack.json at $packPath"
    }
    $pack = Get-Content $packPath -Raw | ConvertFrom-Json
    $json = $pack | ConvertTo-Json -Depth 80 -Compress
    $json = $json.Replace("</", "<\/")
    $generatedAt = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $html = @'
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>GSP Human Blind Review</title>
  <style>
    :root {
      --bg: #f3f6fb;
      --surface: #ffffff;
      --ink: #111827;
      --muted: #607086;
      --line: #d9e1ec;
      --blue: #1d4ed8;
      --green: #047857;
      --amber: #b45309;
      --red: #b91c1c;
      --shadow: 0 14px 32px rgba(15, 23, 42, 0.09);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, Segoe UI, Arial, sans-serif;
      color: var(--ink);
      background: var(--bg);
    }
    header {
      position: sticky;
      top: 0;
      z-index: 5;
      background: #111827;
      color: white;
      padding: 16px 24px;
      box-shadow: var(--shadow);
    }
    header h1 { margin: 0 0 4px; font-size: 20px; }
    header p { margin: 0; color: #cbd5e1; font-size: 13px; }
    main {
      display: grid;
      grid-template-columns: 320px minmax(0, 1fr);
      gap: 18px;
      padding: 18px;
    }
    aside, section.panel {
      background: var(--surface);
      border: 1px solid var(--line);
      box-shadow: var(--shadow);
      border-radius: 8px;
    }
    aside { padding: 14px; height: calc(100vh - 100px); overflow: auto; position: sticky; top: 86px; }
    .toolbar { display: grid; gap: 8px; margin-bottom: 12px; }
    button, select, textarea, input {
      font: inherit;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: white;
      color: var(--ink);
    }
    button {
      cursor: pointer;
      padding: 9px 11px;
      font-weight: 650;
    }
    button.primary { background: var(--blue); color: white; border-color: var(--blue); }
    button.good { background: var(--green); color: white; border-color: var(--green); }
    button.warn { background: #fff7ed; color: var(--amber); border-color: #fed7aa; }
    .case-list { display: grid; gap: 6px; }
    .case-btn {
      text-align: left;
      padding: 9px;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: #f8fafc;
    }
    .case-btn.active { border-color: var(--blue); background: #eff6ff; }
    .case-btn.done { border-left: 5px solid var(--green); }
    .muted { color: var(--muted); }
    .small { font-size: 12px; }
    section.panel { padding: 18px; }
    .topline {
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: flex-start;
      margin-bottom: 14px;
    }
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 8px;
      border-radius: 999px;
      background: #eef2ff;
      color: #3730a3;
      font-size: 12px;
      font-weight: 700;
    }
    .query {
      padding: 12px;
      background: #f8fafc;
      border: 1px solid var(--line);
      border-radius: 6px;
      margin-bottom: 14px;
      line-height: 1.45;
    }
    .grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
    }
    .answer {
      border: 1px solid var(--line);
      border-radius: 8px;
      overflow: hidden;
      background: white;
      min-height: 260px;
    }
    .answer h3 {
      margin: 0;
      padding: 10px 12px;
      background: #f1f5f9;
      border-bottom: 1px solid var(--line);
      font-size: 15px;
    }
    .answer pre, .evidence pre {
      white-space: pre-wrap;
      word-break: break-word;
      margin: 0;
      padding: 12px;
      line-height: 1.45;
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
      font-size: 13px;
    }
    .review {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
      margin: 14px 0;
    }
    .review button.selected {
      outline: 3px solid rgba(29, 78, 216, 0.25);
      border-color: var(--blue);
    }
    .rubric {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 10px;
      margin: 12px 0;
    }
    label.score {
      display: grid;
      gap: 4px;
      padding: 8px;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: #fbfdff;
    }
    select { padding: 7px; }
    textarea {
      width: 100%;
      min-height: 90px;
      padding: 10px;
      resize: vertical;
    }
    .evidence { margin-top: 14px; border: 1px solid var(--line); border-radius: 8px; overflow: hidden; }
    .evidence h3 { margin: 0; padding: 10px 12px; background: #f8fafc; border-bottom: 1px solid var(--line); }
    .evidence-item { border-top: 1px solid var(--line); padding: 10px 12px; }
    .evidence-item:first-of-type { border-top: 0; }
    .hidden { display: none; }
    @media (max-width: 980px) {
      main { grid-template-columns: 1fr; }
      aside { position: static; height: auto; }
      .grid { grid-template-columns: 1fr; }
      .review { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
<header>
  <h1>GSP Human Blind Review</h1>
  <p>Revisión A/B sin revelar modo. Generado: __GENERATED_AT__. Tus decisiones se guardan en localStorage y puedes exportarlas a JSON.</p>
</header>
<main>
  <aside>
    <div class="toolbar">
      <button class="primary" onclick="downloadReview()">Exportar revisión JSON</button>
      <button onclick="openTrace()">Abrir Trace Explorer</button>
      <button class="warn" onclick="clearReview()">Limpiar revisión local</button>
      <div class="small muted" id="progress"></div>
    </div>
    <div class="case-list" id="caseList"></div>
  </aside>
  <section class="panel">
    <div id="caseView"></div>
  </section>
</main>
<script>
const PACK = __PACK_JSON__;
const STORAGE_KEY = "gsp-human-review:" + (PACK.source_report || "unknown");
let state = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
let currentIndex = 0;
const examples = PACK.examples || [];
const rubric = PACK.rubric || [];

function saveState() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  renderList();
}
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[ch]));
}
function caseId(item, index) {
  return item.question_id || `case-${index + 1}`;
}
function currentRecord(id) {
  if (!state[id]) state[id] = { winner: "", scores: {}, notes: "" };
  return state[id];
}
function renderList() {
  const root = document.getElementById("caseList");
  const done = examples.filter((item, index) => currentRecord(caseId(item, index)).winner).length;
  document.getElementById("progress").textContent = `${done}/${examples.length} casos revisados`;
  root.innerHTML = examples.map((item, index) => {
    const id = caseId(item, index);
    const rec = currentRecord(id);
    return `<button class="case-btn ${index === currentIndex ? "active" : ""} ${rec.winner ? "done" : ""}" onclick="selectCase(${index})">
      <strong>${esc(id)}</strong><br>
      <span class="small muted">${esc(item.development_type || "sin tipo")}</span><br>
      <span class="small">${rec.winner ? "Decisión: " + esc(rec.winner) : "Pendiente"}</span>
    </button>`;
  }).join("");
}
function selectCase(index) {
  currentIndex = index;
  render();
}
function setWinner(value) {
  const item = examples[currentIndex];
  const id = caseId(item, currentIndex);
  currentRecord(id).winner = value;
  saveState();
  render();
}
function setScore(name, value) {
  const item = examples[currentIndex];
  const id = caseId(item, currentIndex);
  currentRecord(id).scores[name] = value;
  saveState();
}
function setNotes(value) {
  const item = examples[currentIndex];
  const id = caseId(item, currentIndex);
  currentRecord(id).notes = value;
  saveState();
}
function render() {
  if (!examples.length) {
    document.getElementById("caseView").innerHTML = "<p>No hay ejemplos en human_eval_pack.json.</p>";
    renderList();
    return;
  }
  const item = examples[currentIndex];
  const id = caseId(item, currentIndex);
  const rec = currentRecord(id);
  const evidence = (item.evidence || []).map(ev => `
    <div class="evidence-item">
      <strong>${esc(ev.evidence_id)}</strong>
      <div class="small muted">${esc(ev.source_uri || "")}</div>
      <pre>${esc(ev.text || "")}</pre>
    </div>`).join("");
  const scoreHtml = rubric.map(name => `
    <label class="score">
      <span>${esc(name)}</span>
      <select onchange="setScore('${esc(name)}', this.value)">
        <option value="">Sin puntuar</option>
        ${[1,2,3,4,5].map(n => `<option value="${n}" ${String(rec.scores?.[name] || "") === String(n) ? "selected" : ""}>${n}</option>`).join("")}
      </select>
    </label>`).join("");
  document.getElementById("caseView").innerHTML = `
    <div class="topline">
      <div>
        <span class="badge">${esc(item.development_type || "sin tipo")}</span>
        <h2>${esc(id)}</h2>
      </div>
      <div class="small muted">Caso ${currentIndex + 1} de ${examples.length}</div>
    </div>
    <div class="query"><strong>Consulta:</strong><br>${esc(item.query || "")}</div>
    <div class="grid">
      <div class="answer"><h3>Respuesta A</h3><pre>${esc(item.answer_a || "")}</pre></div>
      <div class="answer"><h3>Respuesta B</h3><pre>${esc(item.answer_b || "")}</pre></div>
    </div>
    <div class="review">
      <button class="${rec.winner === "A" ? "selected good" : ""}" onclick="setWinner('A')">Gana A</button>
      <button class="${rec.winner === "B" ? "selected good" : ""}" onclick="setWinner('B')">Gana B</button>
      <button class="${rec.winner === "tie" ? "selected" : ""}" onclick="setWinner('tie')">Empate</button>
    </div>
    <h3>Rúbrica</h3>
    <div class="rubric">${scoreHtml}</div>
    <h3>Notas</h3>
    <textarea oninput="setNotes(this.value)" placeholder="Por qué ganó A/B, problemas de citas, afirmaciones sin respaldo, exceso de estructura...">${esc(rec.notes || "")}</textarea>
    <div class="evidence"><h3>Evidencia disponible</h3>${evidence || "<pre>Sin evidencia.</pre>"}</div>
  `;
  renderList();
}
function downloadReview() {
  const payload = {
    reviewed_at: new Date().toISOString(),
    source_report: PACK.source_report,
    sampling_strategy: PACK.sampling_strategy,
    reviewer: "local-human-review",
    decisions: Object.entries(state).map(([question_id, value]) => ({ question_id, ...value })),
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "human_review_results.json";
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
function clearReview() {
  if (!confirm("Esto borra las decisiones guardadas en este navegador. Continuar?")) return;
  state = {};
  localStorage.removeItem(STORAGE_KEY);
  render();
}
function openTrace() {
  window.open("ui/index.html", "_blank");
}
render();
</script>
</body>
</html>
'@
    $html = $html.Replace("__GENERATED_AT__", (HtmlEncode $generatedAt))
    $html = $html.Replace("__PACK_JSON__", $json)
    $target = Join-Path $ReportsPath "human_review.html"
    [System.IO.File]::WriteAllText((Resolve-Path $ReportsPath).Path + "\human_review.html", $html, [System.Text.UTF8Encoding]::new($false))
    return $target
}

Assert-Command "uv"

$env:UV_CACHE_DIR = Join-Path $RepoRoot ".uv-cache"
$ReportsPath = Join-Path $RepoRoot $ReportDir
$SourcePath = Join-Path $RepoRoot $SourceReport
New-Item -ItemType Directory -Force -Path $ReportsPath | Out-Null

if (-not (Test-Path (Join-Path $ReportsPath "human_eval_pack.json"))) {
    if (-not (Test-Path $SourcePath)) {
        throw "Source report '$SourceReport' does not exist. Run the development benchmark first or pass -SourceReport."
    }
    Write-Step "Generating human blind evaluation pack"
    uv run python -m gspgemma --reports-dir $ReportDir human-eval-pack --source-report $SourceReport --sample-size $SampleSize
}

Write-Step "Building Trace Explorer assets"
uv run python -m gspgemma ui --reports $ReportDir --build-only

Write-Step "Building isolated public review directory"
$PublicPath = Join-Path $ReportsPath "review-public"
New-Item -ItemType Directory -Force -Path $PublicPath | Out-Null
Copy-Item -LiteralPath (Join-Path $ReportsPath "human_eval_pack.json") -Destination $PublicPath -Force
$SourceUi = Join-Path $ReportsPath "ui"
if (Test-Path $SourceUi) {
    Copy-Item -LiteralPath $SourceUi -Destination $PublicPath -Recurse -Force
}
Write-Step "Writing human review page"
$reviewPath = Write-HumanReviewHtml $PublicPath
if ($BuildOnly) {
    Write-Host "Human review page written: $reviewPath" -ForegroundColor Green
    Write-Host "Trace Explorer page written: $(Join-Path $PublicPath 'ui\index.html')" -ForegroundColor Green
    Write-Host "Private answer key remains outside the served directory: $(Join-Path $ReportsPath 'private\human_eval_answer_key.json')" -ForegroundColor Yellow
    exit 0
}

$SelectedPort = Find-FreePort $Port
$url = "http://127.0.0.1:$SelectedPort/human_review.html"
Write-Step "Opening human review UI"
Write-Host "Review URL: $url" -ForegroundColor Green
Write-Host "Trace Explorer: http://127.0.0.1:$SelectedPort/ui/index.html" -ForegroundColor Green
Write-Host "The server exposes only review-public; answer labels remain private." -ForegroundColor Yellow
Write-Host "Press Ctrl+C in this terminal to stop the server." -ForegroundColor Yellow
if (-not $NoBrowser) {
    Start-Process $url
}

uv run python -m http.server $SelectedPort --bind 127.0.0.1 --directory $PublicPath
