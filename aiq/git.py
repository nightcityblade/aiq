"""Git operations — extract commits, diffs, and metadata."""

import subprocess
import re
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Commit:
    sha: str
    short_sha: str
    author: str
    date: str
    message: str
    files_changed: int = 0
    insertions: int = 0
    deletions: int = 0
    diff: str = ""


def run_git(*args: str, cwd: Optional[str] = None) -> str:
    """Run a git command and return stdout."""
    result = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        cwd=cwd,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def get_commits(
    since: Optional[str] = None,
    until: Optional[str] = None,
    author: Optional[str] = None,
    ref_range: Optional[str] = None,
    max_count: int = 200,
    cwd: Optional[str] = None,
) -> list[Commit]:
    """Get commits with metadata."""
    args = [
        "log",
        "--format=%H|%h|%an|%aI|%s",
        "--shortstat",
        f"--max-count={max_count}",
    ]
    if since:
        args.append(f"--since={since}")
    if until:
        args.append(f"--until={until}")
    if author:
        args.append(f"--author={author}")
    if ref_range:
        args.append(ref_range)

    output = run_git(*args, cwd=cwd)
    if not output:
        return []

    commits = []
    lines = output.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue

        if "|" in line and len(line.split("|")) >= 5:
            parts = line.split("|", 4)
            commit = Commit(
                sha=parts[0],
                short_sha=parts[1],
                author=parts[2],
                date=parts[3],
                message=parts[4],
            )
            # Check next line for stat
            if i + 1 < len(lines):
                stat_line = lines[i + 1].strip()
                stat_match = re.search(
                    r"(\d+) files? changed(?:, (\d+) insertions?.*)?(?:, (\d+) deletions?.*)?",
                    stat_line,
                )
                if stat_match:
                    commit.files_changed = int(stat_match.group(1) or 0)
                    commit.insertions = int(stat_match.group(2) or 0)
                    commit.deletions = int(stat_match.group(3) or 0)
                    i += 1
            commits.append(commit)
        i += 1

    return commits


def get_diff(sha: str, max_lines: int = 500, cwd: Optional[str] = None) -> str:
    """Get the diff for a specific commit, truncated to max_lines."""
    diff = run_git("show", "--format=", "--stat", sha, cwd=cwd)
    full_diff = run_git("show", "--format=", "-p", sha, cwd=cwd)
    lines = full_diff.split("\n")
    if len(lines) > max_lines:
        diff += "\n" + "\n".join(lines[:max_lines])
        diff += f"\n\n... (truncated, {len(lines) - max_lines} more lines)"
    else:
        diff += "\n" + full_diff
    return diff


def get_diff_range(ref_range: str, max_lines: int = 500, cwd: Optional[str] = None) -> str:
    """Get diff between two refs."""
    diff = run_git("diff", "--stat", ref_range, cwd=cwd)
    full_diff = run_git("diff", "-p", ref_range, cwd=cwd)
    lines = full_diff.split("\n")
    if len(lines) > max_lines:
        diff += "\n" + "\n".join(lines[:max_lines])
        diff += f"\n\n... (truncated, {len(lines) - max_lines} more lines)"
    else:
        diff += "\n" + full_diff
    return diff


def get_stats(
    since: Optional[str] = None,
    until: Optional[str] = None,
    cwd: Optional[str] = None,
) -> dict:
    """Get repository statistics."""
    commits = get_commits(since=since, until=until, cwd=cwd)
    authors: dict[str, int] = {}
    total_insertions = 0
    total_deletions = 0
    total_files = 0

    for c in commits:
        authors[c.author] = authors.get(c.author, 0) + 1
        total_insertions += c.insertions
        total_deletions += c.deletions
        total_files += c.files_changed

    return {
        "total_commits": len(commits),
        "authors": dict(sorted(authors.items(), key=lambda x: -x[1])),
        "total_insertions": total_insertions,
        "total_deletions": total_deletions,
        "total_files_changed": total_files,
    }
