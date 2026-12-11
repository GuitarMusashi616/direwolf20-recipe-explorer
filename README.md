# Recipe Explorer: FTB Presents Direwolf20 1.21

**Live site: https://guitarmusashi616.github.io/direwolf20-recipe-explorer/**

Or open `index.html` locally in any browser (it works straight from disk), or run `python serve.py` to host it on your network.

## What's in it
- **24,378 recipes** across **387 recipe types**, for **22,960 items, fluids and chemicals**. They come from every mod jar (including nested jars), NeoForge, vanilla 1.21.1 and the pack's KubeJS data/scripts. Recipe conditions (`mod_loaded`, `tag_empty`, …) are evaluated, and the KubeJS removals, additions and input replacements are applied.
- **Catalysts**: each recipe type shows the machine/station that runs it (furnace, Crusher, Inscriber, Enrichment Chamber, Mechanical Press, …). Click a type name to see all of its recipes. Press `U` on a machine to see what it processes.
- **Difficulty**:
  - *depth* is the number of crafting steps in the cheapest chain, counted from raw materials.
  - *mod depth* counts only prerequisites from the same mod, so it shows how deep a mod's own progression goes.

## Controls
| Key | Action |
|---|---|
| `R` / left-click | how to make the hovered item (or the hovered recipe's output) |
| `U` / right-click | what the hovered item is used for |
| `E` | expanded view of the hovered recipe: full crafting tree, raw-material totals, machines needed and every side recipe |
| hover | tooltip with the item's easiest recipe |
| `Backspace` / `Alt+←` | back |
| `/` or `Ctrl+F` | search |

Search syntax: plain words (all must match), `@mod`, `#tag`, `$recipetype`, `-exclude`. The dropdown next to the search box chooses whether it matches outputs, ingredients or both.

## Rebuilding after a pack update
```
python tools/rebuild.py
```
This takes about 40 s and rewrites `data.js` and `icons/`. If the KubeJS scripts changed, refresh `build/kubejs_out.json` first; `tools/rebuild.py` explains how.

## Limits
Some recipes are created by mods in code at runtime rather than shipped as data files, and those aren't included. Examples are JAOPCA's generated ore processing and a few "special" crafting recipes. A few hundred items with code-rendered models show a lettered placeholder instead of an icon.
