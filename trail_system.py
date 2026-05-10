import random
import math
import numpy as np


class TrailPoint:

    def __init__(self, x, y):

        self.x = x
        self.y = y

        self.life = 1.0

        self.size = random.uniform(
            0.02,
            0.06
        )

        self.rotation = random.uniform(
            0,
            math.pi * 2
        )

        self.rotation_speed = random.uniform(
            -0.15,
            0.15
        )

        # Anime colors

        self.r = random.uniform(
            0.6,
            1.0
        )

        self.g = random.uniform(
            0.0,
            0.35
        )

        self.b = random.uniform(
            0.8,
            1.0
        )

        # Floating motion

        self.vx = random.uniform(
            -0.003,
            0.003
        )

        self.vy = random.uniform(
            -0.003,
            0.003
        )


    def update(self):

        self.life -= 0.008

        self.size *= 0.994

        self.rotation += self.rotation_speed

        self.x += self.vx

        self.y += self.vy


    def alive(self):

        return self.life > 0


class TrailSystem:

    def __init__(self):

        self.points = []

        self.max_points = 1500


    def add_point(self, x, y):

        if len(self.points) > self.max_points:

            self.points.pop(0)

        self.points.append(
            TrailPoint(x, y)
        )


    def update(self):

        for p in self.points:
            p.update()

        self.points = [
            p for p in self.points
            if p.alive()
        ]


    def create_energy_triangle(
        self,
        x,
        y,
        size,
        rotation,
        color
    ):

        vertices = []

        for i in range(3):

            angle = (
                (i / 3)
                * math.pi
                * 2
            ) + rotation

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


    def build_vertices(self):

        data = []

        for p in self.points:

            color = [

                p.r * p.life,

                p.g * p.life,

                p.b * p.life

            ]

            tri = self.create_energy_triangle(

                p.x,
                p.y,

                p.size,

                p.rotation,

                color

            )

            data.extend(tri)

        return np.array(
            data,
            dtype='f4'
        )