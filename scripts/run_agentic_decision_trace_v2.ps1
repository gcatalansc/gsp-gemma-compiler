param(
    [string]$ReportsDir = "output/agentic-decision-trace-v2"
)

$ErrorActionPreference = "Stop"
$runRepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

function Assert-RunStep {
    param([string]$Name)
    if ($LASTEXITCODE -ne 0) {
        throw "Decision Trace V2 step failed: $Name (exit $LASTEXITCODE)"
    }
}

Push-Location $runRepoRoot
try {
    $runReportsPath = [System.IO.Path]::GetFullPath((Join-Path $runRepoRoot $ReportsDir))
    New-Item -ItemType Directory -Force -Path $runReportsPath | Out-Null

    & uv sync --frozen
    Assert-RunStep "uv sync"

    & uv run gspgemma --reports-dir $runReportsPath verify-upstream-hashes
    Assert-RunStep "upstream hashes"

    & uv run gspgemma --reports-dir $runReportsPath validate-contracts
    Assert-RunStep "contract validation"

    & uv run gspgemma --reports-dir $runReportsPath fixture-replay
    Assert-RunStep "fixture replay"

    & uv run pytest tests/test_agentic_decision_trace_v2.py -q
    Assert-RunStep "decision trace tests"

    & uv run gspgemma --reports-dir $runReportsPath agentic-dataset-audit `
        --scenarios examples/agentic_decision_trace_v2/scenarios.json `
        --gold examples/agentic_decision_trace_v2/private/gold.json `
        --corpus-dir examples/agentic_decision_trace_v2/corpus `
        --snapshots-dir examples/agentic_decision_trace_v2/snapshots `
        --tool-profiles-dir examples/agentic_decision_trace_v2/tool_profiles `
        --expected-total 21 --expected-calibration 0 --expected-heldout 0 `
        --expected-development 21
    Assert-RunStep "development dataset audit"

    & uv run gspgemma --reports-dir $runReportsPath agentic-benchmark `
        --scenarios examples/agentic_decision_trace_v2/scenarios.json `
        --gold examples/agentic_decision_trace_v2/private/gold.json `
        --corpus-dir examples/agentic_decision_trace_v2/corpus `
        --snapshots-dir examples/agentic_decision_trace_v2/snapshots `
        --tool-profiles-dir examples/agentic_decision_trace_v2/tool_profiles `
        --freeze-manifest `
            examples/agentic_decision_trace_v2/agentic_manifest_mock_v031.json `
        --provider mock --model mock --model-digest mock `
        --base-url http://127.0.0.1:11434 --temperature 0 --timeout 180 `
        --think off --top-k 3 `
        --evaluation-split development
    Assert-RunStep "development benchmark"

    Write-Host "Decision Trace V2 reports: $runReportsPath"
}
finally {
    Pop-Location
}
