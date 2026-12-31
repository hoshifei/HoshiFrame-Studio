# Extending HoshiFrame Studio
Extensions are **data**. There is no interface for plugins with program code of others, and none is promised. For new program parts, change the source and see [CONTRIBUTING.md](../CONTRIBUTING.md).

| You want | Use | Description |
|---|---|---|
| A new effect, background, transition or 3D material | A shader | [Shaders](SHADERS.md) |
| A 3D scene or object | The scene language | [Language](../CREATIVE_CODING_API.md), [3D](../PROCEDURAL_3D.md) |
| Graphics, titles, charts | The 2D language | [2D graphics](2D_GRAPHICS.md) |
| Something reusable to give to others | An asset package, `.hoshiasset` | [Format](ASSET_PACKAGES.md) |
| A simple color preset | A grade file, `.hoshiplugin` | [Grade API](../plugins/README.md) |
| Your own program that edits | An MCP client | [MCP setup](../MCP_SETUP.md), [all tools](MCP_API.md) |
| Tools of another MCP server for your agent | Agent → Assistant Settings → External servers | [MCP setup](../MCP_SETUP.md#other-mcp-servers) |

Give a license with everything you share. Assets have fields for author and license.
