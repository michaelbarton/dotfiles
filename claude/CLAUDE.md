# Global conventions

These apply across projects unless a project's own CLAUDE.md says otherwise.

- Use `uv`, not `pip`/`poetry`/`pipx`. For standalone Python scripts, see the
  `uv-scripts` skill.
- Run the project's own formatter/lint target before committing (check for a
  `Justfile`, `Makefile`, or `package.json` scripts).

## Planning

- In plan mode, call `ExitPlanMode` only when there is an implementation to
  approve. For advice, research, or a question about an existing plan, answer in
  text and end the turn; this overrides plan mode's default of always ending on
  `ExitPlanMode`. The plan review here is reject-then-reply, so a needless
  `ExitPlanMode` costs a rejection.

## Git

- Conventional, focused commits; explain *why* in the body, not just *what*.
- Don't amend or force-push shared history without being asked.

## Sandbox

- Sandbox exclusions (`git push/fetch/pull/ls-remote`, `gh`, `ssh`, `scp`,
  `rsync`) match only the whole command or its *start* followed by ` *`; a `*`
  in the middle of a pattern never matches. So `git -C <dir> push`,
  `cd x && git push`, pipes and `$(...)` all run sandboxed and fail on the SSH
  key. Prefer the bare form (`git push ...` from the cwd).
- If a command that needs SSH or the network fails in the sandbox (for example
  `Permission denied (publickey)`), retry it once with
  `dangerouslyDisableSandbox: true`. That goes through the normal approval step;
  don't ask the user to paste or run it for you.
- `~/.cache` is writable. Don't redirect `UV_CACHE_DIR`/`XDG_CACHE_HOME` to
  `$TMPDIR` unless a cache write actually fails; it throws away the warm cache.
- Edit files under `~/.claude/` (plans, memory, job scratch dirs) with the
  Write/Edit tools, not shell commands (`cp`, `sed -i`, python): Bash can't
  write there.
- Use `$TMPDIR` files instead of `<(...)` process substitution (`/dev/fd/N` is
  denied).
- Don't run `git worktree add` from Bash: `.git/worktrees` is read-only in the
  sandbox. Use Claude Code's built-in worktree tool (`EnterWorktree`).
- If the unsandboxed retry is also denied, report what was blocked rather than
  trying another route.
