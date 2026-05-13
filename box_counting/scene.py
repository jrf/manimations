from manim import *
from PIL import Image
import numpy as np
from sklearn.linear_model import LinearRegression

class BoxCountingAnimation(Scene):
    def construct(self):
        image_path = "seg.jpg"
        try:
            img_pil = Image.open(image_path).convert('L')
        except FileNotFoundError:
            raise FileNotFoundError(f"Failed to load image at {image_path}")

        img_cv = np.array(img_pil)
        height_px, width_px = img_cv.shape
        aspect_ratio = width_px / height_px

        image_manim_width = config.frame_width * 0.45
        image_manim_height = image_manim_width / aspect_ratio
        if image_manim_height > config.frame_height * 0.9:
            image_manim_height = config.frame_height * 0.9
            image_manim_width = image_manim_height * aspect_ratio

        image_mobject = ImageMobject(image_path)
        image_mobject.height = image_manim_height
        image_mobject.width = image_manim_width
        image_mobject.to_edge(LEFT).shift(DOWN * 1.0)
        self.play(FadeIn(image_mobject))
        self.wait(0.5)

        box_sizes = [4, 8, 16, 32, 64, 128]
        box_counts = []
        
        # Pre-calculate box counts to determine plot ranges
        dummy_image_for_calc = image_mobject.copy()
        for size in box_sizes:
            _, _, count = self.create_grid_and_cells(size, size / aspect_ratio, dummy_image_for_calc, img_cv)
            box_counts.append(count)

        log_box_sizes = np.log([1/size for size in box_sizes])
        log_box_counts = np.log(box_counts)

        # Create axes for the plot
        axes = Axes(
            x_range=[min(log_box_sizes) - 0.5, max(log_box_sizes) + 0.5, 1],
            y_range=[min(log_box_counts) - 0.5, max(log_box_counts) + 0.5, 1],
            x_length=config.frame_width * 0.3,
            y_length=config.frame_height * 0.3,
            axis_config={"color": BLUE, "include_tip": False},
            y_axis_config={"label_direction": RIGHT}
        ).move_to(RIGHT*3).add_coordinates()
        x_label = MathTex(r"\log(1/r)", font_size=24).next_to(axes.x_axis, DOWN)
        y_label = MathTex(r"\log(N(r))", font_size=24).next_to(axes.y_axis, RIGHT, buff=0.2)
        plot_group = VGroup(axes, x_label, y_label)
        self.play(Create(plot_group))

        # Create table for results
        table_data = [["r"], ["N(r)"]]
        table = Table(table_data, h_buff=1).to_edge(UP, buff=0.1).to_edge(LEFT, buff=1).scale(0.6)
        self.play(Create(table))
        
        table_ul_corner = table.get_corner(UL)
        dots = VGroup()
        previous_grid = VGroup()
        previous_cells = VGroup()

        for i, size in enumerate(box_sizes):
            self.play(FadeOut(previous_grid), FadeOut(previous_cells))
            grid, cells, count = self.create_grid_and_cells(size, size / aspect_ratio, image_mobject, img_cv)
            
            self.play(Create(grid), run_time=0.5)
            self.play(FadeIn(cells), run_time=0.5)

            # Update table
            table_data[0].append(f"{size}")
            table_data[1].append(f"{count}")
            new_table = Table(table_data, h_buff=1).scale(0.6)
            new_table.move_to(table_ul_corner, aligned_edge=UL)
            self.play(ReplacementTransform(table, new_table), run_time=0.5)
            table = new_table

            # Update plot
            dot = Dot(axes.c2p(log_box_sizes[i], log_box_counts[i]), color=YELLOW)
            self.play(Create(dot))
            dots.add(dot)
            
            self.wait(0.5)
            previous_grid = grid
            previous_cells = cells

        # Linear regression and final result
        X = log_box_sizes.reshape(-1, 1)
        model = LinearRegression().fit(X, log_box_counts)
        slope = model.coef_[0]
        intercept = model.intercept_

        line = axes.plot(lambda x: slope * x + intercept, color=RED)
        self.play(Create(line))
        
        dimension_text = Text(f"Box-Counting Dimension: {abs(slope):.2f}", font_size=36).to_corner(UL)
        self.play(Write(dimension_text), FadeOut(table))
        self.wait(5)

    def create_grid_and_cells(self, num_cells_x, num_cells_y, image_mobject, img_cv):
        num_cells_x, num_cells_y = int(num_cells_x), int(num_cells_y)
        height_px, width_px = img_cv.shape
        image_manim_width = image_mobject.width
        image_manim_height = image_mobject.height

        cell_manim_width = image_manim_width / num_cells_x
        cell_manim_height = image_manim_height / num_cells_y

        grid_lines = VGroup()
        for i in range(num_cells_x + 1):
            x_pos = image_mobject.get_left()[0] + i * cell_manim_width
            line = Line(
                start=np.array([x_pos, image_mobject.get_bottom()[1], 0]),
                end=np.array([x_pos, image_mobject.get_top()[1], 0]),
                color=GRAY, stroke_width=0.5
            )
            grid_lines.add(line)
        for i in range(num_cells_y + 1):
            y_pos = image_mobject.get_bottom()[1] + i * cell_manim_height
            line = Line(
                start=np.array([image_mobject.get_left()[0], y_pos, 0]),
                end=np.array([image_mobject.get_right()[0], y_pos, 0]),
                color=GRAY, stroke_width=0.5
            )
            grid_lines.add(line)

        cells = VGroup()
        count = 0
        for j in range(num_cells_y):
            for i in range(num_cells_x):
                manim_x_start = image_mobject.get_left()[0] + i * cell_manim_width
                manim_y_start = image_mobject.get_bottom()[1] + j * cell_manim_height

                pixel_x_start = int(round((manim_x_start - image_mobject.get_left()[0]) / image_manim_width * width_px))
                pixel_y_start = int(round((image_mobject.get_top()[1] - (manim_y_start + cell_manim_height)) / image_manim_height * height_px))
                pixel_x_end = int(round((manim_x_start + cell_manim_width - image_mobject.get_left()[0]) / image_manim_width * width_px))
                pixel_y_end = int(round((image_mobject.get_top()[1] - manim_y_start) / image_manim_height * height_px))

                pixel_x_start = max(0, pixel_x_start)
                pixel_y_start = max(0, pixel_y_start)
                pixel_x_end = min(width_px, pixel_x_end)
                pixel_y_end = min(height_px, pixel_y_end)

                if pixel_y_start >= pixel_y_end or pixel_x_start >= pixel_x_end:
                    continue

                cell_region = img_cv[pixel_y_start:pixel_y_end, pixel_x_start:pixel_x_end]

                if 255 in cell_region:
                    count += 1
                    cell_rect = Rectangle(
                        width=cell_manim_width, height=cell_manim_height,
                        stroke_width=1, stroke_color="#A020F0", fill_opacity=0.5, fill_color="#A020F0"
                    )
                    cell_rect.move_to(np.array([
                        manim_x_start + cell_manim_width / 2,
                        manim_y_start + cell_manim_height / 2,
                        0
                    ]))
                    cells.add(cell_rect)
        
        return grid_lines, cells, count