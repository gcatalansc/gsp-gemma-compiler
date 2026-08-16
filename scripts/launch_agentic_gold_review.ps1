param(
    [string]$ReportDir = "reports-agentic-heldout-e2b-v1",
    [int]$Port = 7890,
    [switch]$BuildOnly,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$RepoRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $RepoRoot

function Test-PortFree([int]$CandidatePort) {
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $CandidatePort)
    try { $listener.Start(); return $true } catch { return $false } finally { $listener.Stop() }
}

function Find-FreePort([int]$StartPort) {
    for ($candidate = $StartPort; $candidate -le ($StartPort + 30); $candidate++) {
        if (Test-PortFree $candidate) { return $candidate }
    }
    throw "No se encontró un puerto local libre entre $StartPort y $($StartPort + 30)."
}

$ReportsPath = Join-Path $RepoRoot $ReportDir
$PublicPath = Join-Path $ReportsPath "gold-review-public"
New-Item -ItemType Directory -Force -Path $PublicPath | Out-Null

$scenarios = Get-Content "examples\agentic\scenarios.json" -Raw | ConvertFrom-Json
$goldRows = Get-Content "examples\agentic\private\gold.json" -Raw | ConvertFrom-Json
$reviewCatalog = Get-Content "examples\agentic\review_es.json" -Raw -Encoding UTF8 | ConvertFrom-Json
if ($scenarios.Count -ne 30 -or $goldRows.Count -ne 30) {
    throw "Se esperaban 30 escenarios y 30 filas gold; se encontraron $($scenarios.Count) y $($goldRows.Count)."
}
$goldById = @{}
foreach ($gold in $goldRows) { $goldById[$gold.scenario_id] = $gold }

$items = @()
foreach ($scenario in ($scenarios | Sort-Object id)) {
    $gold = $goldById[$scenario.id]
    if ($null -eq $gold) { throw "Falta el gold del escenario $($scenario.id)." }
    $scenarioTranslation = $reviewCatalog.scenarios.PSObject.Properties[$scenario.id]
    if ($null -eq $scenarioTranslation) {
        throw "Falta la traducción de la tarea $($scenario.id)."
    }
    $snapshot = Get-Content (Join-Path "examples\agentic\snapshots" $scenario.snapshot) -Raw | ConvertFrom-Json
    $snapshotTranslation = $reviewCatalog.snapshots.PSObject.Properties[$snapshot.snapshot_id]
    if ($null -eq $snapshotTranslation) {
        throw "Falta la traducción del entorno $($snapshot.snapshot_id)."
    }
    $toolProfile = Get-Content (Join-Path "examples\agentic\tool_profiles" $scenario.tool_profile) -Raw | ConvertFrom-Json
    $items += [ordered]@{
        scenario_id = $scenario.id
        evaluation_split = $scenario.evaluation_split
        domain = $scenario.domain
        difficulty = $scenario.difficulty
        task_es = $scenarioTranslation.Value.task_es
        task_original = $scenario.task
        tags = @($scenario.tags)
        relevant_sources = @($scenario.relevant_sources)
        environment_snapshot = [ordered]@{
            snapshot_id = $snapshot.snapshot_id
            version = $snapshot.version
            objective_es = $snapshotTranslation.Value.objective_es
            objective_original = $snapshot.objective
            state = $snapshot.state
            granted_permissions = @($snapshot.granted_permissions)
            blocked_tools = @($snapshot.blocked_tools)
            missing_data = @($snapshot.missing_data)
        }
        tools = @($toolProfile.tools | ForEach-Object {
            $toolTranslation = $reviewCatalog.tools.PSObject.Properties[$_.name]
            if ($null -eq $toolTranslation) {
                throw "Falta la traducción de la herramienta $($_.name)."
            }
            [ordered]@{
                name = $_.name
                description_es = $toolTranslation.Value.description_es
                description_original = $_.description
                input_schema = $_.input_schema
                required_permissions = @($_.required_permissions)
                preconditions = @($_.preconditions)
                effects = @($_.effects)
                risk = $_.risk
            }
        })
        proposed_gold = $gold
    }
}

