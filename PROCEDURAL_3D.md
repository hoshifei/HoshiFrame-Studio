# 3D in HoshiFrame

Open the workspace **Creative Coding**, choose a template or New scene, and change the text. The picture follows when the text is right. A mistake is shown with its line, and the last good picture stays. Click an object to select it, drag it, or change its values in Properties: each change is written into the text. Keyframes, revisions, sound and files are in the same panel. The scene is an ordinary layer on the timeline.

## Two kinds of layers
- **3D Scene**: the full renderer. Language: [Creative coding API](CREATIVE_CODING_API.md).
- **Procedural 3D**: the first, line-based kind. It is kept so that older projects look the same.

## Decision about the engine
Measured with one 1080×1920 picture with transparency:

| | Own OpenGL 3.3 | Three.js in a web page | ModernGL |
|---|---|---|---|
| Time for one picture | 22.8 ms | 189.6 ms | Not measured, it wraps the same calls |
| Memory | Inside the application | 842 MB more | Inside the application |
| New dependency | None | Large JavaScript files | One package |
| Path to the export | Texture in the same context | Read back and send between processes | Same context |
| Without a graphics card | Software OpenGL of Qt | Software of the browser | Needs a driver |

HoshiFrame uses its own OpenGL renderer. The cost: features such as reflections between objects or animated models have to be written here, while Three.js has them.

## Limits
See Known limits in [status](DEVELOPMENT_STATUS.md). Budgets: 12 million triangles, 1 million particles, 1500 objects, 8 lights at one time. The console warns before a scene becomes slow.
