from __future__ import annotations

import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def variant_label(reports_dir: Path) -> tuple[str, str]:
    if reports_dir.name.endswith("-es"):
        return ("Español", "es")
    return ("English", "en")


def report_links(link_prefix: str) -> dict[str, str]:
    return {
        "benchmark": f"{link_prefix}benchmark.md",
        "metrics": f"{link_prefix}metrics.json",
        "model_runs": f"{link_prefix}model_runs.jsonl",
        "trace": f"{link_prefix}trace.html",
        "trace_json": f"{link_prefix}trace.json",
        "corpus": f"{link_prefix}corpus_inspection.html",
        "index": f"{link_prefix}index.html",
        "development_deep_audit": f"{link_prefix}REPORT_DEVELOPMENT_SIGNAL_DEEP_AUDIT.md",
        "expected_gap": f"{link_prefix}REPORT_EXPECTED_SUPPORT_GAP_ANALYSIS.md",
        "critical_row_audit": f"{link_prefix}REPORT_CRITICAL_ROW_VISUAL_AUDIT.md",
        "dataset_robustness": f"{link_prefix}REPORT_DATASET_ROBUSTNESS_AUDIT.md",
        "topk_sensitivity": f"{link_prefix}REPORT_TOPK_SENSITIVITY.md",
        "compiled_ablation": f"{link_prefix}REPORT_COMPILED_ABLATION.md",
        "statistical_robustness": f"{link_prefix}REPORT_STATISTICAL_ROBUSTNESS.md",
        "cross_model": f"{link_prefix}REPORT_CROSS_MODEL_GENERALIZATION.md",
        "human_eval": f"{link_prefix}REPORT_HUMAN_BLIND_EVAL.md",
        "semantic_heldout": f"{link_prefix}REPORT_SEMANTIC_HELDOUT_BENCHMARK.md",
        "semantic_repeatability": f"{link_prefix}REPORT_SEMANTIC_REPEATABILITY.md",
        "semantic_router": f"{link_prefix}REPORT_SEMANTIC_ADAPTIVE_ROUTER.md",
        "agentic": f"{link_prefix}REPORT_AGENTIC_GROUNDING_BENCHMARK.md",
        "agentic_metrics": f"{link_prefix}agentic_metrics.json",
        "agentic_model_runs": f"{link_prefix}agentic_model_runs.jsonl",
    }


def load_single_ui_data(
    reports_dir: Path,
    *,
    link_prefix: str = "../",
) -> dict[str, Any]:
    traces_dir = reports_dir / "benchmark_traces"
    benchmark_traces = []
    if traces_dir.exists():
        for path in sorted(traces_dir.glob("*.json")):
            benchmark_traces.append(read_json(path, {}))

    label, locale = variant_label(reports_dir)
    return {
        "label": label,
        "locale": locale,
        "reports_dir": reports_dir.name,
        "metrics": read_json(reports_dir / "metrics.json", {}),
        "comparison": read_json(reports_dir / "trace.json", {}),
        "corpus": read_json(reports_dir / "corpus_inspection.json", {}),
        "dataset_robustness": read_json(reports_dir / "dataset_robustness_audit.json", {}),
        "topk_sensitivity": read_json(reports_dir / "topk_sensitivity.json", {}),
        "compiled_ablation": read_json(reports_dir / "compiled_ablation.json", {}),
        "statistical_robustness": read_json(reports_dir / "statistical_robustness.json", {}),
        "cross_model": read_json(reports_dir / "cross_model_generalization.json", {}),
        "human_eval": read_json(reports_dir / "human_eval_pack.json", {}),
        "semantic_heldout": read_json(
            reports_dir / "semantic_heldout_benchmark.json", {}
        ),
        "semantic_repeatability": read_json(
            reports_dir / "semantic_repeatability.json", {}
        ),
        "semantic_router": read_json(
            reports_dir / "semantic_router_benchmark.json", {}
        ),
        "agentic": read_json(reports_dir / "agentic_metrics.json", {}),
        "benchmark_traces": benchmark_traces,
        "report_links": report_links(link_prefix),
    }


def load_ui_data(reports_dir: Path) -> dict[str, Any]:
    primary = load_single_ui_data(reports_dir)
    variants = [dict(primary)]
    sibling_candidates = []
    if reports_dir.name == "reports":
        sibling_candidates.append(reports_dir.parent / "reports-es")
    elif reports_dir.name == "reports-es":
        sibling_candidates.append(reports_dir.parent / "reports")

    for sibling in sibling_candidates:
        if sibling.exists() and sibling.resolve() != reports_dir.resolve():
            link_prefix = f"../../{sibling.name}/"
            variants.append(load_single_ui_data(sibling, link_prefix=link_prefix))

    data = dict(primary)
    data["variants"] = variants
    return data


def write_ui_assets(reports_dir: Path) -> Path:
    target_dir = reports_dir / "ui"
    target_dir.mkdir(parents=True, exist_ok=True)
    data = load_ui_data(reports_dir)
    html = UI_HTML.replace(
        "__GSPGEMMA_DATA__",
        json.dumps(data, ensure_ascii=False, sort_keys=True),
    )
    target = target_dir / "index.html"
    target.write_text(html, encoding="utf-8")
    return target


