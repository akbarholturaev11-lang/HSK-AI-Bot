#!/usr/bin/env python3
"""Fail-closed provenance check for an explicitly approved Play preflight run."""
import json
from pathlib import Path
import re
import sys

WORKFLOW = ".github/workflows/android-play-preflight.yml"


def verify_source(run, repository, run_id, commit_sha):
    if not isinstance(run, dict):
        raise ValueError("Invalid source run metadata")
    if not re.fullmatch(r"[1-9][0-9]*", run_id) or not re.fullmatch(r"[a-f0-9]{40}", commit_sha):
        raise ValueError("Invalid approved source identity")
    head_repo = run.get("head_repository")
    branch = run.get("head_branch")
    if not (
        type(run.get("id")) is int
        and str(run["id"]) == run_id
        and run.get("path") == WORKFLOW
        and run.get("event") == "workflow_dispatch"
        and run.get("status") == "completed"
        and run.get("conclusion") == "success"
        and run.get("head_sha") == commit_sha
        and isinstance(head_repo, dict)
        and head_repo.get("full_name") == repository
        and isinstance(branch, str)
        and (branch == "main" or re.fullmatch(r"release/play-closed-testing-[0-9]+(?:\.[0-9]+){2}", branch))
    ):
        raise ValueError("Source must be a successful same-repository approved Play preflight")


if __name__ == "__main__":
    try:
        verify_source(json.loads(Path(sys.argv[1]).read_text()), *sys.argv[2:])
    except (ValueError, OSError, TypeError, IndexError) as exc:
        sys.exit("Play artifact provenance rejected: " + type(exc).__name__)
    print("Approved Play preflight run and commit verified.")
