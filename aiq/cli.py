"""CLI interface for aiq."""

import sys
from typing import Optional

import click
from rich.console import Console
from rich.markdown import Markdown

from aiq import __version__
from aiq.git import get_commits, get_diff, get_stats
from aiq.llm import (
    complete,
    SUMMARY_PROMPT,
    CHANGELOG_PROMPT,
    RISK_PROMPT,
    EXPLAIN_PROMPT,
    REVIEW_PROMPT,
)

console = Console()


def format_commits_for_prompt(commits, include_diff: bool = False, max_diff: int = 500) -> str:
    """Format commits into a string for LLM prompts."""
    lines = []
    for c in commits:
        line = f"- [{c.short_sha}] {c.date} ({c.author}): {c.message}"
        if c.files_changed:
            line += f" [{c.files_changed} files, +{c.insertions}/-{c.deletions}]"
        lines.append(line)
        if include_diff:
            try:
                diff = get_diff(c.sha, max_lines=max_diff)
                lines.append(f"  Diff:\n{diff}\n")
            except Exception:
                pass
    return "\n".join(lines)


def render(text: str, fmt: str):
    """Render output in the requested format."""
    if fmt == "markdown" or fmt == "text":
        console.print(Markdown(text))
    elif fmt == "json":
        click.echo(text)
    else:
        click.echo(text)


@click.group()
@click.version_option(__version__)
def main():
    """aiq — AI-powered Git intelligence."""
    pass


@main.command()
@click.option("--since", default="1 week ago", help="Start date")
@click.option("--until", default=None, help="End date")
@click.option("--author", default=None, help="Filter by author")
@click.option("--model", default=None, help="LLM model to use")
@click.option("--format", "fmt", default="markdown", help="Output format")
@click.option("--verbose", is_flag=True, help="Show prompts")
def summary(since: str, until: Optional[str], author: Optional[str], model: Optional[str], fmt: str, verbose: bool):
    """Summarize repo activity over a time range."""
    commits = get_commits(since=since, until=until, author=author)
    if not commits:
        console.print("[yellow]No commits found in the specified range.[/yellow]")
        return

    commits_text = format_commits_for_prompt(commits)
    prompt = SUMMARY_PROMPT.format(commits=commits_text)

    if verbose:
        console.print(f"[dim]Prompt ({len(prompt)} chars):[/dim]")
        console.print(f"[dim]{prompt[:500]}...[/dim]")

    with console.status("Analyzing commits..."):
        result = complete(prompt, model=model)

    render(result, fmt)


@main.command()
@click.argument("ref_range")
@click.option("--model", default=None, help="LLM model to use")
@click.option("--format", "fmt", default="markdown", help="Output format")
def changelog(ref_range: str, model: Optional[str], fmt: str):
    """Generate a changelog between two refs (e.g., v1.0..v2.0)."""
    commits = get_commits(ref_range=ref_range)
    if not commits:
        console.print("[yellow]No commits found in the specified range.[/yellow]")
        return

    commits_text = format_commits_for_prompt(commits)
    prompt = CHANGELOG_PROMPT.format(commits=commits_text)

    with console.status("Generating changelog..."):
        result = complete(prompt, model=model)

    render(result, fmt)


@main.command()
@click.option("--since", default="1 month ago", help="Start date")
@click.option("--until", default=None, help="End date")
@click.option("--model", default=None, help="LLM model to use")
@click.option("--max-diff", default=300, help="Max diff lines per commit")
def risk(since: str, until: Optional[str], model: Optional[str], max_diff: int):
    """Identify potentially risky commits."""
    commits = get_commits(since=since, until=until)
    if not commits:
        console.print("[yellow]No commits found.[/yellow]")
        return

    commits_text = format_commits_for_prompt(commits, include_diff=True, max_diff=max_diff)
    prompt = RISK_PROMPT.format(commits=commits_text)

    with console.status("Analyzing risk..."):
        result = complete(prompt, model=model)

    console.print(result)


@main.command()
@click.argument("sha")
@click.option("--model", default=None, help="LLM model to use")
@click.option("--max-diff", default=500, help="Max diff lines")
def explain(sha: str, model: Optional[str], max_diff: int):
    """Explain a specific commit in plain English."""
    commits = get_commits(ref_range=f"{sha}~1..{sha}")
    if not commits:
        console.print("[red]Commit not found.[/red]")
        return

    c = commits[0]
    diff = get_diff(c.sha, max_lines=max_diff)
    prompt = EXPLAIN_PROMPT.format(
        sha=c.sha, author=c.author, date=c.date, message=c.message, diff=diff
    )

    with console.status("Explaining commit..."):
        result = complete(prompt, model=model)

    console.print(Markdown(result))


@main.command()
@click.option("--model", default=None, help="LLM model to use")
@click.option("--max-diff", default=500, help="Max diff lines")
def review(model: Optional[str], max_diff: int):
    """Review a diff from stdin (pipe git diff into this)."""
    if sys.stdin.isatty():
        console.print("[yellow]Pipe a diff into this command:[/yellow]")
        console.print("  git diff --staged | aiq review")
        return

    diff = sys.stdin.read()
    lines = diff.split("\n")
    if len(lines) > max_diff:
        diff = "\n".join(lines[:max_diff]) + f"\n\n... (truncated, {len(lines) - max_diff} more lines)"

    prompt = REVIEW_PROMPT.format(diff=diff)

    with console.status("Reviewing code..."):
        result = complete(prompt, model=model)

    console.print(Markdown(result))


@main.command()
@click.option("--since", default="1 month ago", help="Start date")
@click.option("--until", default=None, help="End date")
def stats(since: str, until: Optional[str]):
    """Show contributor and file statistics."""
    s = get_stats(since=since, until=until)

    console.print(f"\n[bold]Repository Stats[/bold] (since {since})\n")
    console.print(f"  Commits: {s['total_commits']}")
    console.print(f"  Files changed: {s['total_files_changed']}")
    console.print(f"  Lines: [green]+{s['total_insertions']}[/green] / [red]-{s['total_deletions']}[/red]")
    console.print(f"\n[bold]Contributors:[/bold]")
    for author, count in s["authors"].items():
        console.print(f"  {author}: {count} commits")
    console.print()


if __name__ == "__main__":
    main()
