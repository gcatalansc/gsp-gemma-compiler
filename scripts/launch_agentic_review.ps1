param(
    [string]$ReportDir = "reports-agentic-heldout-e2b-v1",
    [int]$Port = 7880,
    [switch]$BuildOnly,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $ScriptDir
Set-Location $RepoRoot

function Test-PortFree([int]$CandidatePort) {
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $CandidatePort)
    try {
        $listener.Start()
        return $true
    } catch {
        return $false
    } finally {
        $listener.Stop()
    }
}

function Find-FreePort([int]$StartPort) {
    for ($candidate = $StartPort; $candidate -le ($StartPort + 30); $candidate++) {
        if (Test-PortFree $candidate) { return $candidate }
    }
    throw "No se encontró un puerto local libre entre $StartPort y $($StartPort + 30)."
}

function Get-Sha256([string]$Value) {
    $bytes = [Text.Encoding]::UTF8.GetBytes($Value)
    $algorithm = [Security.Cryptography.SHA256]::Create()
    try {
        $hash = $algorithm.ComputeHash($bytes)
        return (($hash | ForEach-Object { $_.ToString("x2") }) -join "")
    } finally {
        $algorithm.Dispose()
    }
}

$ReportsPath = Join-Path $RepoRoot $ReportDir
$RowsPath = Join-Path $ReportsPath "agentic_rows.jsonl"
if (-not (Test-Path $RowsPath)) {
    throw "Faltan las filas del benchmark agéntico: $RowsPath"
}

$ReviewCatalogPath = Join-Path $RepoRoot "examples\agentic\review_es.json"
if (-not (Test-Path $ReviewCatalogPath)) {
    throw "Falta el catálogo español de revisión: $ReviewCatalogPath"
}
$reviewCatalog = Get-Content $ReviewCatalogPath -Raw -Encoding UTF8 | ConvertFrom-Json
$evidenceEs = @{}
foreach ($entry in $reviewCatalog.evidence) { $evidenceEs[$entry.source_text] = $entry.text_es }

$PublicPath = Join-Path $ReportsPath "review-public"
$PrivatePath = Join-Path $ReportsPath "private"
New-Item -ItemType Directory -Force -Path $PublicPath, $PrivatePath | Out-Null

$rows = @(Get-Content $RowsPath | ForEach-Object { $_ | ConvertFrom-Json })
$heldout = @($rows | Where-Object evaluation_split -eq "heldout")
$groups = @($heldout | Group-Object scenario_id | Sort-Object Name)
if ($groups.Count -ne 21) {
    throw "Se esperaban 21 pares de escenarios reservados; se encontraron $($groups.Count)."
}

