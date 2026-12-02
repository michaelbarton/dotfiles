# Dotfiles

My personal dotfiles for macOS, managed with Ansible.

## Quick start

```bash
# Clone the repository
git clone https://github.com/michaelbarton/dotfiles.git ~/.dotfiles

# Apply configuration with Ansible
cd ~/.dotfiles
make apply
```

## Run specific Ansible tags

```bash
uv run ansible-playbook -i ~/.dotfiles/ansible/inventory.ini ~/.dotfiles/ansible/dotfiles.yml --tags "hooks,setup"
```

Tagged `never` tasks (run explicitly when needed):

```bash
# Install Homebrew packages from Brewfile, prune orphans, clean caches
make packages

# Optional bioinformatics tools
make packages-bio

# macOS defaults and Dock (requires sudo)
uv run ansible-playbook -i ~/.dotfiles/ansible/inventory.ini ~/.dotfiles/ansible/dotfiles.yml --tags macos --ask-become-pass
```

Since macOS 13.2, `defaults write` against a sandboxed app silently writes to
the wrong plist unless the terminal has Full Disk Access — the command succeeds
and does nothing.

## Maintenance

```bash
make fmt_check
make nvim-check
make nvim-update   # sync plugins and refresh lazy-lock.json
```

### Fish Shell

```bash
curl -sL https://raw.githubusercontent.com/jorgebucaran/fisher/main/functions/fisher.fish | source && fisher install jorgebucaran/fisher
fish -c "fisher update"
```

## Customization

For machine-specific settings, create:

- `~/.local/environment.bash` for Bash settings
- `~/.local/environment.fish` for Fish settings

### Work git identity

`GIT_AUTHOR_*`/`GIT_COMMITTER_*` env vars are not set globally because they
override every gitconfig level, making per-repo identity impossible. Instead,
`git/gitconfig` includes `~/.config/git/config-local` if present. On a machine
that needs a work identity, create it by hand (never committed — it names your
employer):

```gitconfig
[includeIf "hasconfig:remote.*.url:git@github.com:<org>/**"]
  path = ~/.config/git/config-work
```

And `~/.config/git/config-work`:

```gitconfig
[user]
  email = you@work-example.com
  name = Your Name
```

Requires git 2.36+ for `hasconfig:`. Verify with:

```bash
cd <a work checkout> && git var GIT_AUTHOR_IDENT   # expect work address
cd ~/.dotfiles && git var GIT_AUTHOR_IDENT          # expect personal address
```

### Machine-local Claude config

Tracked `claude/settings.json` holds only shareable defaults (hooks,
permissions, `effortLevel`, `tui`, `theme`). Machine-local keys — `model`,
`enabledPlugins`, `extraKnownMarketplaces` — live in
`~/.claude/settings.local.json`, which is already gitignored. Claude Code writes
those when you change model or theme via `/config`; keeping them out of the
tracked file stops this public repo from churning with local state or publishing
work-only marketplace entries.

### Claude API capture

Opt-in per machine. A launchd agent keeps a local mitmproxy running on
`127.0.0.1:8082` (`KeepAlive`, so it restarts if it dies).
`scripts/claude_proxy_addon.py` appends each `/v1/messages` call, with auth
headers removed, to `~/.local/share/claude-proxy/YYYY-MM-DD.jsonl`. Query it
with `duckdb -init duckdb/claude_proxy.sql`, which defines the `proxy_requests`
view.

Setup:

1. `ansible-playbook -i ansible/inventory.ini ansible/dotfiles.yml --tags claude-proxy`
   installs and loads the agent.
2. Add `{"env": {"ANTHROPIC_BASE_URL": "http://127.0.0.1:8082"}}` to
   `~/.claude/settings.local.json`. It goes there, not in the tracked
   `settings.json`, so machines without the proxy aren't pointed at a dead port.

Setting it in settings (rather than in a shell wrapper) means every Claude Code
process uses the proxy however it is launched, including sessions respawned by a
supervisor, which otherwise fail with "No LLM gateway".

- The logs contain full prompts and file contents. They stay outside this repo.
- If the proxy is down, every session fails with connection errors. Check
  `~/.local/share/claude-proxy/mitmdump.log`.
- Bypass: remove the `env` entry. Stop the proxy with
  `launchctl bootout gui/$(id -u)/uk.me.michaelbarton.claude-proxy`.
