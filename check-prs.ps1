param()

$ErrorActionPreference = "Continue"
$results = @()

$repos = @(
    "eltonaguiar/findtorontoevents_antigravity.ca",
    "eltonaguiar/GHACTIONS",
    "eltonaguiar/antigravity_review_Nov192026",
    "eltonaguiar/CLAWSOFDOOM",
    "eltonaguiar/findtorontoevents.ca",
    "eltonaguiar/TradingCompetitionFrameworks",
    "eltonaguiar/hermes-agent",
    "eltonaguiar/goldmine-arena",
    "eltonaguiar/OpenUltron",
    "eltonaguiar/hermesm",
    "eltonaguiar/BESTIEJOB",
    "eltonaguiar/WinRust",
    "eltonaguiar/TEXTSPLITTER",
    "eltonaguiar/freellmapi",
    "eltonaguiar/TORONTOEVENTS_WINDSURF",
    "eltonaguiar/TORONTOEVENTS_ANTIGRAVITY",
    "eltonaguiar/EBOND_ServiceNowSalesforce",
    "eltonaguiar/FREELLM",
    "eltonaguiar/AGENT_FOLDERFRAMEWORK",
    "eltonaguiar/OrcaKanbanWindowsPatch",
    "eltonaguiar/PORTFOLIO_AND_SCREENCONTROL",
    "eltonaguiar/AGWINDOWSPATCH",
    "eltonaguiar/AI_MENU",
    "eltonaguiar/findtorontoevents_antigravity.ca_DB",
    "eltonaguiar/AIModelBenchmarks",
    "eltonaguiar/WindowsTerminalExportAll",
    "eltonaguiar/STOCKSUNIFY2",
    "eltonaguiar/freezewatch",
    "eltonaguiar/GTA5TORONTOTRACKER",
    "eltonaguiar/memories-repo",
    "eltonaguiar/mcp-configs-repo",
    "eltonaguiar/skills-repo",
    "eltonaguiar/mini-swe-agent",
    "eltonaguiar/pi",
    "eltonaguiar/rscode",
    "eltonaguiar/openmausbot-teams",
    "eltonaguiar/awesome-llm-skills",
    "eltonaguiar/awesome-agent-skills",
    "eltonaguiar/awesome-hermes-skills",
    "eltonaguiar/coms-skill",
    "eltonaguiar/LITELLM-4000",
    "eltonaguiar/BROKENMERMAIDTEST",
    "eltonaguiar/ServiceNow_Learning_TSOM-_CSM_FSM_SalesCRM_HAM_ITSM",
    "eltonaguiar/stock_quickpicks_april152025",
    "eltonaguiar/brandnewstocks",
    "eltonaguiar/stock_quickpicks",
    "eltonaguiar/findtorontoevents_antigravity.ca-archive-2026-05-23",
    "eltonaguiar/E-findtorontoevents_antigravity.ca---Copy",
    "eltonaguiar/findtorontoevents_antigravity.ca_FEB162026backup",
    "eltonaguiar/MOVIESHOWS2_CURSORNOSCROLLINGBUG",
    "eltonaguiar/ALT_PARALLELSWARM_SAM",
    "eltonaguiar/MENTALHEALTHRESOURCES",
    "eltonaguiar/findtorontoevents_antigravity_mirror",
    "eltonaguiar/COMMUNITY",
    "eltonaguiar/edge-ml-research",
    "eltonaguiar/edge-ml-research_gx10",
    "eltonaguiar/ServiceNow_Portfolio",
    "eltonaguiar/EBOND_ServiceNowSalesforce_RUN",
    "eltonaguiar/ServiceNowLearning_ITOM",
    "eltonaguiar/GX10backups_private",
    "eltonaguiar/AGLINUXPATCH",
    "eltonaguiar/TSOM-Salesforce-DevOps-Learning",
    "eltonaguiar/SWARM_CONSOLIDATED",
    "eltonaguiar/ServiceNow_Learning_SAM",
    "eltonaguiar/ALT_PARALLELSWARM",
    "eltonaguiar/ServiceNow_Learning",
    "eltonaguiar/hermesbackup",
    "eltonaguiar/poc",
    "eltonaguiar/ServiceNow_ServiceGraph_Lab",
    "eltonaguiar/ServiceNow_ServiceGraph_Demo",
    "eltonaguiar/ServiceNow-Remote-Table",
    "eltonaguiar/servicenow-iplookup",
    "eltonaguiar/ServiceNowScheduledExport",
    "eltonaguiar/ServiceNow_QuickDiscovery",
    "eltonaguiar/glideajax-scriptinclude-onchange-incident-warning",
    "eltonaguiar/ServiceNowMidServer",
    "eltonaguiar/ServiceNowJDBC",
    "eltonaguiar/ServiceNowDBIntegration",
    "eltonaguiar/grokbot",
    "eltonaguiar/combined-book-edge-proof",
    "eltonaguiar/v0-mindblowing-landing-page",
    "eltonaguiar/realtekaudiofixerattempt",
    "eltonaguiar/ZZZ_M0VIESHOWS2_CURSOR",
    "eltonaguiar/ZZZ_MOVIESHOWS_SCROLLINGBROKEN",
    "eltonaguiar/FAVCREATORS",
    "eltonaguiar/FAVCREATORS2",
    "eltonaguiar/ZZZ_M0VIESHOWS3_ZED_SCROLLSOFFSCREEN",
    "eltonaguiar/MOVIESHOWS3_ZED",
    "eltonaguiar/ZZZMOVIESHOWS_LEGACY_BROKENPAGE",
    "eltonaguiar/STOCKSUNIFY",
    "eltonaguiar/2XKOFRAMEDATA"
)

foreach ($repo in $repos) {
    Write-Host "=== Checking $repo ==="
    # Get all PRs with mergeable_state
    $prs = gh pr list --repo $repo --state all --json number,title,mergeableState,headRefOid 2>$null | ConvertFrom-Json
    if ($null -eq $prs) { continue }
    if ($prs -isnot [array]) { $prs = @($prs) }
    foreach ($pr in $prs) {
        $entry = @{
            repo = $repo
            pr_number = $pr.number
            title = $pr.title
            mergeable_state = $pr.mergeableState
            ci_failed_checks = @()
        }
        # Check CI status of head commit
        $sha = $pr.headRefOid
        $combinedStatus = gh api "repos/$repo/commits/$sha/status" 2>$null | ConvertFrom-Json
        if ($null -ne $combinedStatus -and $combinedStatus.state -eq "failure") {
            $entry.ci_failed_checks = $combinedStatus.statuses | Where-Object { $_.state -eq "failure" } | ForEach-Object { $_.context }
        }
        # Also check check runs
        $checkRuns = gh api "repos/$repo/commits/$sha/check-runs" 2>$null | ConvertFrom-Json
        if ($null -ne $checkRuns -and $null -ne $checkRuns.check_runs) {
            $failed = $checkRuns.check_runs | Where-Object { $_.status -eq "completed" -and $_.conclusion -eq "failure" } | ForEach-Object { $_.name }
            if ($null -ne $failed) {
                $entry.ci_failed_checks += $failed
            }
        }
        # Flag if merge conflict OR ci failed
        if ($pr.mergeableState -in @("CONFLICTED","NOT_COMPATIBLE_OR_UNKNOWN") -or $entry.ci_failed_checks.Count -gt 0) {
            $results += [pscustomobject]$entry
        }
    }
}

$results | ConvertTo-Json -Depth 10 | Out-File -FilePath "C:\Users\zerou\coms_scratch\mergecheck\results.json"
Write-Host "DONE - results written to results.json"
