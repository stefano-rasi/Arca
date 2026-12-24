import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ARCA_PATH = Path(__file__).resolve().parent.parent / 'arca.py'

OUTPUT = Path(__file__).resolve().parent / 'screens'

WIDTH = 320
HEIGHT = 240
UPSCALE = 2

FIELD_DEGREES = 30

DISTANCE = 350

REFLECTANCE = 0.09
TRANSMITTANCE = 0.9

LID_GLOW = 0.04
CHERUB_GLOW = 0.06

EXPOSURE = 1.1

GAMMA = 1 / 2.2

PRINT_DPI = 300

TEXTURE_PIXELS_PER_MM = 10

VIEWS = [
    ('davanti, ad altezza del volto', -90, 0),
    ('davanti, 20 gradi in alto', -90, 20),
    ('davanti, 45 gradi in alto', -90, 45),
    ('di tre quarti, 30 gradi di lato', -60, 5)
]

SIGHT_ELEVATIONS = [0, 10, 20, 30, 45, 60]

def load(path):
    spec = importlib.util.spec_from_file_location('arca', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Arca()

def drawn_face(width, height):
    scale = TEXTURE_PIXELS_PER_MM

    image = Image.new('RGB', (round(width * scale), round(height * scale)), (0, 0, 0))

    draw = ImageDraw.Draw(image)

    def box(y, z, half_width, half_height):
        return [
            (width/2 + y - half_width) * scale, (height/2 - z - half_height) * scale,
            (width/2 + y + half_width) * scale, (height/2 - z + half_height) * scale
        ]

    draw.ellipse(box(0, 0, 14, 19), fill=(235, 195, 160))
    draw.ellipse(box(-5.5, 5, 3.5, 2), fill=(255, 255, 255))
    draw.ellipse(box(5.5, 5, 3.5, 2), fill=(255, 255, 255))
    draw.ellipse(box(-5.5, 5, 1.6, 1.6), fill=(40, 60, 140))
    draw.ellipse(box(5.5, 5, 1.6, 1.6), fill=(40, 60, 140))
    draw.line([((width/2) * scale, (height/2 - 3) * scale), ((width/2 + 1.5) * scale, (height/2 + 3) * scale)], fill=(150, 100, 80), width=6)
    draw.arc(box(0, -7, 7, 4), 20, 160, fill=(170, 40, 40), width=8)

    font = ImageFont.truetype('arial.ttf', round(6 * scale))

    draw.text(((width/2 - 16) * scale, (height/2 - 21) * scale), 'R', fill=(220, 30, 30), font=font)

    return image

def photo(path, width, height):
    return Image.open(path).convert('RGB').resize((round(width * TEXTURE_PIXELS_PER_MM), round(height * TEXTURE_PIXELS_PER_MM)))

def unit(vectors):
    return vectors / np.linalg.norm(vectors, axis=-1, keepdims=True)

class Scene:
    def __init__(self, arca, face):
        self.arca = arca
        self.face = np.asarray(face, dtype=float) / 255

        self.plate_normal = unit(np.array([0, 1.0, 1.0]))

    def plane(self, origins, directions, normal, offset):
        with np.errstate(divide='ignore', invalid='ignore'):
            t = (offset - origins @ normal) / (directions @ normal)

        return np.where(t > 1e-6, t, np.inf)

    def film_color(self, points):
        arca = self.arca

        rows, columns, _ = self.face.shape

        height = arca.film_z - points[:, 1]

        column = np.clip(((points[:, 0] + arca.FILM_WIDTH/2) / arca.FILM_WIDTH * columns).astype(int), 0, columns - 1)
        row = np.clip(((arca.image_z + arca.FILM_LENGTH/2 - height) / arca.FILM_LENGTH * rows).astype(int), 0, rows - 1)

        return self.face[row, column]

    def opaque(self, origins, directions):
        arca = self.arca

        count = len(origins)

        nearest = np.full(count, np.inf)
        color = np.zeros((count, 3))

        def offer(t, values):
            closer = t < nearest
            nearest[closer] = t[closer]
            color[closer] = values[closer] if values.ndim == 2 else values

        t = self.plane(origins, directions, np.array([0, 0, 1.0]), arca.lid_top)
        points = origins + directions * np.where(np.isfinite(t), t, 0)[:, None]

        on_lid = (np.abs(points[:, 0]) <= arca.lid_length/2) & (np.abs(points[:, 1]) <= arca.lid_width/2)
        in_window = (np.abs(points[:, 0]) <= arca.FILM_WIDTH/2) & (np.abs(points[:, 1] - arca.film_y) <= arca.FILM_LENGTH/2)

        offer(np.where(on_lid & ~in_window, t, np.inf), np.array([LID_GLOW, LID_GLOW * 0.8, LID_GLOW * 0.3]))

        t = self.plane(origins, directions, np.array([0, 0, 1.0]), arca.film_z)
        points = origins + directions * np.where(np.isfinite(t), t, 0)[:, None]

        with np.errstate(divide='ignore', invalid='ignore'):
            entry = origins + directions * ((arca.lid_top - origins[:, 2]) / directions[:, 2])[:, None]

        on_film = (
            (np.abs(points[:, 0]) <= arca.FILM_WIDTH/2)
            & (np.abs(points[:, 1] - arca.film_y) <= arca.FILM_LENGTH/2)
            & (np.abs(entry[:, 0]) <= arca.FILM_WIDTH/2)
            & (np.abs(entry[:, 1] - arca.film_y) <= arca.FILM_LENGTH/2)
            & (directions[:, 2] < 0)
        )

        offer(np.where(on_film, t, np.inf), self.film_color(points))

        for side in (-1, 1):
            low = np.array([side * arca.CHERUB_INNER_X if side > 0 else -arca.cherub_outer_x, -arca.CHERUB_WIDTH/2, arca.lid_top])
            high = np.array([arca.cherub_outer_x if side > 0 else -arca.CHERUB_INNER_X, arca.CHERUB_WIDTH/2, arca.cherub_top])

            with np.errstate(divide='ignore', invalid='ignore'):
                first = (low - origins) / directions
                second = (high - origins) / directions

            enter = np.nanmax(np.minimum(first, second), axis=1)
            leave = np.nanmin(np.maximum(first, second), axis=1)

            hit = (leave >= enter) & (enter > 1e-6)

            offer(np.where(hit, enter, np.inf), np.array([CHERUB_GLOW, CHERUB_GLOW * 0.8, CHERUB_GLOW * 0.3]))

        return nearest, color

    def trace(self, origins, directions):
        arca = self.arca

        nearest, color = self.opaque(origins, directions)

        t = self.plane(origins, directions, self.plate_normal, arca.film_z * self.plate_normal[2])

        points = origins + directions * np.where(np.isfinite(t), t, 0)[:, None]

        on_plate = (
            np.isfinite(t)
            & (t < nearest)
            & (np.abs(points[:, 0]) <= arca.PLATE_WIDTH/2)
            & (points[:, 1] <= arca.plate_bottom_y)
            & (points[:, 1] >= arca.plate_top_y)
        )

        reflected = directions - 2 * (directions @ self.plate_normal)[:, None] * self.plate_normal

        _, mirrored = self.opaque(points[on_plate], reflected[on_plate])

        result = color.copy()
        result[on_plate] = TRANSMITTANCE * color[on_plate] + REFLECTANCE * mirrored

        return result

class Camera:
    def __init__(self, position, target):
        self.position = np.array(position, dtype=float)

        forward = unit(np.array(target, dtype=float) - self.position)
        right = unit(np.cross(forward, [0, 0, 1.0]))
        up = np.cross(right, forward)

        half = math.tan(math.radians(FIELD_DEGREES / 2))

        u = (np.arange(WIDTH) + 0.5) / WIDTH * 2 - 1
        v = 1 - (np.arange(HEIGHT) + 0.5) / HEIGHT * 2

        u, v = np.meshgrid(u, v)

        self.rays = unit(forward + (u[..., None] * half) * right + (v[..., None] * half * HEIGHT / WIDTH) * up).reshape(-1, 3)

def render(scene, camera):
    light = scene.trace(np.repeat(camera.position[None, :], len(camera.rays), axis=0), camera.rays)

    image = np.clip(light.reshape(HEIGHT, WIDTH, 3) * EXPOSURE / REFLECTANCE, 0, 1) ** GAMMA

    picture = Image.fromarray((image * 255).astype(np.uint8))

    return picture.resize((WIDTH * UPSCALE, HEIGHT * UPSCALE), Image.BICUBIC)

def viewpoint(arca, azimuth, elevation):
    a, e = math.radians(azimuth), math.radians(elevation)

    return (DISTANCE * math.cos(e) * math.cos(a), DISTANCE * math.cos(e) * math.sin(a), arca.image_z + DISTANCE * math.sin(e))

def sight(arca):
    import cadquery as cq

    blockers = cq.Compound.makeCompound([arca.cherub(0).val(), arca.cherub(180).val(), arca.holder().val(), arca.lid().val()])

    print('lines of sight to the center of the ghost (# blocked, . clear); columns: azimuth from 180 to 360, 270 is the front')

    for elevation in SIGHT_ELEVATIONS:
        row = ''

        for azimuth in range(180, 361, 10):
            a, e = math.radians(azimuth), math.radians(elevation)

            direction = cq.Vector(math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))

            start = cq.Vector(0, 0, arca.image_z)

            ray = cq.Solid.makeCylinder(0.3, DISTANCE, start + direction, direction)

            row += '#' if blockers.intersect(ray).Volume() > 1e-3 else '.'

        print(f'{elevation:3d}  {row}')

