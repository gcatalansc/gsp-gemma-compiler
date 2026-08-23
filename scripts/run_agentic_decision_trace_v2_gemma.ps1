param(
    [string]$ReportsDir = "output/agentic-decision-trace-v2-gemma-run1"
)

$ErrorActionPreference = "Stop"
$runRepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$expectedModel = "gemma4:e2b"
$expectedDigest = "7fbdbf8f5e45a75bb122155ed546e765b4d9c53a1285f62fd9f506baa1c5a47e"
$expectedBaseUrl = "http://127.0.0.1:11434"

function Assert-RunStep {
    param([string]$Name)
    if ($LASTEXITCODE -ne 0) {
        throw "Gemma gate step failed: $Name (exit $LASTEXITCODE)"
    }
}

Push-Location $runRepoRoot
try {
    $dirty = & git status --porcelain
    Assert-RunStep "Git status"
    if ($dirty) {
        throw "Gemma gate requires a clean Git worktree."
    }

    $runReportsPath = [System.IO.Path]::GetFullPath(
        (Join-Path $runRepoRoot $ReportsDir)
    )
    if (Test-Path -LiteralPath $runReportsPath) {
        throw "Gemma gate output already exists: $runReportsPath"
    }
    New-Item -ItemType Directory -Path $runReportsPath | Out-Null
    $manifestPath = Join-Path $runReportsPath "agentic_manifest_gemma4_e2b_v2.json"

    & uv sync --frozen
    Assert-RunStep "uv sync"

    & uv run gspgemma --reports-dir $runReportsPath verify-upstream-hashes
    Assert-RunStep "upstream hashes"
    & uv run gspgemma --reports-dir $runReportsPath validate-contracts
    Assert-RunStep "contract validation"
    & uv run gspgemma --reports-dir $runReportsPath fixture-replay
    Assert-RunStep "fixture replay"

    $tags = Invoke-RestMethod -Uri "$expectedBaseUrl/api/tags" -TimeoutSec 10
    $installed = $tags.models | Where-Object { $_.name -eq $expectedModel }
    if (-not $installed) {
        throw "Required Ollama model is not installed: $expectedModel"
    }
    if ($installed.digest -ne $expectedDigest) {
        throw (
            "Ollama digest mismatch: expected=$expectedDigest " +
            "actual=$($installed.digest)"
        )
    }

    & uv run gspgemma --reports-dir $runReportsPath agentic-benchmark-freeze `
        --scenarios examples/agentic_decision_trace_v2/scenarios.json `
        --gold examples/agentic_decision_trace_v2/private/gold.json `
        --corpus-dir examples/agentic_decision_trace_v2/corpus `
        --snapshots-dir examples/agentic_decision_trace_v2/snapshots `
        --tool-profiles-dir examples/agentic_decision_trace_v2/tool_profiles `
        --manifest $manifestPath `
        --provider ollama --model $expectedModel --model-digest $expectedDigest `
        --base-url $expectedBaseUrl --temperature 0 --timeout 180 `
        --think off --top-k 3 --evaluation-split development `
        --expected-total 21 --expected-calibration 0 --expected-heldout 0 `
        --expected-development 21
    Assert-RunStep "v2 benchmark freeze"

    & uv run gspgemma --reports-dir $runReportsPath agentic-benchmark `
        --scenarios examples/agentic_decision_trace_v2/scenarios.json `
        --gold examples/agentic_decision_trace_v2/private/gold.json `
        --corpus-dir examples/agentic_decision_trace_v2/corpus `
        --snapshots-dir examples/agentic_decision_trace_v2/snapshots `
        --tool-profiles-dir examples/agentic_decision_trace_v2/tool_profiles `
        --freeze-manifest $manifestPath `
        --provider ollama --model $expectedModel --model-digest $expectedDigest `
        --base-url $expectedBaseUrl --temperature 0 --timeout 180 `
        --think off --top-k 3 --evaluation-split development
    Assert-RunStep "Gemma development benchmark"

    $reportPath = Join-Path $runReportsPath "agentic_metrics.json"
    $report = Get-Content -Raw -LiteralPath $reportPath | ConvertFrom-Json
    if ($report.dataset_question_count -ne 21 -or $report.checked_count -ne 42) {
        throw "Gemma gate produced unexpected dataset or row counts."
    }
    if ($report.verdict.engineering_release_gate_pass -ne $true) {
        throw "Gemma engineering_release_gate_pass is false."
    }
    if ($report.verdict.publication_gate_pass -ne $false) {
        throw "Gemma publication_gate_pass must remain false for development."
    }
    Write-Host "Gemma gate PASS: $reportPath"
}
finally {
    Pop-Location
}
