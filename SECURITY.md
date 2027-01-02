# Security

## Reporting
Please use **Security → Report a vulnerability** in this repository. It is private. Do not open a public issue. Use made-up examples, without secrets, private footage or paths. This is a project of one person, so an answer can take some days. Only the newest version gets corrections.

## What protects you
- **No foreign program code runs.** 3D and 2D texts are read by HoshiFrame's own interpreter with limits on steps, depth, objects and time. It has no files, network, system calls, imports or classes. Displayed code is a picture.
- **Shaders** are checked, then tried in a separate process before the editor draws them.
- **Projects and asset packages** are data. Paths out of a package, links, programs and oversized files are refused. Scripts and links in an SVG are left out.
- **Exports, playback helpers and shader trials** run in processes of their own. They have a memory limit and are ended when they stop answering.
- **Agents** are off at first. The bridge is a named pipe of your Windows account, not a network port, with an encrypted key per session. Access is given per project. The address of the application is reachable while access is on, but projects you did not allow stay closed: agents can only ask you to open them. Agents cannot delete files, publish, install, run system commands, unlock tracks or give themselves access.
- **The microphone** is opened only by a button or key that a person presses. No agent tool can start it, and it is off during a pause.

## What stays inside the editor
These parts share the process of the editor, so a crash of a graphics driver or a video decoder there can end it: paused previews, light playback, drawing of shaders that passed their trial, the shader, 2D and 3D views, translation of scene texts, thumbnails, session videos, review clips, linked renders and microphone recording. A recording is written to the drive all the time, so it can be repaired. The recovery copy stays.

## Limits you should know
- Video, picture, font and model files are read by native libraries that are not sandboxed. Open files from strangers only when you trust them.
- Any program that runs under your Windows account can read the session keys and use an enabled bridge.
- An agent may send project data and pictures to its provider.
- An external MCP server that you add runs with your rights. HoshiFrame shows the exact command first and asks.
- The program is not signed, and no outside security review was made.
- With Full Editing Access an agent may import supported media from ordinary local folders without asking again. Choose *Edit with Review* or *Read Only* if you do not want that.
