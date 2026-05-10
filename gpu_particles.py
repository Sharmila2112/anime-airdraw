import cv2
import mediapipe as mp
import moderngl
import moderngl_window as mglw
import numpy as np
import random
import math


class TrailPoint:

    def __init__(self, x, y):

        self.x = x
        self.y = y

        self.life = 1.0

        self.size = random.uniform(
            0.015,
            0.04
        )

        self.r = random.uniform(
            0.5,
            1.0
        )

        self.g = random.uniform(
            0.0,
            0.3
        )

        self.b = random.uniform(
            0.8,
            1.0
        )

    def update(self):

        self.life -= 0.025

        self.size *= 0.98

    def alive(self):

        return self.life > 0


class AnimeAuraRenderer(mglw.WindowConfig):

    gl_version = (3, 3)

    title = "Anime Aura Engine"

    window_size = (1280, 720)

    resizable = True

    vsync = False


    def __init__(self, **kwargs):

        super().__init__(**kwargs)

        self.ctx.enable(moderngl.BLEND)

        self.ctx.blend_func = (
            moderngl.SRC_ALPHA,
            moderngl.ONE
        )

        self.cap = cv2.VideoCapture(0)

        self.mp_hands = mp.solutions.hands

        self.hands = self.mp_hands.Hands(
            max_num_hands=1,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7
        )

        self.hand_x = 0.0
        self.hand_y = 0.0

        self.trails = []

        self.max_trails = 400

        self.prog = self.ctx.program(

            vertex_shader='''
            #version 330

            in vec2 in_pos;
            in vec3 in_color;

            out vec3 v_color;

            void main()
            {
                gl_Position = vec4(
                    in_pos,
                    0.0,
                    1.0
                );

                v_color = in_color;
            }
            ''',

            fragment_shader='''
            #version 330

            in vec3 v_color;

            out vec4 fragColor;

            void main()
            {
                fragColor = vec4(
                    v_color,
                    0.85
                );
            }
            '''
        )

        self.vbo = self.ctx.buffer(
            reserve=1024 * 1024
        )

        self.vao = self.ctx.vertex_array(
            self.prog,
            [
                (
                    self.vbo,
                    '2f 3f',
                    'in_pos',
                    'in_color'
                )
            ]
        )


    def add_trail(self):

        if len(self.trails) > self.max_trails:

            self.trails.pop(0)

        self.trails.append(
            TrailPoint(
                self.hand_x,
                self.hand_y
            )
        )


    def update_trails(self):

        for t in self.trails:
            t.update()

        self.trails = [
            t for t in self.trails
            if t.alive()
        ]


    def track_hand(self):

        ret, frame = self.cap.read()

        if not ret:
            return

        frame = cv2.flip(frame, 1)

        rgb = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        results = self.hands.process(rgb)

        if results.multi_hand_landmarks:

            for hand in results.multi_hand_landmarks:

                tip = hand.landmark[8]

                self.hand_x = (
                    tip.x * 2.0
                ) - 1.0

                self.hand_y = 1.0 - (
                    tip.y * 2.0
                )

                self.add_trail()


    def create_triangle(
        self,
        x,
        y,
        size,
        color
    ):

        vertices = []

        for i in range(3):

            angle = (
                i / 3
            ) * math.pi * 2

            px = x + math.cos(angle) * size
            py = y + math.sin(angle) * size

            vertices.extend([
                px,
                py,
                color[0],
                color[1],
                color[2]
            ])

        return vertices


    def build_scene(self, time):

        data = []

        pulse = (
            math.sin(time * 6.0)
            * 0.02
        )

        # Main Aura

        for i in range(60):

            angle = (
                i / 60
            ) * math.pi * 2

            radius = (
                0.12
                + pulse
            )

            x = (
                self.hand_x
                + math.cos(angle)
                * radius
            )

            y = (
                self.hand_y
                + math.sin(angle)
                * radius
            )

            color = [

                random.uniform(0.5, 1.0),

                random.uniform(0.0, 0.3),

                random.uniform(0.8, 1.0)

            ]

            tri = self.create_triangle(
                x,
                y,
                0.03,
                color
            )

            data.extend(tri)

        # Energy Trails

        for t in self.trails:

            color = [
                t.r,
                t.g,
                t.b
            ]

            tri = self.create_triangle(
                t.x,
                t.y,
                t.size,
                color
            )

            data.extend(tri)

        return np.array(
            data,
            dtype='f4'
        )


    def on_render(self, time, frame_time):

        self.ctx.clear(
            0.0,
            0.0,
            0.0
        )

        self.track_hand()

        self.update_trails()

        vertices = self.build_scene(time)

        self.vbo.write(
            vertices.tobytes()
        )

        triangle_count = len(vertices) // 5

        self.vao.render(
            mode=moderngl.TRIANGLES,
            vertices=triangle_count
        )


if __name__ == "__main__":

    AnimeAuraRenderer.run()