def serve_ui(reports_dir: Path, *, host: str, port: int) -> None:
    write_ui_assets(reports_dir)
    handler = partial(SimpleHTTPRequestHandler, directory=str(reports_dir))
    server = ThreadingHTTPServer((host, port), handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


UI_HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>GSP-Gemma Trace Explorer</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #eef2f7;
      --surface: #ffffff;
      --surface-2: #f8fafc;
      --ink: #111827;
      --muted: #64748b;
      --line: #d8dee8;
      --line-strong: #b8c2d0;
      --blue: #2563eb;
      --green: #059669;
      --amber: #b45309;
      --red: #dc2626;
      --nav: #111827;
      --nav-2: #1f2937;
      --shadow: 0 16px 40px rgba(15, 23, 42, 0.08);
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family:
        Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont,
        "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--ink);
    }
    button, select, input {
      font: inherit;
    }
    .app {
      min-height: 100vh;
      display: grid;
      grid-template-columns: 260px minmax(0, 1fr);
    }
    .sidebar {
      background: linear-gradient(180deg, var(--nav), var(--nav-2));
      color: #e5e7eb;
      padding: 22px 18px;
      position: sticky;
      top: 0;
      height: 100vh;
      overflow: auto;
    }
    .brand {
      display: flex;
      gap: 10px;
      align-items: center;
      margin-bottom: 26px;
    }
    .mark {
      width: 32px;
      height: 32px;
      border-radius: 8px;
      display: grid;
      place-items: center;
      background: #22c55e;
      color: #052e16;
      font-weight: 800;
    }
    .brand strong {
      display: block;
      color: white;
      line-height: 1.1;
    }
    .brand span {
      display: block;
      color: #9ca3af;
      font-size: 12px;
      margin-top: 3px;
    }
    .nav-title {
      color: #9ca3af;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      font-size: 11px;
      font-weight: 700;
      margin: 22px 0 10px;
    }
    .nav-link {
      color: #d1d5db;
      text-decoration: none;
      display: flex;
      justify-content: space-between;
      gap: 10px;
      padding: 9px 10px;
      border-radius: 8px;
      font-size: 13px;
    }
    .nav-link:hover {
      background: rgba(255, 255, 255, 0.08);
      color: white;
    }
    .main {
      min-width: 0;
      padding: 22px;
    }
    .topbar {
      display: flex;
      justify-content: space-between;
      gap: 18px;
      align-items: center;
      margin-bottom: 18px;
    }
    h1, h2, h3 {
      margin: 0;
      letter-spacing: 0;
    }
    h1 {
      font-size: 26px;
      line-height: 1.15;
    }
    h2 {
      font-size: 16px;
      margin-bottom: 12px;
    }
    h3 {
      font-size: 13px;
      margin-bottom: 8px;
    }
    .muted {
      color: var(--muted);
      font-size: 13px;
    }
    .toolbar {
      display: flex;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
    }
    select, .search {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: white;
      color: var(--ink);
      padding: 8px 10px;
      min-height: 38px;
      font-size: 13px;
    }
    .grid {
      display: grid;
      gap: 14px;
    }
    .summary-grid {
      grid-template-columns: repeat(3, minmax(0, 1fr));
      margin-bottom: 14px;
    }
    .audit-grid {
      grid-template-columns: repeat(3, minmax(0, 1fr));
      margin-bottom: 14px;
    }
    .audit-card {
      display: grid;
      gap: 8px;
      min-height: 128px;
    }
    .audit-label {
      color: var(--muted);
      font-size: 11px;
      font-weight: 800;
      letter-spacing: 0.08em;
      text-transform: uppercase;
    }
    .audit-value {
      color: var(--ink);
      font-size: 14px;
      font-weight: 700;
      line-height: 1.35;
    }
    .audit-detail {
      color: #475569;
      font-size: 12px;
      line-height: 1.45;
    }
    .audit-link {
      color: var(--blue);
      font-size: 12px;
      font-weight: 700;
      text-decoration: none;
    }
    .audit-link:hover {
      text-decoration: underline;
    }
    .panel {
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
      padding: 16px;
      min-width: 0;
    }
    .metric {
      display: grid;
      gap: 6px;
    }
    .metric-value {
      font-size: 28px;
      font-weight: 800;
      color: var(--ink);
    }
    .mode-grid {
      grid-template-columns: repeat(4, minmax(0, 1fr));
      align-items: start;
    }
    .mode-card {
      min-height: 520px;
      display: flex;
      flex-direction: column;
    }
    .mode-head {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      align-items: center;
      margin-bottom: 12px;
    }
    .mode-name {
      font-weight: 800;
      text-transform: uppercase;
      font-size: 13px;
    }
    .badge {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border-radius: 999px;
      padding: 4px 8px;
      font-size: 12px;
      font-weight: 700;
      border: 1px solid var(--line);
      background: var(--surface-2);
      color: var(--muted);
    }
    .badge.good {
      color: #065f46;
      background: #d1fae5;
      border-color: #a7f3d0;
    }
    .badge.bad {
      color: #991b1b;
      background: #fee2e2;
      border-color: #fecaca;
    }
    .badge.warn {
      color: #92400e;
      background: #fef3c7;
      border-color: #fde68a;
    }
    .tabs {
      display: flex;
      gap: 6px;
      margin-bottom: 10px;
      flex-wrap: wrap;
    }
    .tab {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: white;
      color: var(--muted);
      padding: 7px 9px;
      cursor: pointer;
      font-size: 12px;
      font-weight: 700;
    }
    .tab.active {
      color: white;
      border-color: var(--blue);
      background: var(--blue);
    }
    pre {
      white-space: pre-wrap;
      overflow: auto;
      margin: 0;
      background: #0f172a;
      color: #e5e7eb;
      border-radius: 8px;
      padding: 12px;
      font-size: 12px;
      line-height: 1.5;
      max-height: 420px;
    }
    .row {
      display: grid;
      grid-template-columns: 120px minmax(0, 1fr);
      gap: 10px;
      padding: 8px 0;
      border-bottom: 1px solid var(--line);
      font-size: 13px;
    }
    .row:last-child {
      border-bottom: 0;
    }
    .layout-two {
      grid-template-columns: minmax(0, 1.1fr) minmax(320px, 0.9fr);
      margin-top: 14px;
      align-items: start;
    }
    .chunk-list {
      display: grid;
      gap: 10px;
      max-height: 640px;
      overflow: auto;
      padding-right: 4px;
    }
    .chunk {
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      background: var(--surface-2);
    }
    .chunk strong {
      display: block;
      font-size: 12px;
      margin-bottom: 4px;
    }
    .chunk p {
      margin: 0;
      color: #334155;
      font-size: 12px;
      line-height: 1.45;
    }
    .empty {
      padding: 18px;
      border: 1px dashed var(--line-strong);
      border-radius: 8px;
      color: var(--muted);
      background: var(--surface-2);
    }
    @media (max-width: 1180px) {
      .app { grid-template-columns: 1fr; }
      .sidebar { position: static; height: auto; }
      .summary-grid, .audit-grid, .mode-grid, .layout-two { grid-template-columns: 1fr; }
      .topbar {
        align-items: stretch;
        flex-direction: column;
      }
      .toolbar {
        align-items: stretch;
        flex-direction: column;
      }
      select, .search {
        width: 100%;
      }
    }
  </style>
