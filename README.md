# pi-sbx

Run Pi in a fresh sbx sandbox with access to your current project.

## Install

Run these commands in a terminal, not inside a sandbox.

### 1. Prepare

Install these prerequisites first:

- [Git](https://git-scm.com/downloads) and Make (on macOS, run `xcode-select --install` for the command-line tools).
- [Node.js 22+](https://nodejs.org/en/download) and [uv](https://docs.astral.sh/uv/getting-started/installation/).
- The standalone `sbx` CLI and host Pi at `~/.pi/agent/bin/pi`. You'll need access to GitHub Copilot too.

In Pi, enter `/login github-copilot` and follow the sign-in prompts, then quit Pi.

### 2. Download and install pi-sbx

```sh
git clone https://github.com/tomhoad/pi-sbx.git
cd pi-sbx
make install
```

The installer runs tests, checks your workstation, and installs the launcher into `~/.local/bin`, with settings and kits in `~/.local/share/pi-sbx`. If your terminal cannot find `pi-sbx`, run:

```sh
export PATH="$HOME/.local/bin:$PATH"
```

Add that line to your shell startup file (`~/.zshrc` for zsh or `~/.bashrc` for bash) to keep it for future terminals.

**No configuration edits are needed for Copilot Individual with system certificate trust.** The shipped `config/*.yaml` files provide the defaults: a writable current-project mount, approved HTTPS hosts only, GitHub integration and public web search. AWS, private CAs and 1Password-backed APIs are opt-in. For Copilot Business/Enterprise or private services, set up [host overrides](#host-settings) before installing.

## Launch Pi

Change into the project you want Pi to work on, then launch it. Replace the example path with your project's directory (not the pi-sbx checkout, unless that's what you want to edit):

```sh
cd /path/to/your/project
pi-sbx
```

Each launch creates and configures a new sandbox. Ask Pi to work on your project as usual. Use `/model` to switch Copilot models and `/mcp` to check connected services. Quit Pi to remove the sandbox.

Pi can read and change **everything in the current directory** but not outside, including ignored files, `.env` and `.git`. Keep credentials out of the project.

## Add a secret

With the 1Password CLI and desktop integration enabled, **export a reference on the host and use a placeholder in the sandbox.** Both variable names come from the service ID, not the 1Password item title. Use uppercase environment names and keep any underscores: `OP_<SERVICE_NAME>` holds an `op://` reference on the host; `SBX_<SERVICE_NAME>` holds only a proxy placeholder in the sandbox.

| Service ID  | Host: `OP_<SERVICE_NAME>` | Sandbox: `SBX_<SERVICE_NAME>` |
| ----------- | ------------------------- | ----------------------------- |
| `new_relic` | `OP_NEW_RELIC`            | `SBX_NEW_RELIC`               |
| `github`    | `OP_GITHUB`               | `SBX_GITHUB`                  |

### Example: Add a new API (e.g. Datadog)

By way of an example, here is how you would configure Datadog in the sandbox with an API key from the host.

Copy `config/apis.yaml` into [your host settings](#host-settings). Add `datadog` under the existing `services` key, keeping the other entries:

```yaml
services:
  new_relic: api.newrelic.com
  datadog: api.datadoghq.com
```

Then, **on the host** in your project directory:

```sh
export OP_DATADOG='op://Example/Datadog API Key/credential'
pi-sbx
```

**In Pi**, use the header Datadog expects to validate the key:

```text
!curl -fsS https://api.datadoghq.com/api/v1/validate -H "DD-API-KEY: $SBX_DATADOG"
```

No new kit, code or reinstall is needed for a host override. To disable this example, run `unset OP_DATADOG` on the host before the next launch.

### Example: New Relic (already configured)

1. Save a New Relic **user API key** in 1Password. On the key field, choose **Copy Secret Reference**.
2. **On the host**, export the copied `op://` reference, never the key itself. Launch Pi from the same terminal. No reinstall is needed.

   ```sh
   export OP_NEW_RELIC='op://Employee/New Relic API Key/credential'
   pi-sbx
   ```

3. **In Pi**, enter `!nr accounts`. The helper adds the header for you. To make the same NerdGraph request directly, enter:

   ```text
   !curl -fsS https://api.newrelic.com/graphql -H "API-Key: $SBX_NEW_RELIC" -H 'Content-Type: application/json' --data '{"query":"{ actor { accounts { id name } } }"}'
   ```

The sbx proxy replaces the placeholder in the outgoing header only for the configured hostname. Git and MCP handle authentication automatically when configured. For New Relic EU, set `new_relic: api.eu.newrelic.com` in your [host settings](#host-settings) and use that hostname in direct calls.

## Host settings

The main `config/*.yaml` files in this repository are the shared, working defaults. `make install` copies them into `~/.local/share/pi-sbx/config/`; do not edit those installed copies because updates replace them.

For your own settings, keep overrides **outside the checkout** in `~/.config/pi-sbx/`. Copy only a file you need to change. For example, from the pi-sbx checkout, to use Copilot Business:

```sh
mkdir -p ~/.config/pi-sbx
chmod 700 ~/.config/pi-sbx
cp -n config/providers.yaml ~/.config/pi-sbx/
chmod 600 ~/.config/pi-sbx/providers.yaml
nano ~/.config/pi-sbx/providers.yaml
```

In that file, change `copilot_host` to `api.business.githubcopilot.com` (or `api.enterprise.githubcopilot.com` for Enterprise). Leave the other fields intact. In nano, press Ctrl+O then Enter to save, and Ctrl+X to exit. For other settings, copy the corresponding file from the table below and edit that copy instead.

Each override replaces the matching default file **in full**; fields are not merged. Overrides must be regular files owned by you and not writable by others. They're validated on install and every launch. Launch a new sandbox to apply changes; no reinstall is needed for an installed launcher. Reinstalling won't overwrite them. To return to a default, remove only its override file.

| File                | Customize                                                                                                                                                                                                   |
| ------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `providers.yaml`    | Set `copilot_host` to `api.business.githubcopilot.com` or `api.enterprise.githubcopilot.com` for those plans. Keep account-specific model settings here.                                                    |
| `network.yaml`      | Exact approved HTTPS hostnames, including MCP and SSO.                                                                                                                                                      |
| `mcp.yaml`          | Map each optional server ID to the same hostname approved in the network file.                                                                                                                              |
| `apis.yaml`         | Direct API service IDs and hostnames. Only enabled when a secret reference is present.                                                                                                                      |
| `secrets.yaml`      | Optional default 1Password references, never raw secrets. An exported reference takes precedence.                                                                                                           |
| `certificates.yaml` | For a private CA, set `directory` to a trusted directory under `/opt` and `bundle` to the public PEM filename. Leave `include` null unless you need a trusted, secret-free shell file sourced in the guest. |

## Git and GitHub

Ask Pi to inspect changes, run tests or prepare a diff. GitHub remotes use HTTPS inside the sandbox, including when your checkout uses SSH on the host. Git uses your global name and email. For private repositories, use the sbx GitHub service or set `OP_GITHUB` to a repository-limited personal access token reference.

To sign commits yourself, tell Pi to leave changes uncommitted. Quit Pi, review the changes on your host, then stage and sign as usual:

```sh
git status
git diff
git diff --cached
git add -p
git commit -S
```

Use a standalone clone rather than a linked worktree that needs a parent `.git` directory. Review any changes to Git configuration or hooks before running host builds or committing.

## AWS MCP with host saml2aws (optional)

Plain `pi-sbx` does not enable AWS.

Sign in on the host and check the role before launching. For the default profile:

```sh
saml2aws login
aws sts get-caller-identity --profile default
pi-sbx --aws
```

`--aws` selects the host's `AWS_PROFILE`, then `AWS_DEFAULT_PROFILE`, then `default`.

## MCP and web search

Run `/mcp` in Pi to check connections. Remote servers are optional. Add the approved URLs to your host Pi configuration in `~/.pi/agent/mcp.json` and relaunch to enable them.

- **GitHub:** uses the sbx GitHub service by default. No separate MCP login is needed. `OP_GITHUB` switches GitHub MCP to the configured remote endpoint.
- **Other servers:** for a server named `tools`, add `tools: mcp.example.org` under `servers` in your host `mcp.yaml` and list the hostname under `allow.mcp` in your host `network.yaml`. Use the matching `mcpServers.tools.url` in host Pi. Run `/mcp login tools` or export `OP_TOOLS` before launch if the service accepts a bearer token.
- **Web search:** ask Pi to search public documentation. Exa receives the query, so leave out private code, logs and credentials.

If sign-in requires another SSO hostname, verify it first, then relaunch with `pi-sbx --oauth-host login.example.org`.

## What it doesn't do

- **Undo work.** Edits, commits, pushes and remote API actions survive sandbox removal.
- **Keep guest state.** Pi history, guest logins and tools installed outside the project disappear when you quit.
- **Share your signing keys.** Your home directory and SSH agent aren't mounted. Sign commits on the host.
- **Make credentials read-only.** Any sandbox process can use a configured grant against its approved host. Restrict permissions at the service.
- **Allow unrestricted internet access or prevent all data sharing.** Approved services can receive data from the sandbox.

## First-run checks and troubleshooting

`make install` installs the launcher. It doesn't change your workstation's sbx policy or sign you into services. If setup or launch fails, check the following:

| Symptom                                    | What to check on the host                                                                                                                                                                                           |
| ------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Installation fails or `pi-sbx` isn't found | Install Git, `make`, `uv` and Node.js 22+. Include `~/.local/bin` in `PATH`.                                                                                                                                        |
| Kit validation or loading fails            | Use a version of sbx that supports local v2 mixins with the shell agent (tested on 0.48.0). If local kits are disabled, contact your administrator.                                                                 |
| sbx isn't ready                            | Install the standalone `sbx` CLI, run `sbx login` and check `sbx policy ls --wide`. Only on a new, uninitialized setup, run `sbx policy init deny-all`. This affects all sandboxes. Don't reset an existing policy. |
| Startup reports unexpected access          | Disable clipboard image paste and proxy exceptions. Check `sbx secret ls --global --quiet`; only `github` and `copilot` are accepted globally.                                                                      |
| Copilot login fails                        | Run `/login github-copilot` in host Pi (`~/.pi/agent/bin/pi`), then relaunch.                                                                                                                                       |
| Missing MCP server or unexpected URL       | Check `mcpServers` in `~/.pi/agent/mcp.json`. Configured HTTPS URLs must match the hostnames in the active `mcp.yaml`. Include `github` if using `OP_GITHUB`.                                                       |
| Missing custom certificates                | Check your host `certificates.yaml` and verify the listed files exist.                                                                                                                                              |
| `verify ref failed`                        | Enable 1Password CLI desktop integration and check `op whoami`. Verify the vault, item and field. If titles are duplicated, use the item ID instead of the title.                                                   |
| Network request blocked                    | Check `sbx policy log`. Review the destination before changing your host `network.yaml` and relaunching.                                                                                                            |
| Interrupted session left a sandbox running | Run `sbx ls`, confirm the name printed at launch, then remove only that sandbox with `sbx rm --force NAME`.                                                                                                         |
