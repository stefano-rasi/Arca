import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

from simulation import ARCA_PATH, OUTPUT, Screen, aperture, drawn_face, load, photo, unit

WIDTH = 240
HEIGHT = 180
UPSCALE = 2

FIELD_DEGREES = 24

SAMPLES = 12
STEPS = 64
DEPTH = 70
CHUNK = 3000

PLUME_RADIUS = 8
PLUME_SPREAD = 0.3
PLUME_FADE = 70
TURBULENCE = 0.7

ASYMMETRY = 0.6

GAMMA = 1 / 2.2

OUTLINE = (110, 90, 30)

VIEWS = [
    ('davanti', (0, -330, 70)),
    ('dall\'alto, lato del disco', (280, 0, 160)),
    ('controluce, verso il disco', (-300, 0, 25))
]

CASES = [
    ('un disco', (0,)),
    ('tutti e sei', (0, 60, 120, 180, 240, 300))
]

def density(points, arca):
    x, y, z = points[:, 0], points[:, 1], points[:, 2]

    height = z - arca.lid_top

    width = PLUME_RADIUS + PLUME_SPREAD * np.clip(height, 0, None)

    swirl = 3 * np.sin(z * 0.11) + 2 * np.sin(z * 0.23 + 1.3)

    radius = np.hypot(x - swirl, y - 0.7 * swirl)

    core = np.exp(-(radius / width) ** 2) * np.exp(-np.clip(height, 0, None) / PLUME_FADE) * (height > 0)

    wisps = 1 + TURBULENCE * np.sin(0.31 * x + 0.17 * z) * np.sin(0.27 * y - 0.21 * z + 0.8) * np.sin(0.13 * z)

    return core * np.clip(wisps, 0, None)

def phase(cosine):
    g = ASYMMETRY

    return (1 - g * g) / (4 * math.pi * (1 + g * g - 2 * g * cosine) ** 1.5)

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

        self.forward, self.right, self.up, self.half = forward, right, up, half

        self.distance = np.linalg.norm(np.array(target) - self.position)

    def project(self, point):
        offset = np.array(point, dtype=float) - self.position

        depth = offset @ self.forward

        u = (offset @ self.right) / depth / self.half
        v = (offset @ self.up) / depth / (self.half * HEIGHT / WIDTH)

        return ((u + 1) / 2 * WIDTH * UPSCALE, (1 - v) / 2 * HEIGHT * UPSCALE)

def render(screen, camera, channels):
    arca = screen.arca

    step = 2 * DEPTH / STEPS

    distances = camera.distance - DEPTH + (np.arange(STEPS) + 0.5) * step

    points = (camera.position + camera.rays[:, None, :] * distances[None, :, None]).reshape(-1, 3)

    pixel = np.repeat(np.arange(len(camera.rays)), STEPS)

    fog = density(points, arca)

    lit = fog > 1e-3

    points, pixel, fog = points[lit], pixel[lit], fog[lit]

    radiance = np.zeros((len(camera.rays), 3))

    for start in range(0, len(points), CHUNK):
        part = slice(start, start + CHUNK)

        chunk = points[part]

        viewer = unit(camera.position - chunk)

        glow = np.zeros((len(chunk), 3))

        for degrees in channels:
            color, arriving, _ = screen.light(chunk, degrees)

            weight = phase(np.sum(arriving * viewer[:, None, :], axis=-1))

            glow += np.mean(color * weight[..., None], axis=1)

        np.add.at(radiance, pixel[part], glow * fog[part, None] * step)

    return radiance.reshape(HEIGHT, WIDTH, 3)

def picture(radiance, scale, camera, arca):
    image = np.clip(radiance * scale, 0, 1) ** GAMMA

    picture = Image.fromarray((image * 255).astype(np.uint8)).resize((WIDTH * UPSCALE, HEIGHT * UPSCALE), Image.BICUBIC)

    draw = ImageDraw.Draw(picture)

    corners = [(sx * arca.lid_length/2, sy * arca.lid_width/2, arca.lid_top) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    draw.polygon([camera.project(corner) for corner in corners], outline=OUTLINE)

    for degrees in arca.angles():
        angle = math.radians(degrees)

        center = (arca.radius * math.cos(angle), arca.radius * math.sin(angle), arca.outer_mirror_z)

        x, y = camera.project(center)

        reach = arca.OUTER_MIRROR_DIAMETER/2 * UPSCALE * WIDTH / (2 * camera.half * camera.distance)

        draw.ellipse([x - reach, y - reach, x + reach, y + reach], outline=OUTLINE)

    return picture

def main():
    arca = load(ARCA_PATH)

    if len(sys.argv) > 1:
        texture = photo(sys.argv[1], arca.FIGURE_WIDTH, arca.FIGURE_HEIGHT)
    else:
        texture = drawn_face(arca.FIGURE_WIDTH, arca.FIGURE_HEIGHT)

    screen = Screen(arca, texture)

    screen.offsets = aperture(arca.lens_clear_radius, SAMPLES)

    target = (0, 0, arca.outer_mirror_z)

    panels = []

    reference = None

    for view, (dx, dy, dz) in VIEWS:
        camera = Camera((dx, dy, arca.outer_mirror_z + dz), target)

        for label, channels in CASES:
            radiance = render(screen, camera, channels)

            brightness = np.percentile(radiance.max(axis=-1), 99.5)

            reference = reference or brightness

            panels.append((f'{view}, {label}: {brightness / reference:.1f}x', picture(radiance, 1 / brightness, camera, arca)))

            print(f'{view:28} {label:12} {brightness / reference:5.1f} times the glow of one disc seen from the front')

    width, height = panels[0][1].size

    title = 34

    canvas = Image.new('RGB', (2 * width, math.ceil(len(panels) / 2) * (height + title)), (20, 20, 20))

    draw = ImageDraw.Draw(canvas)

    font = ImageFont.truetype('arial.ttf', 20)

    for index, (label, image) in enumerate(panels):
        x = (index % 2) * width
        y = (index // 2) * (height + title)

        draw.text((x + 10, y + 6), label, fill=(230, 230, 230), font=font)

        canvas.paste(image, (x, y + title))

    OUTPUT.mkdir(exist_ok=True)

    canvas.save(OUTPUT / 'smoke.png')

    print(f'saved {OUTPUT / "smoke.png"}')

if __name__ == '__main__':
    main()
