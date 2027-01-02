# Privacy

HoshiFrame Studio has no account, no telemetry, no advertising and no automatic upload. It does not look for updates.

**It uses the internet only** when you approve the download of an optional voice (from Hugging Face), or connect an external MCP server with a web address.

**AI agents.** Access is off until you turn it on. An agent program such as Codex or Claude then reads project data, pictures and sound measurements and may send them to its provider under its own terms. HoshiFrame shows what it does. You can pause or stop it at any time.

**On your computer**

| Place | Content |
|---|---|
| `%LOCALAPPDATA%\HoshiFrame` | Logs, recordings of agent sessions, your assets, imported fonts, drafts, checked shaders |
| Registry `HKEY_CURRENT_USER\Software\HoshiFrame` | Settings, recent projects, permissions |
| Microphone recordings | WAV files in the folder *Recordings* beside the project, or the folder you choose. The microphone is on only while you record or test it. Nothing is uploaded |
| Waveforms | Highest and lowest sound levels of used files in `%LOCALAPPDATA%\HoshiFrame\Waves`, at most 300 MB. They can be deleted |
| Folder of a project | The project, a backup copy, proxies |

A report about a media file (*Copy report*) holds no file name and no folder. Project files hold the full paths of your media. *Collect project and files* uses paths inside the new folder instead. A video of an agent session is drawn from the recorded edits, never from your screen.
