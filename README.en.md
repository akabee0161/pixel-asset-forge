# pixel-asset-forge

A toolkit that builds pixel art for games from plain-text grids. One character is one pixel, and the same text always produces the same PNG. Claude Code does most of the drawing; a person makes the requests and reviews the results.

*[日本語の README](README.md)*

<img src="docs/images/field.png" width="400" alt="A map of grassland with a house, trees, a river, and people"> <img src="docs/images/roran_walk.gif" alt="A character walking in four directions">

Both were made from text grids in this repository. For example, the 16 lines on the left become the sword on the right.

<table><tr><td>

```
................
............ooo.
...........oijo.
..........oijko.
.........oijko..
........oijko...
....o..oijko....
...ohooijko.....
...ohhijko......
....owwko.......
....oswso.......
..oosoosso......
.orqo..oo.......
.oqto...........
..oo............
................
```

</td><td><img src="docs/images/sword.png" alt="Pixel art of a sword"></td></tr></table>

## Features

- **Sketch:** reduce shapes such as ellipses and polygons to an outlined pixel art grid, then edit the grid from there
- **Draw:** build PNGs of faces, items, terrain, characters, larger creatures, side-view scenery, and fish from grids
- **Assemble:** lay terrain out as a map to check the seams, stand trees, houses, and people on it to check size and overlap, and stack parts into animation frames: body, hair, and equipment for characters, fins and tails for fish
- **Check:** test sizes, allowed colors, how easily neighboring colors can be told apart, and more
- **Export:** copy only the images listed in a mapping file into the game's folder

## Usage

You need Python 3.14 and [uv](https://docs.astral.sh/uv/).

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python tools/render.py assets/item/sword.txt   # writes the sword PNG to build/item/
.venv/bin/python tools/contact_sheet.py                  # puts every image on one sheet
```

To use it for a game, copy this whole repository into the game's repository and add the game's art there.

## How it's built

- **Art is text:** one line of a git diff is one row of the image, so you can see what changed, and an AI can fix a single pixel
- **Colors are used by name:** a grid refers to a purpose such as "blade, light", and the actual color lives in one place. Change it there and every image follows
- **Machines and people split the review:** the tools check the format and color differences; a person decides whether it is good art

## Development

```bash
.venv/bin/python tools/validate.py              # check the format of every grid
.venv/bin/python -m unittest discover -s tests  # test the tools
```

| Path | Contents |
|---|---|
| `assets/` | The grids the images are made from |
| `palette/` | Colors and their purpose names |
| `types/` | Rules for each type (size, structure) and reference art |
| `drafts/` | A sample sketch |
| `sheets/`, `sets/`, `layouts/` | How frames, objects, and maps are put together |
| `tools/`, `tests/` | The tools and their tests |

PNGs are written to `build/`, which is not kept in git.

## Documentation (in Japanese)

- [Guide](docs/guide.md): a tour of the tools and how to ask Claude for art
- [`CLAUDE.md`](CLAUDE.md): the rules Claude follows
- [`ISSUES.md`](ISSUES.md): known issues

## License and credits

[MIT License](LICENSE). The check for telling neighboring colors apart takes its approach and thresholds from [pixellint](https://github.com/Li-Mingshuang/pixellint) (MIT License).
