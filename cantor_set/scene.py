from manim import Scene, Text, Write, VGroup, Line, FadeIn, ReplacementTransform, FadeOut, MathTex, UP, DOWN, BLUE, GREEN, YELLOW, ORANGE, RED, PURPLE, LEFT, RIGHT
from fractions import Fraction
import numpy as np

class CantorSet(Scene):
    def construct(self):
        title = Text("Cantor Set").to_edge(UP)
        self.play(Write(title))

        colors = [BLUE, GREEN, YELLOW, ORANGE, RED, PURPLE]
        
        # Initial line
        initial_line = Line(np.array([-4, 2, 0]), np.array([4, 2, 0]))
        initial_line.interval = (Fraction(0), Fraction(1))
        lines = VGroup(initial_line)
        lines.set_color(colors[0])

        initial_label = MathTex("\\left(0, 1\\right)", font_size=36).next_to(initial_line, UP, buff=0.15)
        initial_label.set_color(colors[0])

        self.play(FadeIn(lines), Write(initial_label))
        self.wait(1)

        vertical_spacing = 1.0

        for i in range(5):
            # 1. The Drop and Color Change
            shifted_lines = lines.copy().shift(DOWN * vertical_spacing)
            shifted_lines.set_color(colors[(i + 1) % len(colors)])
            
            self.play(ReplacementTransform(lines.copy(), shifted_lines))
            self.wait(1)

            # 2. The Middle Fade-Out and Labeling
            outer_thirds = VGroup()
            middle_thirds = VGroup()
            new_labels = VGroup()
            
            for line in shifted_lines:
                start, end = line.get_start(), line.get_end()
                p1, p2, p3, p4 = start, start + (end - start)/3, end - (end - start)/3, end
                
                left_line = Line(p1, p2)
                right_line = Line(p3, p4)
                
                outer_thirds.add(left_line, right_line)
                middle_thirds.add(Line(p2, p3))

                parent_interval = getattr(line, 'interval', (Fraction(0), Fraction(1)))
                parent_start, parent_end = parent_interval
                interval_len = parent_end - parent_start

                left_interval = (parent_start, parent_start + interval_len / 3)
                right_interval = (parent_end - interval_len / 3, parent_end)

                left_line.interval = left_interval
                right_line.interval = right_interval

                if i < 5:
                    def format_frac(f):
                        if f.denominator == 1:
                            return str(f.numerator)
                        return f"\\frac{{{f.numerator}}}{{{f.denominator}}}"

                    left_text = f"\\left({format_frac(left_interval[0])}, {format_frac(left_interval[1])}\\right)"
                    right_text = f"\\left({format_frac(right_interval[0])}, {format_frac(right_interval[1])}\\right)"
                    
                    font_size = 30 - 6 * i
                    buff = 0.15
                    if i >= 3:
                        buff = 0.1
                    if i == 4:
                        font_size = 10

                    left_label = MathTex(left_text, font_size=font_size).next_to(left_line, UP, buff=buff)
                    right_label = MathTex(right_text, font_size=font_size).next_to(right_line, UP, buff=buff)
                    if i == 2:
                        shift_amount = 0.2
                    elif i == 3:
                        shift_amount = 0.8
                    elif i == 4:
                        shift_amount = 1.5
                        left_label.shift(LEFT * shift_amount)
                        right_label.shift(RIGHT * shift_amount)
                    new_labels.add(left_label, right_label)

            outer_thirds.set_color(shifted_lines.get_color())
            middle_thirds.set_color(shifted_lines.get_color())
            if i < 5:
                new_labels.set_color(shifted_lines.get_color())
            
            self.remove(shifted_lines)
            self.add(outer_thirds, middle_thirds)

            if i < 5:
                self.play(FadeOut(middle_thirds), Write(new_labels))
            else:
                self.play(FadeOut(middle_thirds))
            self.wait(1)
            
            lines = outer_thirds
