# Installation
Windows x64. Tested on Windows 11. The program is **not signed**.

## Check the download
```powershell
Get-FileHash .\HoshiFrame-Studio-0.2.1-Windows-x64-Setup.exe
```
The value must be the one in `SHA256SUMS.txt` of the same release. Windows SmartScreen may still say that the publisher is unknown. If the value is right and you trust this project, choose *More info → Run anyway*. If it differs, delete the file. Never turn off Windows security for it.

## Installer
Start the Setup file. It installs for your account into `%LOCALAPPDATA%\Programs\HoshiFrame Studio`, without administrator rights. You can choose another folder, a desktop shortcut, the connection of `.hoshiproject` files, and the command `hoshiframe` in PATH.

**Unattended**
```powershell
.\HoshiFrame-Studio-0.2.1-Windows-x64-Setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS="fileassoc,addtopath" /LOG="$env:TEMP\hoshiframe-setup.log"
```
| Option | Meaning |
|---|---|
| `/DIR="D:\Apps\HoshiFrame"` | Another folder |
| `/TASKS="fileassoc,desktopicon,addtopath"` | Exactly these extras. `/TASKS=""` for none |
| `/ALLUSERS` | For all users. Needs administrator rights and was not tested |

Exit code 0 means installed. Setup stops without a change while the editor is open. `Start-Process -Wait` waits for the end.

**Update.** Save, close the editor and start the new Setup. It replaces the program files only. Agent connections of the old version are closed. Then restart Codex or Claude once, so that it starts the new connection program. The registration stays as it is.

**Uninstall.** Windows Settings → Apps, or unattended `"%LOCALAPPDATA%\Programs\HoshiFrame Studio\unins000.exe" /VERYSILENT`. Projects, recordings and settings **stay**.

## Portable
Unpack the whole ZIP into a folder of your own and start `HoshiFrame Studio.exe`. To move it, close it first and move the folder. To remove it, delete the folder. For agents, repeat `hoshiframe.exe mcp setup --client … --force` after moving. The portable copy uses the same settings as an installed one.

## Where your data is
| Place | Content |
|---|---|
| The folders you choose | Projects and recordings. Never touched by Setup |
| `%LOCALAPPDATA%\HoshiFrame` | Your assets, imported fonts, logs, drafts |
| Registry `HKEY_CURRENT_USER\Software\HoshiFrame` | Settings and recent projects |

To remove everything, delete the last two by hand. Look for your own assets first.

## Commands
The installer puts `hoshiframe.exe` into its folder, and into PATH when you choose that. A new terminal is needed afterwards.

| Command | Does |
|---|---|
| `hoshiframe` | Start the editor |
| `hoshiframe --version` | Print the version |
| `hoshiframe --doctor [report.json]` | Check graphics, encoders, an export, sound output and the agent connection. No window, no internet. 0 means usable |
| `hoshiframe --open <project>` | Open a project |
| `hoshiframe mcp status` | Server command, running editor and access, as JSON |
| `hoshiframe mcp setup --client codex\|claude` | Register the MCP server with that client |
| `hoshiframe mcp config --client <name>` | Only print the settings |
| `hoshiframe mcp serve` | The MCP server. Started by a client |

Without PATH: `& "$env:LOCALAPPDATA\Programs\HoshiFrame Studio\hoshiframe.exe" --version`

## From source
See [Build](docs/BUILD.md).

## Optional speech
Local voices and speech recognition are not part of any package, because the models and their libraries are large and have licenses of their own. The editor works fully without them. In a **source** folder, with [uv](https://docs.astral.sh/uv/):
```powershell
uv venv --python 3.12 .ai
uv pip install --python .ai/Scripts/python.exe kokoro==0.9.4 transformers==4.57.6 torch==2.9.1 numpy==2.3.5 misaki[en]==0.9.4 https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
```
Recognition expects [Whisper Base](https://huggingface.co/openai/whisper-base), revision e37978b90ca9030d5170a5c07aadb050351a65bb, in the Hugging Face cache of the user. Voices of [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) can be downloaded in the Voice window after you agree. In an installed copy the folder `.ai` belongs into `app`, which an update replaces. This was not tested. Packages: [SPEECH_DEPENDENCIES.md](SPEECH_DEPENDENCIES.md).