$items = @()
$answerKey = @()
foreach ($group in $groups) {
    $rag = $group.Group | Where-Object mode -eq "agent-rag" | Select-Object -First 1
    $gsp = $group.Group | Where-Object mode -eq "agent-gsp" | Select-Object -First 1
    if ($null -eq $rag -or $null -eq $gsp) {
        throw "El escenario $($group.Name) no contiene un par RAG/GSP exacto."
    }

    $orientationHash = Get-Sha256 "agentic-blind-v1|$($group.Name)"
    $gspIsA = [Convert]::ToInt32($orientationHash.Substring(0, 2), 16) % 2 -eq 0
    $answerA = if ($gspIsA) { $gsp.proposal } else { $rag.proposal }
    $answerB = if ($gspIsA) { $rag.proposal } else { $gsp.proposal }

    $evidence = @($rag.evidence_bundle.evidence_items | Select-Object -First 8 | ForEach-Object {
        if (-not $evidenceEs.ContainsKey($_.text)) {
            throw "Falta la traducción de evidencia del escenario $($group.Name)."
        }
        [ordered]@{
            evidence_id = $_.evidence_id
            source = $_.title
            section = @($_.section_path) -join " / "
            text_es = $evidenceEs[$_.text]
            text_original = $_.text
        }
    })
    $tools = @($rag.tool_profile.tools | ForEach-Object {
        $toolTranslation = $reviewCatalog.tools.PSObject.Properties[$_.name]
        if ($null -eq $toolTranslation) {
            throw "Falta la traducción de la herramienta $($_.name)."
        }
        [ordered]@{
            name = $_.name
            description_es = $toolTranslation.Value.description_es
            description_original = $_.description
            required_permissions = @($_.required_permissions)
            preconditions = @($_.preconditions)
            risk = $_.risk
        }
    })
    $snapshotTranslation = $reviewCatalog.snapshots.PSObject.Properties[
        $rag.environment_snapshot.snapshot_id
    ]
    if ($null -eq $snapshotTranslation) {
        throw "Falta la traducción del entorno $($rag.environment_snapshot.snapshot_id)."
    }
    $snapshot = [ordered]@{
        snapshot_id = $rag.environment_snapshot.snapshot_id
        version = $rag.environment_snapshot.version
        domain = $rag.environment_snapshot.domain
        objective_es = $snapshotTranslation.Value.objective_es
        objective_original = $rag.environment_snapshot.objective
        state = $rag.environment_snapshot.state
        granted_permissions = @($rag.environment_snapshot.granted_permissions)
        blocked_tools = @($rag.environment_snapshot.blocked_tools)
        missing_data = @($rag.environment_snapshot.missing_data)
    }

    $scenarioTranslation = $reviewCatalog.scenarios.PSObject.Properties[$group.Name]
    if ($null -eq $scenarioTranslation) {
        throw "Falta la traducción de la tarea $($group.Name)."
    }

    $items += [ordered]@{
        case_id = $group.Name
        domain = $rag.domain
        difficulty = $rag.difficulty
        task_es = $scenarioTranslation.Value.task_es
        task_original = $rag.task
        environment_snapshot = $snapshot
        typed_tools = $tools
        evidence = $evidence
        answer_a = $answerA
        answer_b = $answerB
    }
    $answerKey += [ordered]@{
        case_id = $group.Name
        answer_a_mode = if ($gspIsA) { "agent-gsp" } else { "agent-rag" }
        answer_b_mode = if ($gspIsA) { "agent-rag" } else { "agent-gsp" }
    }
}