def main():
    arca = load(ARCA_PATH)

    if len(sys.argv) > 1:
        face = photo(sys.argv[1], arca.FILM_WIDTH, arca.FILM_LENGTH)
    else:
        face = drawn_face(arca.FILM_WIDTH, arca.FILM_LENGTH)

    OUTPUT.mkdir(exist_ok=True)

    film = face.transpose(Image.FLIP_LEFT_RIGHT)

    size = (round(arca.FILM_WIDTH / 25.4 * PRINT_DPI), round(arca.FILM_LENGTH / 25.4 * PRINT_DPI))

    film.resize(size).save(OUTPUT / 'film.png', dpi=(PRINT_DPI, PRINT_DPI))

    scene = Scene(arca, face)

    panels = []

    for label, azimuth, elevation in VIEWS:
        camera = Camera(viewpoint(arca, azimuth, elevation), (0, 0, arca.image_z - 10))

        panels.append((label, render(scene, camera)))

    width, height = panels[0][1].size

    title = 34

    canvas = Image.new('RGB', (2 * width, 2 * (height + title)), (20, 20, 20))

    draw = ImageDraw.Draw(canvas)

    font = ImageFont.truetype('arial.ttf', 22)

    for index, (label, picture) in enumerate(panels):
        x = (index % 2) * width
        y = (index // 2) * (height + title)

        draw.text((x + 10, y + 6), label, fill=(230, 230, 230), font=font)

        canvas.paste(picture, (x, y + title))

    canvas.save(OUTPUT / 'ghost.png')

    print(f'ghost centered {arca.image_z - arca.lid_top:.1f} mm above the lid, {arca.FILM_WIDTH} x {arca.FILM_LENGTH} mm')
    print(f'film to print at {PRINT_DPI} dpi, already mirrored: {OUTPUT / "film.png"}')
    print(f'views: {OUTPUT / "ghost.png"}')
    print()

    sight(arca)

if __name__ == '__main__':
    main()
