# AI agents and MCP
Optional. An agent such as Codex or Claude can use 54 tools of a running HoshiFrame Studio. HoshiFrame itself contains no AI model and needs no account. Your agent program may send project data and pictures to its provider.

## Set it up
**1. Register the server.** Once for each client.
```powershell
hoshiframe mcp setup --client codex
hoshiframe mcp setup --client claude
```
This calls the client's own `mcp add` command. An existing entry named `hoshiframe` is only replaced with `--force`. If the client is not in PATH, the command prints what to run. If `hoshiframe` is not in PATH, use `%LOCALAPPDATA%\Programs\HoshiFrame Studio\hoshiframe.exe`.

For Claude Desktop, VS Code, Cursor, Antigravity and others, print the settings and merge only the entry `hoshiframe`:
```powershell
hoshiframe mcp config --client claude-desktop
```

**2. A person turns on access.** Open a project, then Agent → Assistant Settings → MCP Servers. Turn on the server and choose *Always for all projects*. No command and no agent can do this.

**3. Restart the client** and let it call `get_application_status`. `hoshiframe mcp status` shows whether the editor runs and which access is on.

The packaged program brings its own Python for the server. Nothing else has to be installed.

## Access
| Level | The agent may |
|---|---|
| Read Only | look at the project, pictures and sound measurements |
| Edit with Review | propose changes, each waits for you |
| Full Editing Access | import, edit, save and export without a question for each step. This is the first choice when you turn the server on |

Change the level, pause the agent under *Live agents*, or turn the server off at any time. Turning it off makes the keys useless at once. Every edit can be undone.

**Agents can never** start or test a microphone, delete or overwrite files, publish, install, run system commands, unlock tracks, or change their own access. A voice download and the first start of an external server always ask you.

**Agents and recording.** Only a button or key pressed by a person turns the microphone on. Agents can edit the finished recording.

## For the agent
Suggested order: `get_application_status`, `project_context`, `production` start, `studio_catalog`, `batch_operations`, `preview_range`, `check_project`, `save_project`, `export_project`, `production` finish. `scene_3d`, `graphics_2d` and `shaders` each begin with the action `guide`.

```json
{"revision": 12, "idempotency_key": "look-1", "operations": [
  {"action": "effects", "id": "CLIP_ID", "items": [{"name": "Vignette", "amount": 30, "enabled": true}]},
  {"action": "set", "id": "CLIP_ID", "key": "contrast", "value": 108}
]}
```
Everything in one batch works or nothing does. All tools: [MCP_API.md](docs/MCP_API.md).

## Problems
| Message | Help |
|---|---|
| HoshiFrame does not answer | Start it, open a project and check that the server is on |
| Access is only for the open project | Choose *Always for all projects*, or register the one project from the settings window |
| `stale_revision` | Somebody edited. Read `project_context` again |
| An old tool list after an update | Restart HoshiFrame Studio and then the client |
| The portable folder was moved | Run `hoshiframe.exe mcp setup --client … --force` again |

## Other MCP servers
Agent → Assistant Settings → External servers connects local programs (stdio), Streamable HTTP and SSE, with tools, texts and pictures. Not supported: OAuth, resources, prompts, sampling and elicitation. You install the server yourself. HoshiFrame shows the exact command before the first start, and each tool can be Ask, Allow or Block. A local server runs with your rights and can read your files.

## Tested
A Python MCP client against the packaged program, and Codex CLI 0.154.0 with version 0.1.x. Claude Code, Claude Desktop, VS Code, Cursor and Antigravity were **not** tested by the automatic tests.

Client documentation: [Codex](https://developers.openai.com/codex/mcp/) · [Claude Code](https://code.claude.com/docs/en/mcp) · [Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers) · [VS Code](https://code.visualstudio.com/docs/copilot/reference/mcp-configuration) · [Cursor](https://cursor.com/docs/context/mcp)
