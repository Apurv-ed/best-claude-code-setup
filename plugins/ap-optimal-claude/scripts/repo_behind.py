#!/usr/bin/env python3
"""Session-start check: is this repo behind its remote?

Prints one note for Claude (nothing at all when the repo is current, has no remote or
upstream, is not a git repo, or the check fails). Measured, not judged: it runs a bounded
`git fetch` and counts commits with `git rev-list --left-right --count HEAD...@{u}`.
It never pulls, merges or changes the working tree; fetch only updates remote-tracking refs.

Usage: python3 repo_behind.py [folder]   (default: current folder)
"""
import os
import subprocess
import sys

FETCH_TIMEOUT = 8  # seconds; a slow or offline network must not stall session start


def git(cwd: str, *args: str, timeout: int = 10) -> str:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    # An ssh remote could stop at a key-passphrase prompt (GIT_TERMINAL_PROMPT does not cover ssh):
    # never prompt, unless the person set their own ssh command.
    if "GIT_SSH_COMMAND" not in env and not subprocess.run(["git", "config", "--get", "core.sshCommand"], cwd=cwd,
                                                          capture_output=True, text=True).stdout.strip():
        env["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes"
    out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip())
    return out.stdout.strip()


def note(cwd: str) -> str:
    top = git(cwd, "rev-parse", "--show-toplevel")
    branch = git(top, "rev-parse", "--abbrev-ref", "HEAD")
    if branch == "HEAD":
        return ""  # detached
    upstream = git(top, "rev-parse", "--abbrev-ref", "@{u}")  # raises when none
    git(top, "fetch", "--quiet", timeout=FETCH_TIMEOUT)
    ahead, behind = (int(x) for x in git(top, "rev-list", "--left-right", "--count", "HEAD...@{u}").split())
    if behind == 0:
        return ""
    dirty = bool(git(top, "status", "--porcelain"))
    state = f"{branch} is {behind} commit{'s' if behind != 1 else ''} behind {upstream}"
    if ahead:
        state += f" and {ahead} ahead (diverged)"
    if dirty:
        state += "; it also has uncommitted changes"
    if ahead or dirty:
        advice = "Do not pull or rebase without the user's ok; say what you see and offer to look at the incoming commits first (git log HEAD..@{u} --oneline)."
    else:
        advice = "Offer to bring it current with `git pull --ff-only` (the working tree is clean and nothing local would be lost)."
    return (f"[BEHIND REMOTE] {state}. Others may have changed files you are about to rely on. "
            f"Tell the user in one line at the start of your response, then {advice}")


def main() -> int:
    try:
        text = note(sys.argv[1] if len(sys.argv) > 1 else os.getcwd())
        if text:
            print(text)
    except Exception:
        pass  # fail silent: no repo, no upstream, offline, timeout
    return 0


if __name__ == "__main__":
    sys.exit(main())
