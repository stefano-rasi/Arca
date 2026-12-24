import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ARCA_PATH = Path(__file__).resolve().parent.parent / 'arca.py'

OUTPUT = Path(__file__).resolve().parent / 'screens'

PIXEL = 0.5
MARGIN = 8
SAMPLES = 48
UPSCALE = 3

TEXTURE_PIXELS_PER_MM = 10

FRONT_SCATTER = 0.5
BACK_SCATTER = 0.4

CARD_BACK = 0.12
BACKGROUND = 0.02

FRAME_COLOR = (0.30, 0.24, 0.08)

CASES = [
    ('un disco', (0,)),
    ('due dischi', (0, 180)),
    ('lato di destra', (0, 60, 300)),
    ('tutti e sei', (0, 60, 120, 180, 240, 300))
]

def load(path):
    spec = importlib.util.spec_from_file_location('arca', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Arca()

def drawn_face(width, height):
    scale = TEXTURE_PIXELS_PER_MM

    image = Image.new('RGB', (round(width * scale), round(height * scale)), (90, 80, 70))

    draw = ImageDraw.Draw(image)

    def box(y, z, half_width, half_height):
        return [
            (width/2 + y - half_width) * scale, (height/2 - z - half_height) * scale,
            (width/2 + y + half_width) * scale, (height/2 - z + half_height) * scale
        ]

    draw.ellipse(box(0, 0, 15, 19), fill=(235, 195, 160))
    draw.ellipse(box(-6, 5, 3.5, 2), fill=(255, 255, 255))
    draw.ellipse(box(6, 5, 3.5, 2), fill=(255, 255, 255))
    draw.ellipse(box(-6, 5, 1.6, 1.6), fill=(40, 60, 140))
    draw.ellipse(box(6, 5, 1.6, 1.6), fill=(40, 60, 140))
    draw.line([((width/2) * scale, (height/2 - 3) * scale), ((width/2 + 1.5) * scale, (height/2 + 3) * scale)], fill=(150, 100, 80), width=6)
    draw.arc(box(0, -6, 7, 4), 20, 160, fill=(170, 40, 40), width=8)

    font = ImageFont.truetype('arial.ttf', round(7 * scale))

    draw.text(((width/2 - 19) * scale, (height/2 - 15) * scale), 'R', fill=(220, 30, 30), font=font)

    return np.asarray(image, dtype=float) / 255

def photo(path, width, height):
    image = Image.open(path).convert('RGB').resize((round(width * TEXTURE_PIXELS_PER_MM), round(height * TEXTURE_PIXELS_PER_MM)))

    return np.asarray(image, dtype=float) / 255

def unit(vectors):
    return vectors / np.linalg.norm(vectors, axis=-1, keepdims=True)

def dot(a, b):
    return np.sum(a * b, axis=-1)

def reflect(points, center, normal):
    return points - 2 * dot(points - center, normal)[..., None] * normal

def aperture(radius, count=SAMPLES):
    golden = math.pi * (3 - math.sqrt(5))

    index = np.arange(count)

    distance = radius * np.sqrt((index + 0.5) / count)

    return np.stack([distance * np.cos(index * golden), distance * np.sin(index * golden)], axis=-1)

class Screen:
    def __init__(self, arca, texture):
        self.arca = arca
        self.texture = texture

        half_width = arca.SCREEN_WIDTH/2 + MARGIN
        half_height = arca.SCREEN_HEIGHT/2 + MARGIN

        self.ys = np.arange(-half_width, half_width, PIXEL) + PIXEL/2
        self.zs = arca.outer_mirror_z + (np.arange(half_height, -half_height, -PIXEL) - PIXEL/2)

        y, z = np.meshgrid(self.ys, self.zs)

        self.points = np.stack([np.zeros_like(y), y, z], axis=-1).reshape(-1, 3)

        self.offsets = aperture(arca.lens_clear_radius)

    def sample(self, card):
        arca = self.arca

        rows, columns, _ = self.texture.shape

        column = np.clip(((card[..., 1] + arca.FIGURE_WIDTH/2) / arca.FIGURE_WIDTH * columns).astype(int), 0, columns - 1)
        row = np.clip(((arca.inner_mirror_z + arca.FIGURE_HEIGHT/2 - card[..., 2]) / arca.FIGURE_HEIGHT * rows).astype(int), 0, rows - 1)

        return self.texture[row, column]

    def light(self, points, degrees):
        arca = self.arca

        angle = math.radians(degrees)

        outward = np.array([math.cos(angle), math.sin(angle), 0])
        up = np.array([0, 0, 1.0])

        inner = outward * arca.radius + up * arca.inner_mirror_z
        inner_normal = unit(up - outward)

        outer = outward * arca.radius + up * arca.outer_mirror_z
        outer_normal = unit(-outward - up)

        axis = outward * arca.radius + up * arca.lens_z

        lens = axis + np.concatenate([self.offsets, np.zeros((len(self.offsets), 1))], axis=-1)

        screen = points

        unfolded = reflect(screen, outer, outer_normal)

        direction = unit(unfolded[:, None, :] - lens[None, :, :])

        with np.errstate(divide='ignore', invalid='ignore'):
            reach = dot(outer - lens, outer_normal)[None, :] / dot(direction, outer_normal)

            on_outer = lens + reach[..., None] * direction

            passed = (
                (reach > 0)
                & (direction[..., 2] > 0)
                & (np.linalg.norm(on_outer - outer, axis=-1) <= arca.OUTER_MIRROR_DIAMETER/2)
                & (dot(screen - outer, outer_normal) > 0)[:, None]
            )

            reference = arca.image_distance

            along = (arca.lens_z + reference - lens[None, :, 2]) / direction[..., 2]

            ahead = lens + along[..., None] * direction

            conjugate = 1 / (1 / arca.LENS_FOCAL_LENGTH - 1 / reference)

            source = np.empty_like(ahead)
            source[..., :2] = axis[:2] + (ahead[..., :2] - axis[:2]) * (-conjugate / reference)
            source[..., 2] = arca.lens_z - conjugate

            back = unit(source - lens)

            depth = dot(inner - lens, inner_normal)[None, :] / dot(back, inner_normal)

            on_inner = lens + depth[..., None] * back

            passed &= (depth > 0) & (np.linalg.norm(on_inner - inner, axis=-1) <= arca.INNER_MIRROR_DIAMETER/2)

            toward = back - 2 * dot(back, inner_normal)[..., None] * inner_normal

            travel = -on_inner[..., 0] / toward[..., 0]

            card = on_inner + travel[..., None] * toward

        on_card = (
            (travel > 0)
            & (np.abs(card[..., 1]) <= arca.FIGURE_WIDTH/2)
            & (np.abs(card[..., 2] - arca.inner_mirror_z) <= arca.FIGURE_HEIGHT/2)
        )

        front = toward[..., 0] < 0

        color = np.where(
            (on_card & front)[..., None], self.sample(card),
            np.where(on_card[..., None], CARD_BACK, BACKGROUND)
        )

        color = np.where(passed[..., None], color, 0)

        return color, unit(screen[:, None, :] - on_outer), on_outer

    def channel(self, degrees):
        color, arriving, on_outer = self.light(self.points, degrees)

        incidence = np.abs(arriving[..., 0])

        scatter = np.where(on_outer[..., 0] > 0, FRONT_SCATTER, BACK_SCATTER)

        weight = incidence * scatter

        return np.mean(color * weight[..., None], axis=1)

    def render(self, channels):
        light = sum(self.channel(degrees) for degrees in channels)

        return light.reshape(len(self.zs), len(self.ys), 3)

    def finish(self, light, scale):
        arca = self.arca

        y, z = np.meshgrid(self.ys, self.zs - arca.outer_mirror_z)

        window = (np.abs(y) <= arca.SCREEN_WIDTH/2) & (np.abs(z) <= arca.SCREEN_HEIGHT/2)

        frame = (
            (np.abs(y) <= arca.SCREEN_WIDTH/2 + arca.SCREEN_FRAME)
            & (np.abs(z) <= arca.SCREEN_HEIGHT/2 + arca.SCREEN_FRAME)
            & ~window
        )

        image = np.where(window[..., None], np.clip(light * scale, 0, 1), 0)
        image = np.where(frame[..., None], FRAME_COLOR, image)

        picture = Image.fromarray((image * 255).astype(np.uint8))

        return picture.resize((picture.width * UPSCALE, picture.height * UPSCALE), Image.BICUBIC)

def sheet(panels, path):
    width, height = panels[0][1].size

    title = 36

    columns = 3
    rows = math.ceil(len(panels) / columns)

    canvas = Image.new('RGB', (columns * width, rows * (height + title)), (20, 20, 20))

    draw = ImageDraw.Draw(canvas)

    font = ImageFont.truetype('arial.ttf', 24)

    for index, (label, picture) in enumerate(panels):
        x = (index % columns) * width
        y = (index // columns) * (height + title)

        draw.text((x + 10, y + 5), label, fill=(230, 230, 230), font=font)

        canvas.paste(picture, (x, y + title))

    canvas.save(path)

def main():
    arca = load(ARCA_PATH)

    if len(sys.argv) > 1:
        texture = photo(sys.argv[1], arca.FIGURE_WIDTH, arca.FIGURE_HEIGHT)
    else:
        texture = drawn_face(arca.FIGURE_WIDTH, arca.FIGURE_HEIGHT)

    screen = Screen(arca, texture)

    OUTPUT.mkdir(exist_ok=True)

    renders = [(label, channels, screen.render(channels)) for label, channels in CASES]

    def exposure(light):
        return np.percentile(light.max(axis=-1), 99.5)

    reference = exposure(renders[0][2])

    card = Image.fromarray((texture * 255).astype(np.uint8))

    panels = []

    for label, channels, light in renders:
        brightness = exposure(light)

        picture = screen.finish(light, 1 / brightness)

        picture.save(OUTPUT / f'{"-".join(str(round(degrees)) for degrees in channels)}.png')

        panels.append((f'{label}: {brightness / reference:.1f}x luce', picture))

        print(f'{label:15} channels {channels}: {brightness / reference:.1f} times the light of one disc')

    size = panels[0][1].size

    face = Image.new('RGB', size, (20, 20, 20))
    face.paste(card.resize((round(card.width * size[1] / card.height * 0.9), round(size[1] * 0.9))), (10, round(size[1] * 0.05)))

    sheet([('il volto, visto davanti', face)] + panels, OUTPUT / 'screens.png')

    print(f'saved in {OUTPUT}')

if __name__ == '__main__':
    main()
