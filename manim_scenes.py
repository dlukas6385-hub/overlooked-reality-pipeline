from manim import *


def _red_block_x(pos):
    return VGroup(
        Line(UL * 0.36, DR * 0.36, color="#ff3b30", stroke_width=10),
        Line(UR * 0.36, DL * 0.36, color="#ff3b30", stroke_width=10),
    ).move_to(pos)


def _badge(label: str, color: str = "#ff3b30", font_size: int = 28):
    txt = Text(label, font_size=font_size, color=color, weight=BOLD)
    box = SurroundingRectangle(
        txt,
        color=color,
        fill_color="#05080f",
        fill_opacity=0.9,
        stroke_width=3,
        buff=0.18,
        corner_radius=0.08,
    )
    return VGroup(box, txt)


class DelawareIceBlockadeMap(Scene):
    def construct(self):
        self.camera.background_color = "#070c14"

        # Safe inside 2.39:1 letterbox bars
        title = Text(
            "DELAWARE CROSSING — DEC 25, 1776",
            font_size=30,
            color="#f4efe6",
            weight=BOLD,
        ).move_to(UP * 2.35)

        # Horizontal Delaware River channel
        river_bank_top = Line(LEFT * 6.8 + UP * 0.62, RIGHT * 6.8 + UP * 0.62, color="#3b82f6", stroke_width=3)
        river_bank_bot = Line(LEFT * 6.8 + DOWN * 0.62, RIGHT * 6.8 + DOWN * 0.62, color="#3b82f6", stroke_width=3)
        river_fill = Rectangle(
            width=13.8,
            height=1.22,
            fill_color="#13335a",
            fill_opacity=0.92,
            stroke_width=0,
        )
        current_lines = VGroup(
            DashedLine(LEFT * 6.2 + UP * 0.25, RIGHT * 6.2 + UP * 0.25, color="#60a5fa", stroke_width=2, dash_length=0.35),
            DashedLine(LEFT * 6.2 + DOWN * 0.25, RIGHT * 6.2 + DOWN * 0.25, color="#60a5fa", stroke_width=2, dash_length=0.35),
        ).set_opacity(0.45)

        # Jagged floating ice chunks
        ice_positions = [
            (-5.4, 0.2, 0.48, 0.18, 0.15),
            (-2.1, -0.25, 0.55, 0.2, -0.18),
            (-0.7, 0.18, 0.45, 0.22, 0.22),
            (0.9, -0.15, 0.6, 0.22, -0.12),
            (2.2, 0.22, 0.5, 0.18, 0.28),
            (4.7, -0.2, 0.58, 0.2, -0.15),
            (5.9, 0.15, 0.42, 0.18, 0.12),
        ]
        ice_floes = VGroup(*[
            Rectangle(
                width=w,
                height=h,
                fill_color="#dbeafe",
                fill_opacity=0.55,
                stroke_color="#93c5fd",
                stroke_width=1.5,
            ).rotate(ang).move_to(RIGHT * x + UP * y)
            for x, y, w, h, ang in ice_positions
        ])

        self.play(
            Write(title),
            FadeIn(river_fill),
            Create(river_bank_top),
            Create(river_bank_bot),
            run_time=1.0,
        )
        self.play(FadeIn(current_lines), FadeIn(ice_floes), run_time=0.6)

        # Three planned crossings (upstream open, downstream blocked by ice)
        c1_pos = LEFT * 3.8
        c2_pos = ORIGIN
        c3_pos = RIGHT * 3.8

        block_2 = _red_block_x(c2_pos)
        lbl_2 = Text("DIVISION 2: BLOCKED", font_size=20, color="#ff6b6b", weight=BOLD).next_to(river_bank_bot, DOWN, buff=0.35).set_x(c2_pos[0])

        block_3 = _red_block_x(c3_pos)
        lbl_3 = Text("DIVISION 3: BLOCKED", font_size=20, color="#ff6b6b", weight=BOLD).next_to(river_bank_bot, DOWN, buff=0.35).set_x(c3_pos[0])

        lane_arrow = Arrow(
            c1_pos + UP * 1.12,
            c1_pos + DOWN * 1.12,
            buff=0,
            color="#fbbf24",
            stroke_width=7,
            max_tip_length_to_length_ratio=0.22,
        )
        pulse = Circle(radius=0.52, color="#f59e0b", stroke_width=6).move_to(c1_pos)
        lbl_1 = Text("McCONKEY'S FERRY\nWASHINGTON (OPEN)", font_size=19, color="#fbbf24", weight=BOLD, line_spacing=0.9).next_to(river_bank_top, UP, buff=0.55).set_x(c1_pos[0])

        self.play(Create(block_2), FadeIn(lbl_2), Create(block_3), FadeIn(lbl_3), run_time=1.0)
        self.play(Create(pulse), FadeIn(lbl_1), Create(lane_arrow), run_time=1.0)
        self.play(
            Indicate(pulse, scale_factor=1.32, color="#fef08a"),
            ice_floes.animate.shift(RIGHT * 0.45),
            run_time=1.2,
        )

        # Shock reveal badge
        badge = _badge("3 HOURS BEHIND SCHEDULE", color="#ff3b30", font_size=28).move_to(DOWN * 2.25)
        self.play(FadeIn(badge, shift=UP * 0.25), run_time=0.7)
        self.play(ice_floes.animate.shift(RIGHT * 0.55), run_time=4.0, rate_func=linear)


