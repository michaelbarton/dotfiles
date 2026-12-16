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
  `rsync`) only match when the command *starts* with them. Run them as a
  standalone command, bare or as `git -C <dir> push|fetch|pull|ls-remote ...`.
  Don't chain them after `cd x &&`, `;` or a pipe, or put them inside `$(...)`:
  a chained form runs sandboxed and fails on the network or SSH key.
- `~/.cache` is writable. Don't redirect `UV_CACHE_DIR`/`XDG_CACHE_HOME` to
  `$TMPDIR` unless a cache write actually fails; it throws away the warm cache.
- Edit files under `~/.claude/` (plans, memory, job scratch dirs) with the
  Write/Edit tools, not shell commands (`cp`, `sed -i`, python): Bash can't
  write there.
- Use `$TMPDIR` files instead of `<(...)` process substitution (`/dev/fd/N` is
  denied).
- Don't run `git worktree add` from Bash: `.git/worktrees` is read-only in the
  sandbox. Use Claude Code's built-in worktree tool (`EnterWorktree`).
- If a denial still occurs, report the blocked host/path rather than retrying.
