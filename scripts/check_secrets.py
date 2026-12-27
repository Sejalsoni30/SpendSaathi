"""Scan git staged files for accidental secrets or private keys."""

from __future__ import annotations

import re
import subprocess
import sys

SECRET_PATTERNS = [
    ("OpenAI / Anthropic / generic sk key", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b")),
    ("Google / YouTube API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("GitHub PAT", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("GitHub fine-grained PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Private key header", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    (
        "Non-empty secret assignment",
        re.compile(
            r"""^(?:LLM_API_KEY|YOUTUBE_API_KEY|FIREBASE_API_KEY|NEXT_PUBLIC_FIREBASE_API_KEY|OPENAI_API_KEY|ANTHROPIC_API_KEY)\s*=\s*["']?[A-Za-z0-9._-]{8,}["']?$""",
            re.MULTILINE,
        ),
    ),
]

FORBIDDEN_FILENAMES = {
    ".env",
    ".env.local",
    ".env.production",
    ".env.development",
}


def get_staged_files() -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def get_staged_content(path: str) -> str:
    result = subprocess.run(
        ["git", "show", f":{path}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return result.stdout


def main() -> int:
    staged = get_staged_files()
    if not staged:
        print("No staged files to scan.")
        return 0

    violations: list[str] = []
    for path in staged:
        basename = path.rsplit("/", 1)[-1]
        if basename in FORBIDDEN_FILENAMES:
            violations.append(f"{path}: forbidden secret file staged")
            continue

        content = get_staged_content(path)
        for label, pattern in SECRET_PATTERNS:
            match = pattern.search(content)
            if match:
                violations.append(f"{path}: matched {label}")

    if violations:
        print("SECRET CHECK FAILED:", file=sys.stderr)
        for item in violations:
            print(f"  - {item}", file=sys.stderr)
        return 1

    print(f"Secret check passed for {len(staged)} staged file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
