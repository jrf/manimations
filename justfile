export PYTHONWARNINGS := "ignore::SyntaxWarning"

quality := "k"

setup:
    ./installdeps
    brew install basictex
    eval "$(/usr/libexec/path_helper)" && sudo tlmgr update --self
    eval "$(/usr/libexec/path_helper)" && sudo tlmgr install standalone preview doublestroke relsize fundus-calligra rsfs jknapltx wasy wasysym physics dvisvgm.x86_64-linux dvisvgm

render dir scene:
    cd {{dir}} && manim -pq{{quality}} scene.py {{scene}}

box-counting:
    just render box_counting BoxCountingAnimation

cantor-set:
    just render cantor_set CantorSet

hilbert-curve:
    just render hilbert_curve HilbertCurveScene

cobweb-plot:
    just render cobweb_plot CobwebPlot

all:
    just box-counting
    just cantor-set
    just hilbert-curve
    just cobweb-plot

inspect file scene="":
    python utils/manim_inspector.py {{file}} {{scene}}
