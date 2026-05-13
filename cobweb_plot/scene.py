
from manim import *

class CobwebPlot(Scene):
    def construct(self):
        # Define the function and the axes
        axes = Axes(
            x_range=[0, 1, 0.2],
            y_range=[0, 1, 0.2],
            axis_config={"color": BLUE},
        )
        labels = axes.get_axis_labels(x_label="x_n", y_label="x_{n+1}")

        # The function to iterate
        def func(x):
            return 3.8 * x * (1 - x)

        graph = axes.plot(func, color=WHITE)
        equation = MathTex("f(x) = 3.8x(1-x)", color=WHITE).to_edge(UP)

        # The line y=x
        line_y_eq_x = axes.plot(lambda x: x, color=YELLOW)
        line_lab = axes.get_graph_label(line_y_eq_x, label='y=x')
        line_lab.shift(UP * 0.5)


        self.add(axes, labels, graph, equation, line_y_eq_x, line_lab)

        # Cobweb plot
        x_0 = 0.2
        x_n = x_0
        path = VGroup()
        path.add(Dot(axes.c2p(x_n, 0)))

        for _ in range(100):
            y_n = func(x_n)
            p1 = Dot(axes.c2p(x_n, x_n))
            p2 = Dot(axes.c2p(x_n, y_n))
            p3 = Dot(axes.c2p(y_n, y_n))

            self.play(Create(Line(p1.get_center(), p2.get_center(), color=RED)), run_time=0.1)
            self.play(Create(Line(p2.get_center(), p3.get_center(), color=RED)), run_time=0.1)
            x_n = y_n

        self.wait()
