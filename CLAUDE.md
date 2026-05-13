# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Mathematical animation scenes built with [Manim](https://www.manim.community/) (Community Edition). Each subdirectory is an independent animation project with its own `scene.py`.

## Environment Setup

- Python 3.13 managed via [mise](https://mise.jdx.dev/) (see `.mise.toml`)
- Virtual environment auto-created at `.venv/` by mise
- Install dependencies: `./installdeps` (runs `mise exec -- uv pip install -r requirements.txt`)
- LaTeX (required for `MathTex`/`Tex` rendering):
  ```sh
  brew install basictex
  sudo tlmgr update --self
  sudo tlmgr install standalone preview doublestroke relsize fundus-calligra rsfs jknapltx wasy wasysym physics dvisvgm.x86_64-linux dvisvgm
  ```

## Rendering

Use the justfile recipes:

```sh
just box-counting
just cantor-set
just hilbert-curve
just cobweb-plot
just all              # render everything
```

Default quality is 4K (2160p60). For quicker iteration: `just quality=l box-counting` (480p15).

## Scene Inspector

`utils/manim_inspector.py` validates scenes without rendering video. It detects out-of-bounds elements, overlapping mobjects, and illegible text by dry-running the scene and sampling animation states.

```sh
just inspect <path_to_scene.py> [SceneName]
```

Exits non-zero if any errors (not warnings) are found. Does not support `ThreeDScene`.

## Architecture

Each animation directory follows the same pattern:

- `scene.py` — a single Manim `Scene` subclass with a `construct()` method
- `media/` — Manim output directory (generated, not tracked)

Scenes import directly from `manim` and use standard scientific Python libraries (numpy, PIL, sklearn). There is no shared base class or cross-scene dependency — each scene is fully self-contained.
