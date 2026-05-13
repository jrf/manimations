
from manim import Scene, Text, VGroup, Write, ReplacementTransform, Create, RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE, PINK, TEAL, UP, DOWN, VMobject, BLACK
import numpy as np

class HilbertCurveScene(Scene):
    def construct(self):
        self.camera.background_color = BLACK
        order = 8
        colors = [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE, PINK, TEAL]

        def hilbert_points(order):
            def hilbert(x, y, xi, xj, yi, yj, n):
                if n <= 0:
                    return [np.array([x + (xi + yi) / 2, y + (xj + yj) / 2, 0])]
                else:
                    points = []
                    points.extend(hilbert(x, y, yi / 2, yj / 2, xi / 2, xj / 2, n - 1))
                    points.extend(hilbert(x + xi / 2, y + xj / 2, xi / 2, xj / 2, yi / 2, yj / 2, n - 1))
                    points.extend(hilbert(x + xi / 2 + yi / 2, y + xj / 2 + yj / 2, xi / 2, xj / 2, yi / 2, yj / 2, n - 1))
                    points.extend(hilbert(x + xi / 2 + yi, y + xj / 2 + yj, -yi / 2, -yj / 2, -xi / 2, -xj / 2, n - 1))
                    return points
            return hilbert(0.0, 0.0, 1.0, 0.0, 0.0, 1.0, order)

        title = Text("Hilbert Curve", font_size=48).to_edge(UP)
        self.play(Write(title))

        curves = VGroup()
        for i in range(1, order + 1):
            points = hilbert_points(i)
            path = VMobject(stroke_color=colors[i-1], stroke_width=2)
            path.set_points_as_corners(points)
            path.set_height(5).center().shift(DOWN)
            curves.add(path)

        for i in range(order):
            if i == 0:
                self.play(Create(curves[i]))
            else:
                self.play(ReplacementTransform(curves[i-1], curves[i]))
            self.wait(0.5)

        self.wait(2)
