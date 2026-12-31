# Historical setup • superseded by README.md and MCP_SETUP.md

# HoshiFrame Studio v0.1.1 • Windows development build

Open Launch.cmd in the Desktop project folder. It uses the existing private .venv and Python 3.14. No standalone installer yet. The source tree is local. No accounts, uploads or client configuration changes are required.

## Editing
- Click the timeline to focus it. V selects, C cuts. Drag clip edges to trim. Right-click a track label to lock it. Left-click to mute or hide. S toggles snapping to neighboring edges and markers.
- Y slips the source window. N rolls the cut to a touching next clip. U slides between two touching neighbors. B trims and shifts later same-track clips. Drag horizontally in the chosen mode and return to V. Q or W removes material up to or after the playhead within the selected clip and closes the gap on that track.
- Ctrl+D duplicates at the playhead. Ctrl+Alt+C and Ctrl+Alt+V copy and paste base parameters and FX, excluding animation keys. Use the diamond beside scale, opacity or gain for linear keyframes. Shift-click removes a key.
- Choose Effects in the top-right selector to search, stack, toggle or reorder effects. Wipe in and Slide in reveal the selected clip over what is below it. Overlap V2 over V1 for a transition. Entrance length uses frames. Mirror is a switch. Scopes displays an RGB histogram, RGB parade, approximate luma waveform and vectorscope sampled from the current preview. These are SDR monitoring aids.
- Render → Test and select encoder runs generated 640 × 360 jobs in child processes. Select a passing encoder for this editor session. CPU MPEG-4 remains the default. If your resolution or drivers cause hardware failure, retry with CPU. Exports use the sequence dimensions. No silent quality reductions.

## Assistant Settings
1. Open the intended project and go to Agent → Assistant Settings → MCP Servers. Enable the server. It starts in Read mode. Share access only with trusted software. The session is bound to the absolute project path.
2. Pick the client. Copy the generated configuration or command. HoshiFrame does not touch client settings. Back up your configuration before merging only the hoshiframe entry. Codex and Claude Code have generated CLI registration commands. The other launch commands are stdio process commands for a client to run.
3. Use Test connection to launch a short-lived MCP SDK client and check the project ID. This verifies the bridge independently of any named third-party app. Restart or reconnect your external client and call get_application_status. Verify the returned project ID. Active counts are bridge process IDs with recent tool traffic or heartbeats (12 second expiry), not proof of a configured provider account.
4. For writes, select Edit in MCP Permissions. Leave per-transaction review on. Permissions changes rotate credentials. Restart the client process. Review details within 20 seconds. Use track locks and undo. Agent operations do not save the project automatically beyond normal recovery snapshots. Save manually after review.
5. Disable the server to revoke access. Save As and closing the project also revoke it. Remove only the hoshiframe client entry if no longer needed. If another instance has the same project open, close it before connecting. Never open untrusted project files.

Client configuration references used for generated snippets
- [Codex TOML and CLI](https://developers.openai.com/codex/mcp/)
- [Claude Code CLI](https://code.claude.com/docs/en/mcp)
- [Claude Desktop JSON](https://modelcontextprotocol.io/docs/develop/connect-local-servers)
- [VS Code classic .vscode/mcp.json](https://code.visualstudio.com/docs/copilot/reference/mcp-configuration) uses servers. The portable Copilot file uses mcpServers instead.
- [Cursor mcp.json](https://cursor.com/docs/context/mcp) and [Antigravity mcp_config.json](https://antigravity.google/docs/mcp) use mcpServers. Check the exact client version and scope before merging.

## Compact assistant workflow
Start with get_application_status and project_context. Keep the revision and request project_context(since=revision) next time. Change summaries retain up to 64 revisions and return at most 12 with at most 10 changed clip IDs per entry. Use inspect_timeline and list_media for details in pages of 50. After reconnection refresh the full summary.

Run analyze_timeline on a narrow range, then get_contact_sheets for visual confirmation. Frame ranges are half open. Use fast for uniform samples, balanced or detailed for local changes, motion to prioritize large differences. The first representative is always the range start. Use count 1 for a targeted frame. The analysis uses downsampled RGB differences and up to 100 ms of PCM per sampled position. Quiet, dark, duplicate, clipping and cut flags are estimates. No transcript or semantic understanding is implied. Results use a session RAM cache with a 16 MiB serialized payload budget, ten-minute expiry, automatic clearing on revoke and release_analysis for early cleanup.

Use get_skills with no name to discover enabled project instructions. Retrieve one by name. Imported text starts disabled. Review all instructions as untrusted guidance. Use grade_clips for up to 16 clips and batch_operations for 1–50 changes. Example batch payload

```json
{"operations":[{"action":"effects","id":"CLIP_ID","items":[{"name":"Vignette","amount":30,"enabled":true}]},{"action":"set","id":"CLIP_ID","key":"contrast","value":108}]}
```

The effects operation replaces the stack. Preserve any existing entries. Other operations include append, move, duplicate, split, trim, roll, slip, slide, ripple_trim, delete, ripple, attributes, keyframe, mix and remove_ranges. Use detect_silence on a source clip of at most 120 seconds. Review the returned clip-relative frame ranges before remove_ranges. Removing ranges shifts later material on that track only. Avoid it on synchronized independent tracks unless you intend to retime them. Undo and redo operate on shared history. This is energy detection, not speech recognition.
