# Asset packages (`.hoshiasset`)

An asset package carries one reusable asset of HoshiFrame Studio: a graphic, a scene, a title, an effect stack, a transition, a material, a light or camera setup, particles or an audio preset. It is a ZIP file. It holds data only. HoshiFrame never runs anything from a package.

## Contents

| Entry | Needed | Meaning |
|---|---|---|
| `manifest.json` | yes | The description and the content, UTF-8, at most 6 MB |
| `thumb.png` | no | A small picture |
| `files/<32 hex digits>.<ending>` | when used | Pictures (`png jpg jpeg webp bmp`), drawings (`svg`) and models (`glb obj`). The name is the start of the SHA-256 of the file |

No other entry is accepted.

## manifest.json

| Field | Meaning |
|---|---|
| `format` | Always `hoshi-asset` |
| `level` | Version of this format, now `1` |
| `id` | Worked out from the content. It is calculated again on import |
| `type` | `layers`, `effects`, `sound`, `transition`, `material` or `part` |
| `name`, `about`, `category`, `tags` | For people and for the search |
| `version` | Counts up when an asset is replaced |
| `made` | The version of HoshiFrame that saved it |
| `needs` | `app`: the oldest version that can use it. `fonts`: names of fonts. Fonts are never part of a package |
| `author`, `license` | Optional texts |
| `data` | The content, see below |

| Type | `data` |
|---|---|
| `layers` | A composition: `format`, `version`, `name`, `fps`, `layers`. Image layers and nested sequences are not supported |
| `effects`, `sound` | `items`: a list of effects as in a project |
| `transition` | `config`: one transition as in a project |
| `material` | `props`: material values. `shader`: a checked material shader or `null` |
| `part` | `text`: lines in the scene language. `kind`: the layer they belong to |

Paths inside `data` have the form `asset:<name in files/>`. Any other path is refused.

## Checks on import

- Sizes, number of entries and compression ratio have limits. Encrypted entries, links, unknown names and names that appear twice are refused.
- Every file is read by HoshiFrame's own reader and must match its name and its hash.
- Unknown fields, layer kinds, effects or newer format levels stop the import with a message that says what is missing.
- The asset is used once in an empty project. Scene texts run in the restricted scene language with its normal limits. Shaders are checked, and are tried in a separate process before they are drawn.
- A missing font does not stop the import. The panel names it, and the standard font is used until it is there.

## Where assets are kept

`%LOCALAPPDATA%\HoshiFrame\Library`. Pictures and models of a removed asset stay in `Library\files`, because projects may still use them. Nothing is sent anywhere.