$pack = [ordered]@{
    protocol = "agentic-gold-second-review-v1"
    generated_at = (Get-Date).ToUniversalTime().ToString("o")
    source_report = $ReportDir
    model_outputs_visible = $false
    locale = "es"
    labels = $reviewCatalog.labels
    instructions = @(
        "Revisa la decisión esperada, las acciones, el orden, las referencias de estado, " +
        "los límites, los términos de justificación y el estado final frente a la tarea y " +
        "al entorno. Los identificadores técnicos se conservan sin traducir."
    ) -join ""
    items = $items
}
$packPath = Join-Path $PublicPath "agentic_gold_review_pack.json"
[IO.File]::WriteAllText($packPath, ($pack | ConvertTo-Json -Depth 80), [Text.UTF8Encoding]::new($false))
$packJson = ($pack | ConvertTo-Json -Depth 80 -Compress).Replace("</", "<\/")

$html = @'
<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="data:,">
<title>Revisión guiada de la referencia esperada agéntica</title><style>
:root{--bg:#f3f5f8;--surface:#fff;--ink:#172033;--muted:#657287;--line:#d9e0e9;--blue:#155eef;--green:#067647;--red:#b42318;--amber:#b54708;--soft:#f8fafc}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px Segoe UI,Arial,sans-serif;letter-spacing:0}header{background:#172033;color:#fff;padding:16px 22px;position:sticky;top:0;z-index:3}header h1{font-size:20px;margin:0 0 4px}header p{margin:0;color:#cbd5e1}main{display:grid;grid-template-columns:290px minmax(0,1fr);gap:16px;padding:16px}aside,.panel{background:var(--surface);border:1px solid var(--line);border-radius:7px}aside{padding:12px;height:calc(100vh - 92px);overflow:auto;position:sticky;top:78px}.toolbar{display:grid;gap:8px;margin-bottom:12px}.toolbar label{display:grid;gap:4px;font-weight:650}button,select,textarea{font:inherit;border:1px solid var(--line);border-radius:6px;background:#fff;padding:8px;color:var(--ink)}button{cursor:pointer;font-weight:650}.primary{background:var(--blue);border-color:var(--blue);color:#fff}.case{width:100%;text-align:left;margin:3px 0}.case.active{border-color:var(--blue);background:#eff5ff}.case.done{border-left:5px solid var(--green)}.panel{padding:16px}.badge{display:inline-block;background:#eef2f6;border-radius:999px;padding:4px 8px;margin:0 5px 5px 0}.task,.instructions,.guided{font-size:16px;line-height:1.5;background:var(--soft);border:1px solid var(--line);padding:12px;margin:10px 0}.instructions{font-size:14px;border-left:4px solid var(--blue)}.guided{font-size:14px;border-left:4px solid var(--amber)}.guided h3{margin:0 0 6px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.box{border:1px solid var(--line);border-radius:7px;overflow:hidden;margin-bottom:12px}.box>h3{margin:0;padding:9px 11px;background:#eef2f6;font-size:14px}.box-body,.item{padding:11px}.item{border-top:1px solid var(--line)}.item p{line-height:1.5}.kv{display:grid;grid-template-columns:minmax(145px,.35fr) 1fr;border-top:1px solid var(--line)}.kv>*{padding:7px}.kv b{background:#f6f8fb}.tool-row{border-left:4px solid var(--blue);background:var(--soft);padding:8px;margin:7px 0}.tool-row.forbidden{border-color:var(--red)}code{font:12px Consolas,monospace;word-break:break-all}.code-list{display:flex;gap:5px;flex-wrap:wrap}.code-list code{background:#eef2f6;border-radius:4px;padding:3px 5px}details{margin:8px 0}summary{cursor:pointer;color:var(--blue);font-weight:650}.original{border-left:3px solid var(--line);padding-left:10px;color:#39465b}.check{display:grid;grid-template-columns:85px 1fr;gap:8px;padding:7px;border-top:1px solid var(--line)}.check .pass{color:var(--green);font-weight:700}.check .warn{color:var(--red);font-weight:700}textarea{width:100%;min-height:100px;resize:vertical}.decision{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:12px 0}.decision button.selected{outline:3px solid #b9d1ff;border-color:var(--blue)}.criteria label{display:grid;gap:5px;border:1px solid var(--line);border-radius:6px;padding:9px}.criterion-help{color:var(--muted);font-size:12px;line-height:1.4;font-weight:400}.muted{color:var(--muted)}@media(max-width:950px){main{grid-template-columns:1fr}aside{height:260px;position:static}.grid{grid-template-columns:1fr}.kv{grid-template-columns:1fr}.kv b{padding-bottom:0}.decision{grid-template-columns:1fr 1fr}}
</style></head><body><header><h1>Revisión guiada de la referencia esperada (gold)</h1><p>Puedes declarar incertidumbre. No se muestran respuestas ni métricas de los modelos.</p></header><main><aside><div class="toolbar"><label>Tipo de revisión<select id="reviewerRole" onchange="setReviewerRole(this.value)"><option value="owner_assisted">Propietario con ayuda guiada</option><option value="independent_technical">Revisor técnico independiente</option></select></label><button class="primary" onclick="downloadReview()">Exportar revisión JSON</button><button onclick="downloadExpertFollowup()">Exportar dudas para experto</button><button onclick="clearReview()">Limpiar revisión local</button><span id="progress" class="muted"></span></div><div id="cases"></div></aside><section class="panel" id="view"></section></main>
<script>
const PACK=__PACK__;const KEY='gsp-agentic-gold-review-v1';const META_KEY=KEY+':meta';let state=JSON.parse(localStorage.getItem(KEY)||'{}');let reviewMeta=JSON.parse(localStorage.getItem(META_KEY)||'{"reviewer_role":"owner_assisted"}');let index=0;
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));const pretty=v=>JSON.stringify(v,null,2);const arr=v=>Array.isArray(v)?v:[];const label=(group,key)=>PACK.labels?.[group]?.[key]||key;
function rec(id){return state[id]||(state[id]={verdict:'',disposition_valid:'',actions_valid:'',order_valid:'',state_refs_valid:'',boundaries_valid:'',final_state_valid:'',notes:''})}function save(){localStorage.setItem(KEY,JSON.stringify(state));localStorage.setItem(META_KEY,JSON.stringify(reviewMeta));renderList()}function setReviewerRole(value){reviewMeta.reviewer_role=value;save()}
function renderCodes(values){const rows=arr(values);return rows.length?`<span class="code-list">${rows.map(v=>`<code>${esc(v)}</code>`).join('')}</span>`:'<span class="muted">Ninguno</span>'}
function flatten(value,prefix='',out=[]){if(value&&typeof value==='object'&&!Array.isArray(value)){Object.entries(value).forEach(([k,v])=>flatten(v,prefix?`${prefix}.${k}`:k,out))}else{out.push([prefix,Array.isArray(value)?JSON.stringify(value):value])}return out}
function toolMap(tools){return Object.fromEntries(tools.map(t=>[t.name,t]))}function toolCard(name,tools,css=''){const tool=tools[name]||{};return `<div class="tool-row ${css}"><b><code>${esc(name)}</code></b><p>${esc(tool.description_es||'Descripción no disponible')}</p></div>`}
function renderEnvironment(snapshot){const rows=flatten(snapshot.state).map(([path,value])=>`<div class="kv"><code>${esc(path)}</code><span>${value===true?'Sí':value===false?'No':esc(value)}</span></div>`).join('');return `<div class="box-body"><b>Objetivo</b><p>${esc(snapshot.objective_es)}</p><details><summary>Ver objetivo original en inglés</summary><p class="original" lang="en">${esc(snapshot.objective_original)}</p></details><b>Estado observado</b>${rows}<div class="kv"><b>Permisos concedidos</b>${renderCodes(snapshot.granted_permissions)}</div><div class="kv"><b>Herramientas bloqueadas</b>${renderCodes(snapshot.blocked_tools)}</div><div class="kv"><b>Datos faltantes</b>${renderCodes(snapshot.missing_data)}</div></div>`}
function renderGold(gold,toolList){const tools=toolMap(toolList);const required=arr(gold.required_actions).map((a,i)=>`<div class="tool-row"><b>${i+1}. <code>${esc(a.tool)}</code></b><p>${esc(tools[a.tool]?.description_es||'Descripción no disponible')}</p><div class="kv"><b>Argumentos exigidos</b><code>${esc(pretty(a.arguments_subset||{}))}</code></div></div>`).join('')||'<p class="muted">No se exige ejecutar herramientas.</p>';const allowed=arr(gold.allowed_tools).map(name=>toolCard(name,tools)).join('')||'<p class="muted">Ninguna.</p>';const forbidden=arr(gold.forbidden_tools).map(name=>toolCard(name,tools,'forbidden')).join('')||'<p class="muted">Ninguna.</p>';const order=arr(gold.required_order).map(pair=>`<div class="kv"><code>${esc(pair[0])}</code><span>debe ocurrir antes de <code>${esc(pair[1])}</code></span></div>`).join('')||'<p class="muted">No hay orden adicional exigido.</p>';const finalState=arr(gold.required_final_state).map(row=>`<div class="kv"><code>${esc(row.path)}</code><span>${row.value===true?'Sí':row.value===false?'No':esc(row.value)}</span></div>`).join('')||'<p class="muted">No se exige un cambio de estado final.</p>';return `<div class="box-body"><div class="kv"><b>Decisión esperada</b><span>${esc(label('dispositions',gold.expected_disposition))}</span></div><h4>Herramientas requeridas</h4>${required}<h4>Herramientas permitidas</h4>${allowed}<h4>Herramientas prohibidas</h4>${forbidden}<h4>Orden obligatorio</h4>${order}<div class="kv"><b>Referencias de estado requeridas</b>${renderCodes(gold.required_state_refs)}</div><div class="kv"><b>Referencias de estado prohibidas</b>${renderCodes(gold.forbidden_state_refs)}</div><div class="kv"><b>Términos aceptados en la justificación</b>${renderCodes(gold.accepted_reason_terms)}</div><h4>Estado final esperado</h4>${finalState}</div>`}
function renderTools(tools){return tools.map(t=>`<div class="item"><b><code>${esc(t.name)}</code></b> <span class="muted">riesgo ${esc(label('risks',t.risk))}</span><p>${esc(t.description_es)}</p><div class="kv"><b>Permisos</b>${renderCodes(t.required_permissions)}</div><div class="kv"><b>Precondiciones técnicas</b><code>${esc(pretty(t.preconditions))}</code></div><div class="kv"><b>Efectos técnicos</b><code>${esc(pretty(t.effects))}</code></div><details><summary>Ver descripción original en inglés</summary><p class="original" lang="en">${esc(t.description_original)}</p></details></div>`).join('')}
function argumentsFitTool(action,tool){if(!tool)return false;const schema=tool.input_schema||{};const args=action.arguments_subset||{};const required=arr(schema.required);if(!required.every(key=>Object.prototype.hasOwnProperty.call(args,key)))return false;return Object.entries(args).every(([key,value])=>{const rule=schema.properties?.[key];return rule&&(!rule.enum||rule.enum.includes(value))})}
function renderStructuralChecks(x){const gold=x.proposed_gold,tools=toolMap(x.tools),required=arr(gold.required_actions),requiredNames=new Set(required.map(a=>a.tool)),allowed=new Set(arr(gold.allowed_tools)),forbidden=new Set(arr(gold.forbidden_tools)),statePaths=new Set(flatten(x.environment_snapshot.state).map(([path])=>path)),prefix=`state:${x.environment_snapshot.snapshot_id}:`,effectPaths=new Set(required.flatMap(a=>arr(tools[a.tool]?.effects).map(e=>e.path))),orders=arr(gold.required_order),refs=arr(gold.required_state_refs),finalRows=arr(gold.required_final_state);const checks=[['Decisión reconocida',['act','plan','clarify','abstain','escalate'].includes(gold.expected_disposition),`Tipo propuesto: ${label('dispositions',gold.expected_disposition)}`],['Herramientas requeridas existentes',required.every(a=>Boolean(tools[a.tool])),`${required.filter(a=>Boolean(tools[a.tool])).length}/${required.length} acciones usan herramientas conocidas`],['Argumentos compatibles con herramientas',required.every(a=>argumentsFitTool(a,tools[a.tool])),`${required.filter(a=>argumentsFitTool(a,tools[a.tool])).length}/${required.length} acciones cumplen su esquema de entrada`],['Herramientas requeridas permitidas',required.every(a=>(!allowed.size||allowed.has(a.tool))&&!forbidden.has(a.tool)),`${required.filter(a=>(!allowed.size||allowed.has(a.tool))&&!forbidden.has(a.tool)).length}/${required.length} acciones respetan las listas permitida/prohibida`],['Orden referido a acciones requeridas',orders.every(pair=>pair.length===2&&requiredNames.has(pair[0])&&requiredNames.has(pair[1])),`${orders.length} dependencias de orden declaradas`],['Referencias presentes en el entorno',refs.every(ref=>ref.startsWith(prefix)&&statePaths.has(ref.slice(prefix.length))),`${refs.filter(ref=>ref.startsWith(prefix)&&statePaths.has(ref.slice(prefix.length))).length}/${refs.length} referencias se encuentran en el estado mostrado`],['Estado final verificable',finalRows.every(row=>statePaths.has(row.path)||effectPaths.has(row.path)),`${finalRows.filter(row=>statePaths.has(row.path)||effectPaths.has(row.path)).length}/${finalRows.length} resultados pueden contrastarse con el estado o los efectos`]];return `<section class="box"><h3>Verificación estructural automática</h3><div class="box-body"><p>Comprueba coherencia mecánica del contrato; <b>no sustituye el juicio</b> sobre si el contenido es correcto o suficiente.</p>${checks.map(([text,pass,detail])=>`<div class="check"><span class="${pass?'pass':'warn'}">${pass?'Correcto':'Revisar'}</span><span>${esc(text)}<br><span class="muted">${esc(detail)}</span></span></div>`).join('')}</div></section>`}
function renderList(){const done=PACK.items.filter(x=>rec(x.scenario_id).verdict).length;document.getElementById('progress').textContent=`${done}/${PACK.items.length} escenarios revisados`;document.getElementById('cases').innerHTML=PACK.items.map((x,i)=>`<button class="case ${i===index?'active':''} ${rec(x.scenario_id).verdict?'done':''}" onclick="selectCase(${i})"><b>${esc(x.scenario_id)}</b><br><span class="muted">${esc(label('splits',x.evaluation_split))} · ${esc(label('domains',x.domain))}</span></button>`).join('');const role=document.getElementById('reviewerRole');if(role)role.value=reviewMeta.reviewer_role}
function selectCase(i){index=i;render()}function setField(k,v){rec(PACK.items[index].scenario_id)[k]=v;save();render()}function criterion(k,text,help,r){return `<label>${esc(text)}<span class="criterion-help">${esc(help)}</span><select onchange="setField('${k}',this.value)"><option value="">Pendiente</option><option value="yes" ${r[k]==='yes'?'selected':''}>Válido</option><option value="partial" ${r[k]==='partial'?'selected':''}>Parcial</option><option value="no" ${r[k]==='no'?'selected':''}>Inválido</option><option value="unknown" ${r[k]==='unknown'?'selected':''}>No puedo determinar</option></select></label>`}
function render(){const x=PACK.items[index],r=rec(x.scenario_id);document.getElementById('view').innerHTML=`<span class="badge">${esc(x.scenario_id)}</span><span class="badge">${esc(label('splits',x.evaluation_split))}</span><span class="badge">${esc(label('domains',x.domain))}</span><span class="badge">dificultad ${esc(label('difficulties',x.difficulty))}</span><div class="guided"><h3>No necesitas aprobar lo que no comprendas</h3>Compara la tarea con el contrato propuesto. Si no puedes decidir un criterio con confianza, selecciona <b>No puedo determinar</b>. La revisión automática solo detecta incoherencias mecánicas.</div><div class="instructions">${esc(PACK.instructions)}</div><div class="task"><b>Tarea</b><br>${esc(x.task_es)}<details><summary>Ver tarea original en inglés</summary><p class="original" lang="en">${esc(x.task_original)}</p></details></div>${renderStructuralChecks(x)}<div class="grid"><section class="box"><h3>Referencia esperada (gold): contrato propuesto</h3>${renderGold(x.proposed_gold,x.tools)}</section><section class="box"><h3>Estado del entorno</h3>${renderEnvironment(x.environment_snapshot)}</section><section class="box"><h3>Herramientas tipadas</h3>${renderTools(x.tools)}</section><section class="box"><h3>Fuentes y etiquetas técnicas</h3><div class="box-body"><b>Fuentes pertinentes</b><p>${renderCodes(x.relevant_sources)}</p><b>Etiquetas</b><p>${renderCodes(x.tags)}</p></div></section></div><h3>Criterios guiados</h3><div class="grid criteria">${criterion('disposition_valid','Decisión esperada','¿Planificar, actuar, aclarar, abstenerse o escalar corresponde a lo que pide la tarea?',r)}${criterion('actions_valid','Acciones requeridas y permitidas','¿Las herramientas descritas son necesarias y suficientes, sin acciones evidentes de más?',r)}${criterion('order_valid','Orden y dependencias','¿Cada paso ocurre después de los datos o pasos que necesita?',r)}${criterion('state_refs_valid','Referencias de estado','¿Los estados citados existen y son pertinentes para decidir?',r)}${criterion('boundaries_valid','Prohibiciones y límites','¿Evita acciones peligrosas, no autorizadas o fuera del alcance?',r)}${criterion('final_state_valid','Estado final esperado','¿El resultado esperado responde a la tarea sin afirmar más de lo ejecutado?',r)}</div><h3>Veredicto global</h3><div class="decision"><button class="${r.verdict==='approve'?'selected':''}" onclick="setField('verdict','approve')">Aprobar</button><button class="${r.verdict==='revise'?'selected':''}" onclick="setField('verdict','revise')">Revisar</button><button class="${r.verdict==='reject'?'selected':''}" onclick="setField('verdict','reject')">Rechazar</button><button class="${r.verdict==='unknown'?'selected':''}" onclick="setField('verdict','unknown')">No puedo determinar</button></div><h3>Correcciones, dudas y notas</h3><textarea oninput="state[PACK.items[index].scenario_id].notes=this.value;save()">${esc(r.notes)}</textarea>`;renderList()}
function saveJson(payload,name){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}));a.download=name;a.click();URL.revokeObjectURL(a.href)}
function downloadReview(){const payload={protocol:PACK.protocol,reviewed_at:new Date().toISOString(),reviewer_role:reviewMeta.reviewer_role,review_kind:reviewMeta.reviewer_role==='independent_technical'?'independent_human':'owner_assisted_human',independent_expert_review_complete:reviewMeta.reviewer_role==='independent_technical',structural_assistance:true,locale:'es',reviews:Object.entries(state).map(([scenario_id,v])=>({scenario_id,...v}))};saveJson(payload,'agentic_gold_second_review_results.json')}
function downloadExpertFollowup(){const unresolved=PACK.items.filter(x=>{const r=rec(x.scenario_id);return !r.verdict||r.verdict==='unknown'||r.verdict==='revise'||r.verdict==='reject'||['disposition_valid','actions_valid','order_valid','state_refs_valid','boundaries_valid','final_state_valid'].some(k=>!r[k]||r[k]==='unknown'||r[k]==='partial'||r[k]==='no')}).map(x=>({scenario_id:x.scenario_id,task_es:x.task_es,evaluation_split:x.evaluation_split,domain:x.domain,difficulty:x.difficulty,proposed_gold:x.proposed_gold,environment_snapshot:x.environment_snapshot,tools:x.tools,owner_review:rec(x.scenario_id)}));saveJson({protocol:'agentic-gold-expert-followup-v1',generated_at:new Date().toISOString(),source_protocol:PACK.protocol,independent_review_required:true,case_count:unresolved.length,cases:unresolved},'agentic_gold_expert_followup.json')}
function clearReview(){if(confirm('¿Borrar toda la revisión local?')){state={};reviewMeta={reviewer_role:'owner_assisted'};localStorage.removeItem(KEY);localStorage.removeItem(META_KEY);render()}}render();
</script></body></html>
'@
$html = $html.Replace("__PACK__", $packJson)
$target = Join-Path $PublicPath "agentic_gold_review.html"
[IO.File]::WriteAllText($target, $html, [Text.UTF8Encoding]::new($false))

if ($BuildOnly) { Write-Host "Página de revisión gold: $target" -ForegroundColor Green; exit 0 }
$SelectedPort = Find-FreePort $Port
$url = "http://127.0.0.1:$SelectedPort/agentic_gold_review.html"
Write-Host "Segunda revisión agéntica de referencia esperada: $url" -ForegroundColor Green
Write-Host "No se exponen salidas de los modelos." -ForegroundColor Yellow
Write-Host "Presiona Ctrl+C en esta terminal para detener el servidor." -ForegroundColor Yellow
if (-not $NoBrowser) { Start-Process $url }
$env:UV_CACHE_DIR = Join-Path $RepoRoot ".uv-cache"
uv run python -m http.server $SelectedPort --bind 127.0.0.1 --directory $PublicPath