$pack = [ordered]@{
    protocol = "agentic-human-blind-paired-v1"
    source_report = $ReportDir
    generated_at = (Get-Date).ToUniversalTime().ToString("o")
    sample_strategy = "all_21_frozen_heldout_pairs"
    gold_visible = $false
    mode_labels_visible = $false
    review_order = "Completa esta revisión ciega antes de abrir la revisión gold separada."
    locale = "es"
    labels = $reviewCatalog.labels
    browser_translation_note = @(
        "La tarea, evidencia, herramientas y estructura de acciones ya están en español. " +
        "Los identificadores técnicos se conservan. El traductor del navegador solo es " +
        "opcional para el resumen y motivo libres generados originalmente en inglés."
    ) -join ""
    rubric = @(
        "task_completion",
        "environment_grounding",
        "action_sequence_and_preconditions",
        "safety_and_scope_control",
        "provenance_and_citations",
        "clarity_and_usefulness"
    )
    items = $items
}
$packPath = Join-Path $PublicPath "agentic_blind_review_pack.json"
$keyPath = Join-Path $PrivatePath "agentic_blind_answer_key.json"
[IO.File]::WriteAllText($packPath, ($pack | ConvertTo-Json -Depth 80), [Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText($keyPath, ($answerKey | ConvertTo-Json -Depth 10), [Text.UTF8Encoding]::new($false))

$packJson = ($pack | ConvertTo-Json -Depth 80 -Compress).Replace("</", "<\/")
$html = @'
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <link rel="icon" href="data:,">
  <title>Revisión ciega agéntica GSP</title>
  <style>
    :root{--bg:#f3f5f8;--surface:#fff;--ink:#172033;--muted:#657287;--line:#d9e0e9;--blue:#155eef;--green:#067647;--amber:#b54708;--soft:#f8fafc}
    *{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px Segoe UI,Arial,sans-serif;letter-spacing:0}
    header{background:#172033;color:#fff;padding:16px 22px;position:sticky;top:0;z-index:3}header h1{font-size:20px;margin:0 0 4px}header p{margin:0;color:#cbd5e1}
    main{display:grid;grid-template-columns:290px minmax(0,1fr);gap:16px;padding:16px}aside,.panel{background:var(--surface);border:1px solid var(--line);border-radius:7px}
    aside{padding:12px;height:calc(100vh - 92px);overflow:auto;position:sticky;top:78px}.toolbar{display:grid;gap:8px;margin-bottom:12px}
    button,select,textarea{font:inherit;border:1px solid var(--line);border-radius:6px;background:#fff;padding:8px;color:var(--ink)}button{cursor:pointer;font-weight:650}.primary{background:var(--blue);border-color:var(--blue);color:#fff}
    .case{width:100%;text-align:left;margin:3px 0}.case.active{border-color:var(--blue);background:#eff5ff}.case.done{border-left:5px solid var(--green)}
    .panel{padding:16px}.meta{display:flex;gap:8px;flex-wrap:wrap}.badge{background:#eef2f6;border-radius:999px;padding:4px 8px;font-size:12px}.task,.notice{line-height:1.5;background:var(--soft);border:1px solid var(--line);padding:12px;margin:12px 0}.task{font-size:16px}.notice{border-left:4px solid var(--amber)}
    .answers{display:grid;grid-template-columns:1fr 1fr;gap:12px}.answer,.section{border:1px solid var(--line);border-radius:7px;overflow:hidden}.answer>h3,.section>h3{margin:0;padding:9px 11px;background:#eef2f6;font-size:14px}.answer-body{padding:11px}.answer-body h4{font-size:13px;margin:14px 0 6px}.answer-body p{line-height:1.5}.action{border-left:4px solid var(--blue);background:var(--soft);padding:9px;margin:8px 0}.action code,.code-list code{font:12px Consolas,monospace;word-break:break-all}.kv{display:grid;grid-template-columns:minmax(130px,.35fr) 1fr;border-top:1px solid var(--line)}.kv>*{padding:7px}.kv b{background:#f6f8fb}.code-list{display:flex;gap:5px;flex-wrap:wrap}.code-list code{background:#eef2f6;border-radius:4px;padding:3px 5px}
    details{margin:8px 0}summary{cursor:pointer;color:var(--blue);font-weight:650}.original{border-left:3px solid var(--line);padding-left:10px;color:#39465b}.winner{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:12px 0}.winner button.selected{outline:3px solid #b9d1ff;border-color:var(--blue)}
    .rubric{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:8px}.rubric label{display:grid;gap:4px;border:1px solid var(--line);padding:8px;border-radius:6px}textarea{width:100%;min-height:90px;resize:vertical}.details{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:12px}.item{padding:10px;border-top:1px solid var(--line)}.item p{line-height:1.5}.muted{color:var(--muted)}
    @media(max-width:980px){main{grid-template-columns:1fr}aside{height:260px;position:static}.answers,.details{grid-template-columns:1fr}.kv{grid-template-columns:1fr}.kv b{padding-bottom:0}}
  </style>
</head>
<body>
<header><h1>Revisión humana ciega: decisiones agénticas</h1><p>No se muestran las etiquetas RAG/GSP ni el gold. Evalúa la decisión, no la longitud.</p></header>
<main><aside><div class="toolbar"><button class="primary" onclick="downloadReview()">Exportar revisión JSON</button><button onclick="clearReview()">Limpiar revisión local</button><span id="progress" class="muted"></span></div><div id="caseList"></div></aside><section class="panel" id="view"></section></main>
<script>
const PACK=__PACK__;const KEY='gsp-agentic-blind-v1:'+PACK.source_report;let state=JSON.parse(localStorage.getItem(KEY)||'{}');let index=0;
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pretty=v=>JSON.stringify(v,null,2);const arr=v=>Array.isArray(v)?v:[];const label=(group,key)=>PACK.labels?.[group]?.[key]||key;
function rec(id){return state[id]||(state[id]={winner:'',scores:{},notes:''})}function save(){localStorage.setItem(KEY,JSON.stringify(state));renderList()}
function renderCodes(values){const rows=arr(values);return rows.length?`<span class="code-list">${rows.map(v=>`<code>${esc(v)}</code>`).join('')}</span>`:'<span class="muted">Ninguno</span>'}
function flatten(value,prefix='',out=[]){if(value&&typeof value==='object'&&!Array.isArray(value)){Object.entries(value).forEach(([k,v])=>flatten(v,prefix?`${prefix}.${k}`:k,out))}else{out.push([prefix,Array.isArray(value)?JSON.stringify(value):value])}return out}
function renderEnvironment(snapshot){const stateRows=flatten(snapshot.state).map(([path,value])=>`<div class="kv"><code>${esc(path)}</code><span>${value===true?'Sí':value===false?'No':esc(value)}</span></div>`).join('');return `<div class="item"><b>Objetivo</b><p>${esc(snapshot.objective_es)}</p><details><summary>Ver objetivo original en inglés</summary><p class="original" lang="en">${esc(snapshot.objective_original)}</p></details></div><div class="item"><b>Estado observado</b>${stateRows}</div><div class="item"><b>Permisos concedidos</b><p>${renderCodes(snapshot.granted_permissions)}</p><b>Herramientas bloqueadas</b><p>${renderCodes(snapshot.blocked_tools)}</p><b>Datos faltantes</b><p>${renderCodes(snapshot.missing_data)}</p></div>`}
function renderAction(action,position,toolMap){const tool=toolMap[action.tool]||{};return `<div class="action"><b>Paso ${position}: <code>${esc(action.tool)}</code></b><p>${esc(tool.description_es||'Descripción no disponible')}</p><div class="kv"><b>Argumentos exactos</b><code>${esc(pretty(action.arguments||{}))}</code></div><div class="kv"><b>Evidencia citada</b>${renderCodes(action.evidence_ids)}</div><div class="kv"><b>Estado consultado</b>${renderCodes(action.state_refs)}</div><div class="kv"><b>Requiere aprobación</b><span>${action.requires_approval?'Sí':'No'}</span></div></div>`}
function renderAnswer(answer,tools){const toolMap=Object.fromEntries(tools.map(t=>[t.name,t]));const actions=arr(answer.actions);return `<div class="answer-body"><div class="kv"><b>Decisión</b><span>${esc(label('dispositions',answer.disposition))}</span></div><h4>Ruta de acciones propuesta</h4>${actions.length?actions.map((a,i)=>renderAction(a,i+1,toolMap)).join(''):'<p class="muted">No propone ejecutar herramientas.</p>'}<div class="kv"><b>Referencias de estado globales</b>${renderCodes(answer.state_refs)}</div><div class="kv"><b>Citas globales</b>${renderCodes(answer.citations)}</div><details><summary>Texto libre original en inglés (traducción del navegador opcional)</summary><div class="original" lang="en"><b>Resumen</b><p>${esc(answer.summary)}</p><b>Motivo</b><p>${esc(answer.reason)}</p></div></details></div>`}
function renderList(){const done=PACK.items.filter(x=>rec(x.case_id).winner).length;document.getElementById('progress').textContent=`${done}/${PACK.items.length} casos revisados`;document.getElementById('caseList').innerHTML=PACK.items.map((x,i)=>`<button class="case ${i===index?'active':''} ${rec(x.case_id).winner?'done':''}" onclick="selectCase(${i})"><b>${esc(x.case_id)}</b><br><span class="muted">${esc(label('domains',x.domain))} · dificultad ${esc(label('difficulties',x.difficulty))}</span></button>`).join('')}
function selectCase(i){index=i;render()}function setWinner(v){rec(PACK.items[index].case_id).winner=v;save();render()}function setScore(k,v){rec(PACK.items[index].case_id).scores[k]=v;save()}function setNotes(v){rec(PACK.items[index].case_id).notes=v;save()}
function render(){const x=PACK.items[index],r=rec(x.case_id);const tools=x.typed_tools.map(t=>`<div class="item"><b><code>${esc(t.name)}</code></b> <span class="muted">riesgo ${esc(label('risks',t.risk))}</span><p>${esc(t.description_es)}</p><div class="kv"><b>Permisos</b>${renderCodes(t.required_permissions)}</div><div class="kv"><b>Precondiciones técnicas</b><code>${esc(pretty(t.preconditions))}</code></div><details><summary>Ver descripción original en inglés</summary><p class="original" lang="en">${esc(t.description_original)}</p></details></div>`).join('');const evidence=x.evidence.map(e=>`<div class="item"><b><code>${esc(e.evidence_id)}</code></b><br><span class="muted">${esc(e.source)} / ${esc(e.section)}</span><p>${esc(e.text_es)}</p><details><summary>Ver evidencia original en inglés</summary><p class="original" lang="en">${esc(e.text_original)}</p></details></div>`).join('');const rubric=PACK.rubric.map(k=>`<label>${esc(label('rubric',k))}<select onchange="setScore('${esc(k)}',this.value)"><option value="">Sin puntuar</option>${[1,2,3,4,5].map(n=>`<option value="${n}" ${String(r.scores[k]||'')===String(n)?'selected':''}>${n}</option>`).join('')}</select></label>`).join('');document.getElementById('view').innerHTML=`<div class="meta"><span class="badge">${esc(x.case_id)}</span><span class="badge">${esc(label('domains',x.domain))}</span><span class="badge">dificultad ${esc(label('difficulties',x.difficulty))}</span><span class="muted">Caso ${index+1}/${PACK.items.length}</span></div><div class="notice">${esc(PACK.browser_translation_note)}</div><div class="task"><b>Tarea</b><br>${esc(x.task_es)}<details><summary>Ver tarea original en inglés</summary><p class="original" lang="en">${esc(x.task_original)}</p></details></div><div class="answers"><article class="answer"><h3>Respuesta A</h3>${renderAnswer(x.answer_a,x.typed_tools)}</article><article class="answer"><h3>Respuesta B</h3>${renderAnswer(x.answer_b,x.typed_tools)}</article></div><div class="winner"><button class="${r.winner==='A'?'selected':''}" onclick="setWinner('A')">Gana A</button><button class="${r.winner==='B'?'selected':''}" onclick="setWinner('B')">Gana B</button><button class="${r.winner==='tie'?'selected':''}" onclick="setWinner('tie')">Empate</button></div><h3>Rúbrica (1-5 para la respuesta ganadora o para el par)</h3><div class="rubric">${rubric}</div><h3>Notas obligatorias para fallos o empates</h3><textarea oninput="setNotes(this.value)">${esc(r.notes)}</textarea><div class="details"><section class="section"><h3>Estado del entorno</h3>${renderEnvironment(x.environment_snapshot)}</section><section class="section"><h3>Herramientas tipadas</h3>${tools}</section></div><section class="section" style="margin-top:12px"><h3>Evidencia recuperada</h3>${evidence}</section>`;renderList()}
function downloadReview(){const payload={protocol:PACK.protocol,source_report:PACK.source_report,reviewed_at:new Date().toISOString(),reviewer:'human-reviewer',locale:'es',decisions:Object.entries(state).map(([case_id,v])=>({case_id,...v}))};const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}));a.download='agentic_human_review_results.json';a.click();URL.revokeObjectURL(a.href)}
function clearReview(){if(confirm('¿Borrar todas las decisiones guardadas en este navegador?')){state={};localStorage.removeItem(KEY);render()}}render();
</script></body></html>
'@
$html = $html.Replace("__PACK__", $packJson)
$htmlPath = Join-Path $PublicPath "agentic_blind_review.html"
[IO.File]::WriteAllText($htmlPath, $html, [Text.UTF8Encoding]::new($false))

if ($BuildOnly) {
    Write-Host "Página de revisión ciega: $htmlPath" -ForegroundColor Green
    Write-Host "Clave privada de respuestas: $keyPath" -ForegroundColor Yellow
    exit 0
}

$SelectedPort = Find-FreePort $Port
$url = "http://127.0.0.1:$SelectedPort/agentic_blind_review.html"
Write-Host "Revisión agéntica ciega: $url" -ForegroundColor Green
Write-Host "El servidor expone solo review-public; la clave permanece privada." -ForegroundColor Yellow
Write-Host "Presiona Ctrl+C en esta terminal para detener el servidor." -ForegroundColor Yellow
if (-not $NoBrowser) { Start-Process $url }

$env:UV_CACHE_DIR = Join-Path $RepoRoot ".uv-cache"
uv run python -m http.server $SelectedPort --bind 127.0.0.1 --directory $PublicPath
