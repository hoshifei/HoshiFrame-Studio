# Editing with an agent
How an agent such as Codex edits a real recording, for example 14 to 20 minutes of gameplay. For the connection see [MCP setup](../MCP_SETUP.md).

## You set this up once
1. Register HoshiFrame Studio with the client, once: `hoshiframe mcp setup --client codex`, or the button *Register now* in Agent → Assistant Settings.
2. Open your project and turn on the MCP server. *Full Editing Access* and *Always for this project* are the normal choice.

You do **not** have to register again for another project, a copy, a new name, or after a restart. You do **not** need *Always for all projects*.

## Which project does the agent work in?
An agent works in one project until it chooses another one.

| What happens | What the agent gets |
|---|---|
| You restart HoshiFrame, the client or both | The connection comes back by itself. The agent opens its project with `select_project` |
| You open another project in the middle of its task | `other_project`. Nothing is read or changed there. The agent returns with `select_project`, or asks you |
| You open a project you never allowed | `project_not_allowed`. It sees nothing of it, not even the name |
| The agent makes a copy, uses Save As or renames | The connection moves along. The copy is allowed like its original |
| You turn access off | Every connection ends at once |

A registration can be bound to one project (*Bind this registration to the open project only*). Then every other project is refused, also copies.

## Working copies
`duplicate_project` makes a copy in a folder of its own and continues there. It returns `project` (the new ID), `path`, `folder`, `revision` and `original`. The original file is not changed. Undo history is kept, and media is shared, not copied. With `open=false` only the file is written, and `select_project` chooses it later. `save_project` with `collect=true` also copies all media.

## A gameplay edit, step by step
| Step | Tools |
|---|---|
| Work in a copy | `duplicate_project` |
| Import the recording, pictures, GIFs, music | `import_media`. Look at `failed` and `not_placed` in the answer |
| A second sound track, such as the microphone | `sounds` in the media entry says how many there are. `manage_media extract_audio` with `track=2` and `clip` places it in step |
| Find places | `detect_silence`, `find_scenes`, `analyze_timeline`, `preview_range` |
| Cut and close gaps on all tracks together | `batch_operations` with `extract` and every track in `targets`. Start at the end, so earlier places stay right |
| Zoom | `transform` with `at` and `key=true` at two places |
| Memes, sounds, captions | `overwrite` with `only=true` on V2, `tone` or `asset`, `caption`, layers with a preset |
| Music under the voice | `ducking`, `mix` |
| Check and export | `check_project`, `save_project`, `export_project` |

Up to 300 operations fit in one batch, and each batch is one undo step. Long recordings play from proxies, exports use the original.

## Errors
Every error that needs a decision ends with a line of JSON: `code`, `kind`, `retry` and `recover`.

| `kind` | Meaning |
|---|---|
| `temporary` | Wait and repeat. The connection repairs itself |
| `permission` | Only the user can change this |
| `invalid_reference` | The project, clip or file is not there. Read the IDs again |
| `conflict` | Somebody edited. Read `project_context`, then repeat |
| `unsupported` | It needs another way, for example a converted file |
| `invalid_request` | The request is wrong. The text says where |
| `bug` | A fault in HoshiFrame Studio. Please report it |
