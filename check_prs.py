#!/usr/bin/env python3
"""Check all PRs in eltonaguiar's repos for merge conflicts and CI failures."""
import json
import subprocess
import sys
from pathlib import Path

# Read repos from the list we already have
repos_file = Path("C:\\Users\\zerou\\coms_scratch\\mergecheck\\repos.txt")
if repos_file.exists():
    repos = repos_file.read_text().strip().splitlines()
else:
    # Fallback list of repos
    repos = [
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
        "eltonaguiar/2XKOFRAMEDATA",
    ]

results = []

for repo in repos:
    print(f"Checking {repo}...", flush=True)
    try:
        # List all PRs in the repo
        prs_raw = subprocess.run(
            ["gh", "pr", "list", "--repo", repo, "--state", "all", 
             "--json", "number,title,mergeable,headRefOid,commits"],
            capture_output=True, text=True, timeout=30
        )
        if prs_raw.returncode != 0:
            print(f"  gh pr list failed for {repo}: {prs_raw.stderr}", flush=True)
            continue
        
        prs = json.loads(prs_raw.stdout)
        if not isinstance(prs, list):
            prs = [prs]
            
        for pr in prs:
            pr_number = pr["number"]
            title = pr["title"]
            mergeable = pr.get("mergeable", "")
            head_ref_oid = pr.get("headRefOid", "")
            
            ci_failed_checks = []
            
            # Check CI status via the combined status API
            if head_ref_oid:
                # Get combined status
                status_raw = subprocess.run(
                    ["gh", "api", "repos", f"{repo}/commits/{head_ref_oid}/status"],
                    capture_output=True, text=True, timeout=30
                )
                if status_raw.returncode == 0:
                    try:
                        status_data = json.loads(status_raw.stdout)
                        if status_data.get("state") == "failure":
                            # Get individual failing statuses
                            contexts = status_data.get("statuses", [])
                            for ctx in contexts:
                                if ctx.get("state") == "failure":
                                    ci_failed_checks.append(ctx.get("context", "unknown"))
                    except json.JSONDecodeError:
                        pass
                
                # Also check check-runs
                runs_raw = subprocess.run(
                    ["gh", "api", f"repos/{repo}/commits/{head_ref_oid}/check-runs"],
                    capture_output=True, text=True, timeout=30
                )
                if runs_raw.returncode == 0:
                    try:
                        runs_data = json.loads(runs_raw.stdout)
                        for run in runs_data.get("check_runs", []):
                            if run.get("conclusion") == "failure":
                                if run.get("name") not in ci_failed_checks:
                                    ci_failed_checks.append(run.get("name", "unknown"))
                    except json.JSONDecodeError:
                        pass
            
            # Flag if merge conflict OR ci failed
            is_conflicted = mergeable in ["CONFLICTED", "NOT_COMPATIBLE_OR_UNKNOWN"]
            has_ci_failure = len(ci_failed_checks) > 0
            
            if is_conflicted or has_ci_failure:
                results.append({
                    "repo": repo,
                    "pr_number": pr_number,
                    "title": title,
                    "mergeable_state": mergeable,
                    "ci_failed_checks": ci_failed_checks if ci_failed_checks else None
                })
                
    except Exception as e:
        print(f"  Error checking {repo}: {e}", flush=True)
        continue

# Output results as JSON
output_path = Path("C:\\Users\\zerou\\coms_scratch\\mergecheck\\pr_results.json")
output_path.parent.mkdir(parents=True, exist_ok=True)
output_path.write_text(json.dumps(results, indent=2))
print(f"\nDone! Found {len(results)} PRs with issues.")
print(f"Results written to: {output_path}")
