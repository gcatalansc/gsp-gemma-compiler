param(
    [string]$ReportDir = "reports-expected-claims-review-release-v1",
    [string]$Dataset = "examples/qa_robust_noisy_natural.json",
    [string]$CorpusDir = "examples/robust_corpus_noisy",
    [int]$SampleSize = 20,
    [int]$Port = 7870,
    [switch]$BuildOnly,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $RepoRoot
$env:UV_CACHE_DIR = Join-Path $RepoRoot ".uv-cache"
$ReportsPath = Join-Path $RepoRoot $ReportDir
$PackPath = Join-Path $ReportsPath "expected_claims_second_review_pack.json"
New-Item -ItemType Directory -Force -Path $ReportsPath | Out-Null

if (-not (Test-Path $PackPath)) {
    uv run python -m gspgemma --reports-dir $ReportDir expected-claims-review-pack `
        --dataset $Dataset --corpus-dir $CorpusDir --sample-size $SampleSize
}

$PublicPath = Join-Path $ReportsPath "review-public"
New-Item -ItemType Directory -Force -Path $PublicPath | Out-Null
$pack = Get-Content $PackPath -Raw | ConvertFrom-Json
$json = ($pack | ConvertTo-Json -Depth 80 -Compress).Replace("</", "<\/")
$html = @'
<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Revision independiente de expected claims</title><style>
body{margin:0;font:15px Segoe UI,Arial;color:#172033;background:#f4f6f9}header{background:#172033;color:white;padding:16px 24px}main{max-width:1180px;margin:auto;padding:20px}.bar,.panel{background:white;border:1px solid #d8dee8;border-radius:7px;padding:14px;margin-bottom:14px}.bar{display:flex;gap:8px;align-items:center;position:sticky;top:0}.bar button{padding:8px 12px}.grow{flex:1}.claim,.source{border-top:1px solid #e2e7ef;padding:12px 0}.claim:first-child,.source:first-child{border-top:0}pre{white-space:pre-wrap;word-break:break-word;background:#f8fafc;padding:12px;border:1px solid #e2e7ef}textarea{width:100%;min-height:80px}select,input,textarea,button{font:inherit}.missing{color:#b42318}.ok{color:#067647}@media(max-width:700px){main{padding:10px}.bar{flex-wrap:wrap}}
</style></head><body><header><h1>Segunda revision de afirmaciones esperadas</h1><div>Sin respuestas del modelo ni puntajes del benchmark.</div></header><main>
<div class="bar"><button onclick="move(-1)">Anterior</button><button onclick="move(1)">Siguiente</button><span id="position" class="grow"></span><button onclick="download()">Exportar revision</button></div>
<div id="view"></div></main><script>const PACK=__PACK__;const KEY='gsp-expected-review-v2';let i=0;let state=JSON.parse(localStorage.getItem(KEY)||'{}');
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function rec(id){return state[id]||(state[id]={claims:{},missing:'',leaky:'',notes:''})}function save(){localStorage.setItem(KEY,JSON.stringify(state))}
function setClaim(id,n,k,v){rec(id).claims[n]=rec(id).claims[n]||{};rec(id).claims[n][k]=v;save()}function setField(id,k,v){rec(id)[k]=v;save()}
function render(){const item=PACK.items[i],r=rec(item.question_id);document.getElementById('position').textContent=`${i+1}/${PACK.items.length} · ${item.question_id} · ${item.development_type}`;
const claims=(item.expected_claims||[]).map((c,n)=>{const x=r.claims[n]||{};return `<div class="claim"><b>${n+1}. ${esc(c)}</b><div>Soporte: <select onchange="setClaim('${esc(item.question_id)}',${n},'supported',this.value)"><option></option><option ${x.supported==='yes'?'selected':''} value="yes">Sí</option><option ${x.supported==='partial'?'selected':''} value="partial">Parcial</option><option ${x.supported==='no'?'selected':''} value="no">No</option></select> Granularidad: <select onchange="setClaim('${esc(item.question_id)}',${n},'granularity',this.value)"><option></option><option ${x.granularity==='correct'?'selected':''} value="correct">Correcta</option><option ${x.granularity==='too_specific'?'selected':''} value="too_specific">Muy específica</option><option ${x.granularity==='too_broad'?'selected':''} value="too_broad">Muy amplia</option><option ${x.granularity==='duplicate'?'selected':''} value="duplicate">Duplicada</option></select></div></div>`}).join('');
const sources=(item.source_excerpts||[]).map(s=>`<div class="source"><b>${esc(s.source)}</b> <span class="${s.status==='available'?'ok':'missing'}">${esc(s.status)}</span><pre>${esc(s.text)}</pre></div>`).join('');
document.getElementById('view').innerHTML=`<section class="panel"><h2>Consulta</h2><p>${esc(item.query)}</p><h2>Afirmaciones esperadas</h2>${claims}<h3>Afirmaciones faltantes</h3><textarea oninput="setField('${esc(item.question_id)}','missing',this.value)">${esc(r.missing)}</textarea><h3>Sobre-especificación o fuga</h3><textarea oninput="setField('${esc(item.question_id)}','leaky',this.value)">${esc(r.leaky)}</textarea><h3>Notas</h3><textarea oninput="setField('${esc(item.question_id)}','notes',this.value)">${esc(r.notes)}</textarea></section><section class="panel"><h2>Fuentes</h2>${sources||'<p class="missing">No se resolvieron fuentes.</p>'}</section>`}
function move(d){i=Math.max(0,Math.min(PACK.items.length-1,i+d));render();scrollTo(0,0)}function download(){const out={reviewed_at:new Date().toISOString(),dataset:PACK.dataset,reviewer:'second-human-review',reviews:state};const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(out,null,2)],{type:'application/json'}));a.download='expected_claims_second_review_results.json';a.click();URL.revokeObjectURL(a.href)}render();</script></body></html>
'@
$html = $html.Replace("__PACK__", $json)
$Target = Join-Path $PublicPath "index.html"
[IO.File]::WriteAllText($Target, $html, [Text.UTF8Encoding]::new($false))
if ($BuildOnly) { Write-Host "Review page: $Target" -ForegroundColor Green; exit 0 }

function Port-Free($p) { try { $l=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,$p);$l.Start();$l.Stop();return $true } catch { return $false } }
while (-not (Port-Free $Port)) { $Port++ }
$url="http://127.0.0.1:$Port/index.html";Write-Host "Expected-claims review: $url" -ForegroundColor Green
if (-not $NoBrowser) { Start-Process $url }
uv run python -m http.server $Port --bind 127.0.0.1 --directory $PublicPath
