# Manimations

Mathematical animations built with [Manim Community Edition](https://www.manim.community/).

## Animations

| Animation | Description |
|-----------|-------------|
| **box_counting** | Box-counting dimension estimation on a binary image, with animated grid overlay and log-log regression plot |
| **cantor_set** | Iterative construction of the Cantor set with labeled interval fractions |
| **cobweb_plot** | Cobweb diagram for the logistic map f(x) = 3.8x(1-x) showing chaotic iteration |
| **hilbert_curve** | Progressive construction of Hilbert space-filling curves from order 1 through 8 |

## Setup

Requires [mise](https://mise.jdx.dev/), [uv](https://docs.astral.sh/uv/), and [just](https://github.com/casey/just).

```sh
./installdeps
```

LaTeX is required for math rendering. Install a minimal distribution:

```sh
brew install basictex
sudo tlmgr update --self
sudo tlmgr install standalone preview doublestroke relsize fundus-calligra rsfs jknapltx wasy wasysym physics dvisvgm.x86_64-linux dvisvgm
```

## Usage

Render individual animations:

```sh
just box-counting
just cantor-set
just hilbert-curve
just cobweb-plot
```

Render all:

```sh
just all
```

Default quality is 4K (2160p60). For faster previews:

```sh
just quality=l cobweb-plot   # 480p15
```

## Inspector

Validate a scene for layout issues (out-of-bounds elements, overlaps, illegible text) without producing video:

```sh
just inspect box_counting/scene.py BoxCountingAnimation
```
