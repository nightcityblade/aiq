"""LLM integration via litellm."""

from typing import Optional
import litellm


DEFAULT_MODEL = "gpt-4o-mini"


def complete(
    prompt: str,
    system: str = "You are a senior software engineer analyzing git history. Be concise and insightful.",
    model: Optional[str] = None,
) -> str:
    """Send a prompt to the LLM and return the response text."""
    model = model or DEFAULT_MODEL
    response = litellm.completion(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=4096,
    )
    return response.choices[0].message.content.strip()


SUMMARY_PROMPT = """Analyze these git commits and provide a clear summary of what happened.

Group related changes together. Highlight the most important changes first.
Include contributor names and key files affected.

Format as markdown with sections for Key Changes, Bug Fixes (if any), and Stats.

Commits:
{commits}"""


CHANGELOG_PROMPT = """Generate a clean changelog from these git commits.

Group by category: Features, Bug Fixes, Improvements, Breaking Changes.
Use bullet points. Include commit short SHA in parentheses.
Skip merge commits and trivial changes.

Commits:
{commits}"""


RISK_PROMPT = """Analyze these commits for potential risks.

Flag commits that:
- Touch authentication, authorization, or security-related code
- Modify payment/billing logic
- Change database schemas or migrations
- Alter configuration or environment variables
- Delete significant amounts of code
- Modify CI/CD pipelines

Rate each risky commit as HIGH, MED, or LOW risk.
Format: ⚠️  LEVEL  short_sha - reason (files affected)

Commits and diffs:
{commits}"""


EXPLAIN_PROMPT = """Explain this git commit in plain English. What does it do, and why might it have been made?

Commit: {sha}
Author: {author}
Date: {date}
Message: {message}

Diff:
{diff}"""


REVIEW_PROMPT = """Review this code diff. Identify:

1. Potential bugs or issues
2. Security concerns
3. Performance implications
4. Style/readability suggestions

Be specific — reference line numbers and file names. Be constructive.
If the code looks good, say so briefly.

Diff:
{diff}"""