class TrentonMarchMap(Scene):
    def construct(self):
        self.camera.background_color = "#080d16"

        title = Text(
            "9-MILE SLEET MARCH — NO GUNPOWDER",
            font_size=30,
            color="#f4efe6",
            weight=BOLD,
        ).move_to(UP * 2.35)

        # Subtle diagonal sleet streaks
        sleet = VGroup(*[
            Line(
                LEFT * 6.5 + RIGHT * (i * 1.1) + UP * 2.0,
                LEFT * 7.2 + RIGHT * (i * 1.1) + DOWN * 1.8,
                color="#94a3b8",
                stroke_width=1.2,
                stroke_opacity=0.16,
            )
            for i in range(14)
        ])

        route = VMobject(color="#fbbf24", stroke_width=8).set_points_as_corners([
            LEFT * 4.8 + DOWN * 0.65,
            LEFT * 1.8 + UP * 0.55,
            RIGHT * 1.3 + DOWN * 0.35,
            RIGHT * 4.7 + UP * 0.75,
        ])

        start_dot = Dot(route.get_start(), radius=0.12, color="#e2e8f0")
        start_lbl = Text("McCONKEY'S FERRY\n3:00 AM", font_size=19, color="#cbd5e1", line_spacing=0.9).next_to(start_dot, DOWN, buff=0.28)

        end_ring = Circle(radius=0.26, color="#ef4444", stroke_width=5).move_to(route.get_end())
        end_dot = Dot(route.get_end(), radius=0.09, color="#ef4444")
        end_lbl = Text("TRENTON — 8:00 AM", font_size=21, color="#f87171", weight=BOLD).next_to(end_ring, UP, buff=0.28)

        hazard = Text("2 MEN FROZE TO DEATH EN ROUTE", font_size=19, color="#93c5fd", weight=BOLD).move_to(RIGHT * 0.1 + DOWN * 1.18)
        marcher = Dot(route.get_start(), radius=0.13, color="#fef08a")

        badge = _badge("ORDER: BAYONETS ONLY", color="#ff3b30", font_size=28).move_to(DOWN * 2.25)

        self.play(Write(title), FadeIn(sleet), run_time=0.9)
        self.play(FadeIn(start_dot), FadeIn(start_lbl), FadeIn(marcher), run_time=0.6)
        self.play(
            Create(route),
            MoveAlongPath(marcher, route),
            sleet.animate.shift(DOWN * 0.35 + LEFT * 0.25),
            run_time=2.6,
            rate_func=linear,
        )
        self.play(FadeIn(hazard, shift=UP * 0.15), run_time=0.6)
        self.play(
            Create(end_ring),
            FadeIn(end_dot),
            FadeIn(end_lbl),
            Indicate(end_ring, scale_factor=1.4, color="#fca5a5"),
            run_time=1.0,
        )
        self.play(FadeIn(badge, shift=UP * 0.25), run_time=0.7)
        self.play(sleet.animate.shift(DOWN * 0.45 + LEFT * 0.3), run_time=3.8, rate_func=linear)