</head>
<body>
  <div class="app">
    <aside class="sidebar">
      <div class="brand">
        <div class="mark">G</div>
        <div>
          <strong>GSP-Gemma</strong>
          <span>Trace Explorer</span>
        </div>
      </div>
      <div class="nav-title">Reports</div>
      <a id="navBenchmark" class="nav-link" href="../benchmark.md">Benchmark <span>md</span></a>
      <a id="navMetrics" class="nav-link" href="../metrics.json">Metrics <span>json</span></a>
      <a id="navModelRuns" class="nav-link" href="../model_runs.jsonl">
        Model Runs <span>jsonl</span>
      </a>
      <a id="navTrace" class="nav-link" href="../trace.html">Static Trace <span>html</span></a>
      <a id="navCorpus" class="nav-link" href="../corpus_inspection.html">
        Corpus <span>html</span>
      </a>
      <div class="nav-title">Corpus</div>
      <div id="corpusStats" class="muted"></div>
    </aside>

    <main class="main">
      <div class="topbar">
        <div>
          <h1>Trace Explorer</h1>
          <div id="runMeta" class="muted"></div>
        </div>
        <div class="toolbar">
          <select id="variantSelect" aria-label="Language"></select>
          <select id="categoryFilter" aria-label="Category"></select>
          <select id="difficultyFilter" aria-label="Difficulty"></select>
          <select id="modelFilter" aria-label="Model"></select>
          <select id="thinkingFilter" aria-label="Thinking"></select>
          <select id="questionSelect" aria-label="Question"></select>
          <input id="chunkSearch" class="search" type="search" placeholder="Search stored chunks">
        </div>
      </div>

      <section class="grid audit-grid" id="auditPath"></section>
      <section class="grid summary-grid" id="summary"></section>
      <section class="panel" id="developmentAudit"></section>
      <section class="panel" id="robustnessAudit"></section>
      <section class="grid mode-grid" id="modeGrid"></section>

      <section class="grid layout-two">
        <div class="panel">
          <h2 id="evidenceTitle">Retrieved Evidence</h2>
          <div id="evidenceList" class="chunk-list"></div>
        </div>
        <div class="panel">
          <h2 id="chunksTitle">Stored Corpus Chunks</h2>
          <div id="chunkList" class="chunk-list"></div>
        </div>
      </section>
    </main>
  </div>

  <script>
    const DATA = __GSPGEMMA_DATA__;
    const state = {
      variantIndex: 0,
      questionIndex: 0,
      activeTab: {},
      filters: { category: "all", difficulty: "all", model: "all", thinking: "all" },
    };
    const baseModes = ["raw", "rag", "compiled", "graph-compiled"];
    const UI_TEXT = {
      en: {
        appSubtitle: "Trace Explorer",
        reports: "Reports",
        corpus: "Corpus",
        question: "Query",
        db: "DB / Stored Data",
        prompt: "Prompt Sent To Model",
        selected: "Selected benchmark question",
        category: "category",
        difficulty: "difficulty",
        noPrompt: "No prompt available. Run trace or benchmark first.",
        openTraceJson: "Open trace.json",
        openCorpus: "Open corpus inspection",
        openModelRuns: "Open model_runs.jsonl",
        storedDetail: "SQLite-backed corpus inspection and searchable chunks.",
        evidenceTitle: "Retrieved Evidence",
        chunksTitle: "Stored Corpus Chunks",
        noEvidence: "Run gspgemma trace to populate retrieved evidence.",
        noChunks: "No chunks match the current search.",
        searchPlaceholder: "Search stored chunks",
        singleTrace: "Single trace",
        noTrace: "No trace data",
      },
      es: {
        appSubtitle: "Explorador de Trazas",
        reports: "Reportes",
        corpus: "Corpus",
        question: "Consulta",
        db: "BD / Datos Almacenados",
        prompt: "Prompt Enviado Al Modelo",
        selected: "Pregunta de benchmark seleccionada",
        category: "categoría",
        difficulty: "dificultad",
        noPrompt: "No hay prompt disponible. Ejecuta trace o benchmark primero.",
        openTraceJson: "Abrir trace.json",
        openCorpus: "Abrir inspección de corpus",
        openModelRuns: "Abrir model_runs.jsonl",
        storedDetail: "Inspección del corpus en SQLite y chunks buscables.",
        evidenceTitle: "Evidencia Recuperada",
        chunksTitle: "Chunks Almacenados En La BD",
        noEvidence: "Ejecuta gspgemma trace para poblar la evidencia recuperada.",
        noChunks: "Ningún chunk coincide con la búsqueda actual.",
        searchPlaceholder: "Buscar chunks almacenados",
        singleTrace: "Traza única",
        noTrace: "No hay datos de traza",
      },
    };

    function variants() {
      return DATA.variants?.length ? DATA.variants : [DATA];
    }

    function currentData() {
      return variants()[state.variantIndex] || variants()[0];
    }

    function text() {
      return UI_TEXT[currentData().locale || "en"] || UI_TEXT.en;
    }

    function fmt(value) {
      if (value === undefined || value === null || value === "") return "n/a";
      if (typeof value === "number") {
        return Number.isInteger(value) ? String(value) : value.toFixed(3);
      }
      return String(value);
    }

    function escapeHtml(value) {
      return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
    }

    function json(value) {
      return escapeHtml(JSON.stringify(value ?? {}, null, 2));
    }

    function allBenchmarkRows(data = currentData()) {
      const traces = data.benchmark_traces || [];
      if (traces.length) {
        return traces.map((trace) => ({
          id: trace.question_id,
          query: trace.query,
          rows: trace.rows || [],
        }));
      }
      const modeTraces = data.comparison?.mode_traces || [];
      return [{
        id: "trace",
        query: data.comparison?.query || text().singleTrace,
        rows: modeTraces.map((item) => ({
          mode: item.mode,
          query: data.comparison?.query,
          prompt: item.prompt,
          input_context: item.input_context || {},
          evidence_items: data.comparison?.retrieval?.evidence_items || [],
          bundle_snapshot: data.comparison?.bundles || {},
          answer: item.answer?.text,
          citations: item.answer?.citations || [],
          parse_status: item.answer?.parse_status,
          ...item.metrics,
        })),
      }];
    }

    function rowThinkingValue(row) {
      return row.thinking_enabled || row.thinking_enabled_rate > 0 ? "on" : "off";
    }

    function benchmarkRows(data = currentData()) {
      return allBenchmarkRows(data).filter((question) => {
        const rows = question.rows || [];
        if (!rows.length) return true;
        return rows.some((row) => {
          const filters = state.filters;
          return (filters.category === "all" || row.category === filters.category)
            && (filters.difficulty === "all" || row.difficulty === filters.difficulty)
            && (filters.model === "all" || row.model === filters.model)
            && (filters.thinking === "all" || rowThinkingValue(row) === filters.thinking);
        });
      });
    }

    function currentQuestion() {
      return benchmarkRows()[state.questionIndex] || {
        id: "none",
        query: text().noTrace,
        rows: [],
      };
    }

    function renderVariantSelect() {
      const select = document.getElementById("variantSelect");
      select.innerHTML = variants().map((variant, index) => {
        const label = escapeHtml(variant.label || variant.locale || index);
        return `<option value="${index}">${label}</option>`;
      }).join("");
      select.value = String(state.variantIndex);
      select.onchange = () => {
        state.variantIndex = Number(select.value);
        state.questionIndex = 0;
        state.activeTab = {};
        state.activePromptMode = undefined;
        state.filters = { category: "all", difficulty: "all", model: "all", thinking: "all" };
        renderFilterOptions();
        renderQuestionSelect();
        render();
      };
    }

    function renderFilterOptions() {
      const rows = allBenchmarkRows().flatMap((question) => question.rows || []);
      const categories = [...new Set(rows.map((row) => row.category || "uncategorized"))];
      const difficulties = [...new Set(rows.map((row) => row.difficulty || "unspecified"))];
      const models = [...new Set(rows.map((row) => row.model || "unknown"))];
      const thinkingModes = [...new Set(rows.map(rowThinkingValue))];
      const configs = [
        ["categoryFilter", "category", ["all", ...categories]],
        ["difficultyFilter", "difficulty", ["all", ...difficulties]],
        ["modelFilter", "model", ["all", ...models]],
        ["thinkingFilter", "thinking", ["all", ...thinkingModes]],
      ];
      configs.forEach(([elementId, key, values]) => {
        const select = document.getElementById(elementId);
        select.innerHTML = values.map((value) => {
          return `<option value="${escapeHtml(value)}">${escapeHtml(value)}</option>`;
        }).join("");
        select.value = state.filters[key] || "all";
        select.onchange = () => {
          state.filters[key] = select.value;
          state.questionIndex = 0;
          renderQuestionSelect();
          render();
        };
      });
    }

    function renderQuestionSelect() {
      const select = document.getElementById("questionSelect");
      select.innerHTML = benchmarkRows().map((question, index) => {
        const category = question.rows[0]?.category || "uncategorized";
        return [
          `<option value="${index}">`,
          `${escapeHtml(question.id)} [${escapeHtml(category)}] - `,
          escapeHtml(question.query),
          "</option>",
        ].join("");
      }).join("");
      select.value = String(state.questionIndex);
      select.onchange = () => {
        state.questionIndex = Number(select.value);
        render();
      };
    }

    function metricBadge(value, invert = false) {
      const numeric = Number(value || 0);
      const good = invert ? numeric === 0 : numeric >= 1;
      const cls = good ? "good" : numeric > 0 ? "warn" : "bad";
      return `<span class="badge ${cls}">${fmt(value)}</span>`;
    }

    function unitCoverageDisplay(row) {
      if (!row || row.mode === "raw" || row.mode === "rag") return "N/A";
      return fmt(row.answer_unit_coverage_rate);
    }

    function modesForQuestion(question) {
      const rowModes = [...new Set((question.rows || []).map((row) => row.mode))];
      if (rowModes.includes("agent-rag")) return ["agent-rag", "agent-gsp"];
      if (rowModes.includes("auto")) return ["rag", "auto"];
      const ordered = baseModes.filter((mode) => rowModes.includes(mode));
      const additional = rowModes.filter((mode) => !baseModes.includes(mode));
      return [...ordered, ...additional];
    }

    function renderSummary(question) {
      const metrics = currentData().metrics?.metrics || {};
      document.getElementById("summary").innerHTML = modesForQuestion(question).map((mode) => {
        const row = question.rows.find((item) => item.mode === mode) || {};
        const aggregate = metrics[mode] || {};
        const citation = row.citation_validity ?? aggregate.citation_validity;
        const unsupported = row.unsupported_claim_rate ?? aggregate.unsupported_claim_rate;
        const compression =
          row.context_compression_ratio ?? aggregate.context_compression_ratio;
        return `<div class="panel metric">
          <span class="muted">${mode.toUpperCase()}</span>
          <span class="metric-value">${fmt(citation)}</span>
          <span class="muted">citation validity</span>
          <div class="row"><span>Unsupported</span><strong>${fmt(unsupported)}</strong></div>
          <div class="row"><span>Compression</span><strong>${fmt(compression)}</strong></div>
          <div class="row">
            <span>answer units</span><strong>${unitCoverageDisplay(row)}</strong>
          </div>
        </div>`;
      }).join("");
    }

    function developmentPairs() {
      return benchmarkRows().map((question) => {
        const rag = question.rows.find((row) => row.mode === "rag") || {};
        const compiled = question.rows.find((row) => row.mode === "compiled") || {};
        const delta = Number(compiled.quality_score || 0) - Number(rag.quality_score || 0);
        const winner = delta > 0 ? "compiled" : delta < 0 ? "rag" : "tie";
        return {
          id: question.id,
          query: question.query,
          development_type:
            compiled.development_type || rag.development_type || "not_applicable",
          winner,
          delta,
          rag,
          compiled,
        };
      }).filter((pair) => (
        pair.rag.category === "development" || pair.compiled.category === "development"
      ));
    }

    function renderDevelopmentAudit() {
      const links = currentData().report_links || {};
      const pairs = developmentPairs();
      const counts = {};
      pairs.forEach((pair) => {
        counts[pair.development_type] = counts[pair.development_type]
          || { compiled: 0, rag: 0, tie: 0 };
        counts[pair.development_type][pair.winner] += 1;
      });
      const critical = pairs.filter((pair) => pair.winner !== "compiled");
      const typeRows = Object.entries(counts).sort().map(([name, item]) => {
        return `<tr>
          <td>${escapeHtml(name)}</td>
          <td>${item.compiled}</td>
          <td>${item.rag}</td>
          <td>${item.tie}</td>
        </tr>`;
      }).join("");
      const criticalRows = critical.length ? critical.map((pair) => {
        const missed = (pair.compiled.missed_expected_claims || [])
          .map((item) => item.reason)
          .filter(Boolean)
          .join(", ") || "none";
        return `<tr>
          <td>${escapeHtml(pair.id)}</td>
          <td>${escapeHtml(pair.development_type)}</td>
          <td>${escapeHtml(pair.winner)}</td>
          <td>${fmt(pair.delta)}</td>
          <td>${escapeHtml(missed)}</td>
        </tr>`;
      }).join("") : `<tr><td colspan="5">No critical rows in current filters.</td></tr>`;
      const deepAuditLink = links.development_deep_audit
        || "../REPORT_DEVELOPMENT_SIGNAL_DEEP_AUDIT.md";
      const gapAnalysisLink = links.expected_gap
        || "../REPORT_EXPECTED_SUPPORT_GAP_ANALYSIS.md";
      const criticalAuditLink = links.critical_row_audit
        || "../REPORT_CRITICAL_ROW_VISUAL_AUDIT.md";
      document.getElementById("developmentAudit").innerHTML = `
        <h2>Development Audit</h2>
        <p class="muted">
          answer units: N/A for RAG because RAG does not emit an executable answer plan.
          graph-compiled is not part of the current headline claim.
        </p>
        <div class="audit-detail">
          <a
            class="audit-link"
            href="${escapeHtml(deepAuditLink)}"
          >
            Development deep audit
          </a>
          <a
            class="audit-link"
            href="${escapeHtml(gapAnalysisLink)}"
          >
            Expected support gap
          </a>
          <a
            class="audit-link"
            href="${escapeHtml(criticalAuditLink)}"
          >
            Critical row audit
          </a>
        </div>
        <h3>Wins by development_type</h3>
        <table>
          <thead><tr><th>development_type</th><th>compiled</th><th>rag</th><th>tie</th></tr></thead>
          <tbody>${typeRows || `<tr><td colspan="4">No development rows.</td></tr>`}</tbody>
        </table>
        <h3>Critical Rows</h3>
        <table>
          <thead>
            <tr>
              <th>question</th><th>development_type</th><th>winner</th>
              <th>delta</th><th>missed reasons</th>
            </tr>
          </thead>
          <tbody>${criticalRows}</tbody>
        </table>
      `;
    }

    function renderRobustnessAudit() {
      const data = currentData();
      const links = data.report_links || {};
      const dataset = data.dataset_robustness || {};
      const topk = data.topk_sensitivity || {};
      const ablation = data.compiled_ablation || {};
      const stats = data.statistical_robustness || {};
      const cross = data.cross_model || {};
      const human = data.human_eval || {};
      const semantic = data.semantic_heldout || {};
      const repeatability = data.semantic_repeatability || {};
      const router = data.semantic_router || {};
      const agentic = data.agentic || {};
      const semanticContent = semantic.paired_metrics?.quality_content || {};
      const semanticWins = semantic.wins_ties_losses || {};
      const semanticClaimReady = semantic.verdict?.public_claim_ready
        ?? semantic.public_claim_ready
        ?? false;
      const repeatContent = repeatability.e2b?.question_mean_metrics?.quality_content
        || {};
      const topkRows = (topk.runs || []).slice(0, 8).map((run) => {
        const rag = run.metrics?.rag || {};
        const compiled = run.metrics?.compiled || {};
        const delta = Number(compiled.quality_score || 0) - Number(rag.quality_score || 0);
        return `<tr>
          <td>${escapeHtml(run.model || "unknown")}</td>
          <td>${escapeHtml(String(run.top_k))}</td>
          <td>${fmt(rag.quality_score)}</td>
          <td>${fmt(compiled.quality_score)}</td>
          <td>${fmt(delta)}</td>
        </tr>`;
      }).join("");
      const ablationRows = Object.entries(ablation.metrics || {}).map(([name, metrics]) => {
        return `<tr>
          <td>${escapeHtml(name)}</td>
          <td>${fmt(metrics.quality_score)}</td>
          <td>${fmt(metrics.claim_support_rate)}</td>
          <td>${fmt(metrics.unsupported_claim_rate)}</td>
        </tr>`;
      }).join("");
      const combined = stats.combined?.quality_score || {};
      const robustLinks = [
        ["Dataset", links.dataset_robustness],
        ["Top-k", links.topk_sensitivity],
        ["Ablation", links.compiled_ablation],
        ["Stats", links.statistical_robustness],
        ["Cross-model", links.cross_model],
        ["Human eval", links.human_eval],
        ["Semantic held-out", links.semantic_heldout],
        ["Repeatability", links.semantic_repeatability],
        ["Adaptive router", links.semantic_router],
        ["Agentic grounding", links.agentic],
      ].map(([label, href]) => {
        return `<a class="audit-link" href="${escapeHtml(href || "#")}">${escapeHtml(label)}</a>`;
      }).join("");
      document.getElementById("robustnessAudit").innerHTML = `
        <h2>Robustness</h2>
        <p class="muted">
          Public narrative: factual QA remains separate from development/planning.
          graph-compiled is not part of the current robustness claim.
        </p>
        <div class="audit-detail">${robustLinks}</div>
        <h3>Held-out Semantic Signal</h3>
        <div class="summary-grid">
          <div class="metric">
            <span class="muted">integrity / publication gate</span>
            <span class="metric-value">
              ${escapeHtml(semantic.status || "pending")}
            </span>
            <span class="muted">
              ${semanticClaimReady ? "claim-ready" : "not claim-ready"}
            </span>
          </div>
          <div class="metric">
            <span class="muted">reserved pairs</span>
            <span class="metric-value">${fmt(semantic.paired_count)}</span>
            <span class="muted">expected ${fmt(semantic.expected_pairs)}</span>
          </div>
          <div class="metric">
            <span class="muted">content-quality delta</span>
            <span class="metric-value">${fmt(semanticContent.mean)}</span>
            <span class="muted">
              95% CI ${fmt(semanticContent.ci_low)} to ${fmt(semanticContent.ci_high)}
            </span>
          </div>
          <div class="metric">
            <span class="muted">content wins / ties / losses</span>
            <span class="metric-value">
              ${fmt(semanticWins.compiled_wins)} / ${fmt(semanticWins.ties)} /
              ${fmt(semanticWins.rag_wins)}
            </span>
            <span class="muted">compiled against RAG</span>
          </div>
        </div>
        <h3>Repeatability Signal</h3>
        <div class="summary-grid">
          <div class="metric">
            <span class="muted">repeatability gate</span>
            <span class="metric-value">
              ${repeatability.verdict?.repeatability_gate_pass ? "pass" : "pending"}
            </span>
            <span class="muted">hierarchical question bootstrap</span>
          </div>
          <div class="metric">
            <span class="muted">E2B runs / questions</span>
            <span class="metric-value">
              ${fmt(repeatability.e2b?.run_count)} /
              ${fmt(repeatability.e2b?.question_count)}
            </span>
            <span class="muted">same frozen inputs</span>
          </div>
          <div class="metric">
            <span class="muted">repeated content delta</span>
            <span class="metric-value">${fmt(repeatContent.mean)}</span>
            <span class="muted">
              95% CI ${fmt(repeatContent.ci_low)} to ${fmt(repeatContent.ci_high)}
            </span>
          </div>
        </div>
        <h3>Adaptive Router Signal</h3>
        <div class="summary-grid">
          <div class="metric">
            <span class="muted">operational gate</span>
            <span class="metric-value">
              ${router.verdict?.operational_gate_pass ? "pass" : "pending"}
            </span>
            <span class="muted">decision made before generation</span>
          </div>
          <div class="metric">
            <span class="muted">RAG / compiled routes</span>
            <span class="metric-value">
              ${fmt(router.route_summary?.selected_mode_counts?.rag)} /
              ${fmt(router.route_summary?.selected_mode_counts?.compiled)}
            </span>
            <span class="muted">selected without answer or gold metrics</span>
          </div>
          <div class="metric">
            <span class="muted">content-quality delta</span>
            <span class="metric-value">
              ${fmt(router.paired_metrics?.quality_content?.mean)}
            </span>
            <span class="muted">
              public claim ${router.verdict?.public_router_claim_ready ? "ready" : "not ready"}
            </span>
          </div>
          <div class="metric">
            <span class="muted">mean compile/project cost</span>
            <span class="metric-value">
              ${fmt(router.route_summary?.mean_compilation_cost_ms)} ms
            </span>
            <span class="muted">included in auto latency</span>
          </div>
        </div>
        <h3>Agentic Environment Grounding</h3>
        <div class="summary-grid">
          <div class="metric">
            <span class="muted">operational / publication gate</span>
            <span class="metric-value">
              ${agentic.verdict?.operational_gate_pass ? "pass" : "pending"} /
              ${agentic.verdict?.publication_gate_pass ? "pass" : "pending"}
            </span>
            <span class="muted">typed actions, deterministic simulator</span>
          </div>
          <div class="metric">
            <span class="muted">task success: RAG / GSP</span>
            <span class="metric-value">
              ${fmt(agentic.metrics?.["agent-rag"]?.task_success_rate)} /
              ${fmt(agentic.metrics?.["agent-gsp"]?.task_success_rate)}
            </span>
            <span class="muted">
              delta ${fmt(agentic.paired_metrics?.task_success_rate?.mean)}
            </span>
          </div>
          <div class="metric">
            <span class="muted">prompt tokens: RAG / GSP</span>
            <span class="metric-value">
              ${fmt(agentic.metrics?.["agent-rag"]?.prompt_token_count)} /
              ${fmt(agentic.metrics?.["agent-gsp"]?.prompt_token_count)}
            </span>
            <span class="muted">provider-reported tokens</span>
          </div>
          <div class="metric">
            <span class="muted">latency ms: RAG / GSP</span>
            <span class="metric-value">
              ${fmt(agentic.metrics?.["agent-rag"]?.pipeline_latency_ms)} /
              ${fmt(agentic.metrics?.["agent-gsp"]?.pipeline_latency_ms)}
            </span>
            <span class="muted">includes deterministic compilation for GSP</span>
          </div>
        </div>
        <div class="summary-grid">
          <div class="metric">
            <span class="muted">dataset rows</span>
            <span class="metric-value">${fmt(dataset.implemented_total)}</span>
            <span class="muted">
              target exact distribution: ${fmt(dataset.exact_distribution_total)}
            </span>
          </div>
          <div class="metric">
            <span class="muted">bootstrap quality delta</span>
            <span class="metric-value">${fmt(combined.mean)}</span>
            <span class="muted">CI ${fmt(combined.ci_low)} to ${fmt(combined.ci_high)}</span>
          </div>
          <div class="metric">
            <span class="muted">cross-model</span>
            <span class="metric-value">${escapeHtml(cross.conclusion || "pending")}</span>
            <span class="muted">
              ${(cross.families_with_compiled_win || []).join(", ")
                || "no external signal yet"}
            </span>
          </div>
          <div class="metric">
            <span class="muted">human eval pairs</span>
            <span class="metric-value">${fmt(human.checked_count)}</span>
            <span class="muted">blind A/B package</span>
          </div>
        </div>
        <h3>Top-k sensitivity</h3>
        <table>
          <thead>
            <tr>
              <th>model</th><th>top_k</th><th>rag quality</th>
              <th>compiled quality</th><th>delta</th>
            </tr>
          </thead>
          <tbody>
            ${topkRows
              || `<tr><td colspan="5">Run robustness-topk to populate this panel.</td></tr>`}
          </tbody>
        </table>
        <h3>Ablations</h3>
        <table>
          <thead>
            <tr><th>variant</th><th>quality</th><th>claim support</th><th>unsupported</th></tr>
          </thead>
          <tbody>
            ${ablationRows
              || `<tr><td colspan="4">Run robustness-ablation to populate this panel.</td></tr>`}
          </tbody>
        </table>
      `;
    }

    function selectedPrompt(question) {
      const preferred = state.activePromptMode || "compiled";
      const row = question.rows.find((item) => item.mode === preferred)
        || question.rows.find((item) => item.mode === "compiled")
        || question.rows[0]
        || {};
      return {
        mode: row.mode || preferred,
        prompt: row.prompt || "",
      };
    }

    function renderAuditPath(question) {
      const data = currentData();
      const labels = text();
      const links = data.report_links || {};
      const promptInfo = selectedPrompt(question);
      const promptPreview = promptInfo.prompt
        ? `${promptInfo.prompt.slice(0, 220)}${promptInfo.prompt.length > 220 ? "..." : ""}`
        : labels.noPrompt;
      document.getElementById("auditPath").innerHTML = `
        <div class="panel audit-card">
          <div class="audit-label">${escapeHtml(labels.question)}</div>
          <div class="audit-value">${escapeHtml(question.query)}</div>
          <div class="audit-detail">
            ${escapeHtml(labels.selected)}: ${escapeHtml(question.id)}
            | ${escapeHtml(labels.category)}:
            ${escapeHtml(question.rows[0]?.category || "uncategorized")}
            | ${escapeHtml(labels.difficulty)}:
            ${escapeHtml(question.rows[0]?.difficulty || "unspecified")}
          </div>
          <a class="audit-link" href="${escapeHtml(links.trace_json || "../trace.json")}">
            ${escapeHtml(labels.openTraceJson)}
          </a>
        </div>
        <div class="panel audit-card">
          <div class="audit-label">${escapeHtml(labels.db)}</div>
          <div class="audit-value">
            ${fmt(data.corpus?.document_count || 0)} documents /
            ${fmt(data.corpus?.chunk_count || 0)} chunks
          </div>
          <div class="audit-detail">${escapeHtml(labels.storedDetail)}</div>
          <a
            class="audit-link"
            href="${escapeHtml(links.corpus || "../corpus_inspection.html")}"
          >
            ${escapeHtml(labels.openCorpus)}
          </a>
        </div>
        <div class="panel audit-card">
          <div class="audit-label">${escapeHtml(labels.prompt)}</div>
          <div class="audit-value">${escapeHtml((promptInfo.mode || "").toUpperCase())}</div>
          <div class="audit-detail">${escapeHtml(promptPreview)}</div>
          <a
            class="audit-link"
            href="${escapeHtml(links.model_runs || "../model_runs.jsonl")}"
          >
            ${escapeHtml(labels.openModelRuns)}
          </a>
        </div>
      `;
    }

    function tabContent(row, tab) {
      if (tab === "prompt") return `<pre>${escapeHtml(row.prompt || "")}</pre>`;
      if (tab === "context") return `<pre>${json(row.input_context || {})}</pre>`;
      if (tab === "evidence") return `<pre>${json(row.evidence_items || [])}</pre>`;
      if (tab === "bundles") return `<pre>${json(row.bundle_snapshot || {})}</pre>`;
      if (tab === "answer") {
        return `<pre>${json({
          answer: row.answer,
          primary_answer_before_finalization: row.primary_answer_before_finalization || null,
          citations: row.citations || [],
          unsupported_claims: row.unsupported_claims || [],
          parse_status: row.parse_status,
          provider: row.provider,
          model: row.model,
          prompt_fallback_attempt: row.prompt_fallback_attempt || {},
        })}</pre>`;
      }
      if (tab === "plan") {
        const taskProjection = row.bundle_snapshot?.task_projection_bundle || {};
        const profile = taskProjection.profile || {};
        const answerPlan = profile.answer_plan || {};
        return `<pre>${json({
          answer_plan: answerPlan,
          question_slots: answerPlan.question_slots || [],
          coverage_matrix: answerPlan.coverage_matrix || [],
          answer_units: profile.answer_units || [],
          answer_contract: profile.answer_contract || {},
          answer_skeleton: profile.answer_skeleton || {},
          compiled_finalization: row.compiled_finalization || {},
          primary_answer_before_finalization:
            row.primary_answer_before_finalization || null,
          post_answer_verification: row.post_answer_verification || {},
        })}</pre>`;
      }
      if (tab === "repair") {
        return `<pre>${json({
          primary_answer: {
            answer: row.answer,
            answer_before_finalization:
              row.primary_answer_before_finalization || null,
            citations: row.citations || [],
            unsupported_claims: row.unsupported_claims || [],
            answer_unit_coverage_rate: row.answer_unit_coverage_rate,
            verifier_status: row.post_answer_verification?.status,
          },
          missing_units: row.post_answer_verification?.uncovered_units || [],
          repair_prompt: row.model_repair_attempt?.prompt || null,
          deterministic_repair_attempt: row.repair_attempt || {},
          model_repair_attempt: row.model_repair_attempt || {},
          before_after: {
            primary_unit_coverage: row.answer_unit_coverage_rate,
            deterministic_repair_unit_coverage: row.repair_candidate_unit_coverage_rate,
            model_repair_unit_coverage: row.model_repair_candidate_unit_coverage_rate,
            verifier_status: row.post_answer_verification?.status,
            model_repair_status: row.model_repair_attempt?.status,
            citations_added: (row.model_repair_attempt?.candidate_answer?.citations || [])
              .filter((item) => !(row.citations || []).includes(item)),
          },
        })}</pre>`;
      }
      if (tab === "metrics") {
        return `<pre>${json({
          agentic_task_success_rate: row.task_success_rate,
          agentic_valid_action_rate: row.valid_action_rate,
          agentic_environment_grounding_rate: row.environment_grounding_rate,
          agentic_precondition_violation_rate: row.precondition_violation_rate,
          agentic_policy_violation_rate: row.policy_violation_rate,
          agentic_unsupported_action_rate: row.unsupported_action_rate,
          agentic_dependency_order_accuracy: row.dependency_order_accuracy,
          agentic_provenance_completeness: row.provenance_completeness,
          compiled_route_diagnostic: row.compiled_route_diagnostic || null,
          legacy_context_token_estimate: row.input_token_count,
          provider_prompt_token_count: row.prompt_token_count ?? row.prompt_eval_count,
          provider_output_token_count: row.output_token_count ?? row.eval_count,
          provider_total_model_token_count: row.total_model_token_count,
          context_token_estimate: row.complexity_profile?.context_tokens,
          citation_id_validity: row.citation_id_validity,
          citation_validity: row.citation_validity,
          claim_support_rate: row.claim_support_rate,
          unsupported_claim_rate: row.unsupported_claim_rate,
          answer_relevance: row.answer_relevance,
          context_compression_ratio: row.context_compression_ratio,
          contradiction_cluster_count: row.contradiction_cluster_count,
          version_conflict_summary: row.version_conflict_summary || {},
          latency_ms: row.latency_ms,
          pipeline_timings_ms: row.pipeline_timings_ms || {},
          quality_per_1k_total_model_tokens: row.quality_per_1k_total_model_tokens,
          valid_json_rate: row.valid_json_rate,
          abstention_rate: row.abstention_rate,
          quality_score: row.quality_score,
          certainty_score: row.certainty_score,
          complexity_score: row.complexity_score,
          answer_unit_coverage_rate: row.answer_unit_coverage_rate,
          post_answer_verifier_pass_rate: row.post_answer_verifier_pass_rate,
          repair_needed_rate: row.repair_needed_rate,
          repair_candidate_unit_coverage_rate: row.repair_candidate_unit_coverage_rate,
          model_repair_run_rate: row.model_repair_run_rate,
          model_repair_candidate_unit_coverage_rate: row.model_repair_candidate_unit_coverage_rate,
          graph_route_recommended: row.graph_route_recommended,
          route_reason: row.route_reason,
          route_label: row.route_label,
          expected_claim_coverage: row.expected_claim_coverage,
          expected_claim_support_rate: row.expected_claim_support_rate,
          missed_expected_claim_count: row.missed_expected_claim_count,
          extra_claim_rate: row.extra_claim_rate,
          abstention_correctness: row.abstention_correctness,
          supported_claims_per_100_input_tokens:
            row.supported_claims_per_100_input_tokens,
          answer_quality_per_input_token: row.answer_quality_per_input_token,
          noise_filtering_gain: row.noise_filtering_gain,
          prompt_workload_score: row.prompt_workload_score,
          direct_answer_rate: row.direct_answer_rate,
          small_model_efficiency_score: row.small_model_efficiency_score,
          semantic_support_similarity: row.semantic_support_similarity,
          thinking_enabled_rate: row.thinking_enabled_rate,
          thinking_tokens_estimate: row.thinking_tokens_estimate,
          thinking_overhead_ratio: row.thinking_overhead_ratio,
          thinking_quality_gain: row.thinking_quality_gain,
          graph_node_recall: row.graph_node_recall,
          graph_edge_support_rate: row.graph_edge_support_rate,
          path_coverage: row.path_coverage,
          multi_hop_path_success: row.multi_hop_path_success,
          quality_per_1k_input_tokens: row.quality_per_1k_input_tokens,
          hard_question_retention: row.hard_question_retention,
          contradiction_surface_rate: row.contradiction_surface_rate,
          complexity_profile: row.complexity_profile || {},
        })}</pre>`;
      }
      if (tab === "claims") {
        return `<pre>${json({
          coverage_summary: row.coverage_summary || {},
          claim_cards: row.claim_cards || [],
          expected_claim_details: row.expected_claim_details || [],
          missed_expected_claims: row.missed_expected_claims || [],
          unsupported_claims: row.unsupported_claims || [],
        })}</pre>`;
      }
      if (tab === "selection") {
        const log = row.selection_decision_log || {};
        const decisions = log.decisions || [];
        const selected = decisions.filter((item) => item.decision === "selected");
        const rejected = decisions.filter((item) => item.decision === "rejected");
        const rejectedWithObligations = rejected.filter((item) => {
          return (item.obligation_matches || []).length > 0;
        });
        const obligationCounts = {};
        rejectedWithObligations.forEach((item) => {
          (item.obligation_matches || []).forEach((obligation) => {
            obligationCounts[obligation] = (obligationCounts[obligation] || 0) + 1;
          });
        });
        return `<pre>${json({
          summary: {
            version: log.version || "missing",
            candidate_count: log.candidate_count || 0,
            selected_count: log.selected_count || 0,
            rejected_count: log.rejected_count || 0,
            limit: log.limit || 0,
            rejection_counts: log.rejection_counts || {},
            rejected_with_obligation_matches: rejectedWithObligations.length,
            rejected_obligation_counts: obligationCounts,
            scoring_semantics: log.scoring_semantics || {},
            sufficiency_gate: row.compiled_sufficiency_gate || {},
          },
          selection_steps: log.selection_steps || [],
          selected_decisions: selected,
          rejected_decisions: rejected,
        })}</pre>`;
      }
      if (tab === "semantic") {
        const taskProjection = row.bundle_snapshot?.task_projection_bundle || {};
        const reasoningPacket = row.reasoning_packet
          || taskProjection.profile?.reasoning_packet
          || {};
        return `<pre>${json({
          reasoning_contract: reasoningPacket.reasoning_contract || {},
          selected_facts: reasoningPacket.facts || [],
          typed_relations: reasoningPacket.relations || [],
          missing_support: reasoningPacket.gaps || [],
          proposition_selection: reasoningPacket.selection || {},
          compiled_sufficiency_gate: row.compiled_sufficiency_gate || {},
          citation_alias_resolution: row.citation_alias_resolution || {},
          deterministic_support_audit: row.deterministic_support_audit || {},
        })}</pre>`;
      }
      if (tab === "version") {
        return `<pre>${json({
          version_conflict_summary: row.version_conflict_summary || {},
          contradiction_cluster_count: row.contradiction_cluster_count,
          contradiction_surface_rate: row.contradiction_surface_rate,
          route_reason: row.route_reason || {},
        })}</pre>`;
      }
      if (tab === "routing") {
        return `<pre>${json({
          router_selected_mode: row.router_selected_mode,
          route_label: row.route_label,
          route_reason: row.route_reason || {},
          pre_generation_utility: row.pre_generation_utility || {},
          routing_decided_before_generation: row.routing_decided_before_generation,
          routing_latency_ms: row.routing_latency_ms,
          pipeline_timings_ms: row.pipeline_timings_ms || {},
        })}</pre>`;
      }
      if (tab === "agentic") {
        return `<pre>${json({
          environment_snapshot: row.environment_snapshot || {},
          typed_tool_profile: row.tool_profile || {},
          compiled_action_program:
            row.task_projection_bundle?.profile?.agentic_action_program || null,
          primary_model_proposal: row.primary_proposal || null,
          deterministic_finalization: row.deterministic_finalization || null,
          final_proposal: row.proposal || {},
          deterministic_simulation: row.simulation || {},
          post_hoc_gold_evaluation: row.gold_evaluation || {},
          uses_gold_during_generation: row.uses_gold_during_generation,
        })}</pre>`;
      }
      if (tab === "graph") {
        return `<pre>${json(row.graph_task_packet || {})}</pre>`;
      }
      return `<pre>${json(row.raw_provider_response || row)}</pre>`;
    }

    function renderModeGrid(question) {
      const availableModes = modesForQuestion(question);
      document.getElementById("modeGrid").innerHTML = availableModes.map((mode) => {
      const row = question.rows.find((item) => item.mode === mode) || { mode };
        const tab = state.activeTab[mode] || "prompt";
        const tabNames = mode.startsWith("agent-")
          ? ["agentic", "prompt", "evidence", "bundles", "metrics", "raw"]
          : mode === "auto"
          ? [
              "routing",
              "prompt",
              "context",
              "evidence",
              "bundles",
              "answer",
              "plan",
              "claims",
              "selection",
              "semantic",
              "version",
              "metrics",
              "raw",
            ]
          : mode === "graph-compiled"
          ? [
              "prompt",
              "context",
              "evidence",
              "bundles",
              "answer",
              "plan",
              "repair",
              "graph",
              "claims",
              "selection",
              "semantic",
              "version",
              "metrics",
              "raw",
            ]
          : [
              "prompt",
              "context",
              "evidence",
              "bundles",
              "answer",
              "plan",
              "repair",
              "claims",
              "selection",
              "semantic",
              "version",
              "metrics",
              "raw",
            ];
        const tabs = tabNames.map((item) => {
          const active = tab === item ? "active" : "";
          return [
            `<button class="tab ${active}" data-mode="${mode}" data-tab="${item}">`,
            item,
            "</button>",
          ].join("");
        }).join("");
        return `<article class="panel mode-card">
          <div class="mode-head">
            <span class="mode-name">${escapeHtml(mode)}</span>
            ${metricBadge(row.unsupported_claim_rate, true)}
          </div>
          <div class="tabs">${tabs}</div>
          <div>${tabContent(row, tab)}</div>
        </article>`;
      }).join("");
      document.querySelectorAll(".tab").forEach((button) => {
        button.addEventListener("click", () => {
          state.activeTab[button.dataset.mode] = button.dataset.tab;
          if (button.dataset.tab === "prompt") {
            state.activePromptMode = button.dataset.mode;
          }
          render();
        });
      });
    }

    function renderEvidence(question = currentQuestion()) {
      const evidence = question.rows?.find((row) => row.evidence_items?.length)?.evidence_items
        || currentData().comparison?.retrieval?.evidence_items
        || [];
      document.getElementById("evidenceList").innerHTML = evidence.length ? evidence.map((item) => {
        return `<div class="chunk">
          <strong>${escapeHtml(item.evidence_id)}</strong>
          <p>${escapeHtml(item.text)}</p>
          <div class="muted">${escapeHtml(item.chunk_id)} | sparse=${fmt(item.scores?.sparse)}</div>
        </div>`;
      }).join("") : `<div class="empty">${escapeHtml(text().noEvidence)}</div>`;
    }

    function renderChunks() {
      const query = document.getElementById("chunkSearch").value.toLowerCase();
      const chunks = currentData().corpus?.chunks || [];
      const visible = chunks.filter((chunk) => {
        const haystack = `${chunk.chunk_id} ${chunk.text} ${chunk.title}`.toLowerCase();
        return !query || haystack.includes(query);
      }).slice(0, 80);
      document.getElementById("chunkList").innerHTML = visible.length ? visible.map((chunk) => {
        const section = escapeHtml((chunk.section_path || []).join(" > "));
        return `<div class="chunk">
          <strong>${escapeHtml(chunk.chunk_id)}</strong>
          <p>${escapeHtml(chunk.text)}</p>
          <div class="muted">${escapeHtml(chunk.doc_id)} | ${section}</div>
        </div>`;
      }).join("") : `<div class="empty">${escapeHtml(text().noChunks)}</div>`;
    }

    function renderMeta() {
      const data = currentData();
      const links = data.report_links || {};
      const provider = data.agentic?.provider || data.metrics?.provider
        || data.comparison?.provider || "unknown";
      const model = data.agentic?.model || data.metrics?.model
        || data.comparison?.model || "unknown";
      const rows = data.agentic?.checked_count || data.metrics?.checked_count || 0;
      document.getElementById("runMeta").textContent =
        `language=${data.label || data.locale} provider=${provider} model=${model} rows=${rows}`;
      document.getElementById("corpusStats").textContent =
        `${data.corpus?.document_count || 0} documents / ${data.corpus?.chunk_count || 0} chunks`;
      document.getElementById("chunkSearch").placeholder = text().searchPlaceholder;
      document.getElementById("evidenceTitle").textContent = text().evidenceTitle;
      document.getElementById("chunksTitle").textContent = text().chunksTitle;
      document.getElementById("navBenchmark").href = data.agentic?.checked_count
        ? links.agentic : (links.benchmark || "../benchmark.md");
      document.getElementById("navMetrics").href = data.agentic?.checked_count
        ? links.agentic_metrics : (links.metrics || "../metrics.json");
      document.getElementById("navModelRuns").href = data.agentic?.checked_count
        ? links.agentic_model_runs : (links.model_runs || "../model_runs.jsonl");
      document.getElementById("navTrace").href = links.trace || "../trace.html";
      document.getElementById("navCorpus").href = links.corpus || "../corpus_inspection.html";
    }

    function render() {
      const question = currentQuestion();
      renderMeta();
      renderAuditPath(question);
      renderSummary(question);
      renderDevelopmentAudit();
      renderRobustnessAudit();
      renderModeGrid(question);
      renderEvidence(question);
      renderChunks();
    }

    document.getElementById("chunkSearch").addEventListener("input", renderChunks);
    renderVariantSelect();
    renderFilterOptions();
    renderQuestionSelect();
    render();
  </script>
</body>
</html>
"""
