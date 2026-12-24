import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ARCA_PATH = Path(__file__).resolve().parent.parent / 'arca.py'

OUTPUT = Path(__file__).resolve().parent / 'screens'

WIDTH = 300
HEIGHT = 225
UPSCALE = 2

FIELD_DEGREES = 22

EYE_DISTANCE = 350
EYE_SEPARATION = 64

CHUNK = 96

TESSELLATION = 0.4

MIRROR_REFLECTANCE = 0.9
LENS_TRANSMITTANCE = 0.92

FILM_LUMINANCE = 1.0

GOLD = np.array([0.78, 0.62, 0.26])
AMBIENT = 0.22
DIFFUSE = 0.45
SUN = np.array([0.3, -0.6, 1.0])

BACKGROUND = np.array([0.06, 0.06, 0.07])
INSIDE = np.array([0.02, 0.02, 0.02])

PRINT_DPI = 300
PRINT_GAP = 3

TEXTURE_PIXELS_PER_MM = 12

def load(path):
    spec = importlib.util.spec_from_file_location('arca', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Arca()

def unit(vectors):
    return vectors / np.linalg.norm(vectors, axis=-1, keepdims=True)

def dot(a, b):
    return np.sum(a * b, axis=-1)

def reflect(directions, normal):
    return directions - 2 * dot(directions, normal)[..., None] * normal

def vector(v):
    return np.array(v.toTuple(), dtype=float)

def drawn_face(width, height):
    scale = TEXTURE_PIXELS_PER_MM

    image = Image.new('RGB', (round(width * scale), round(height * scale)), (25, 20, 15))

    draw = ImageDraw.Draw(image)

    def box(x, y, half_width, half_height):
        return [
            (width/2 + x - half_width) * scale, (height/2 - y - half_height) * scale,
            (width/2 + x + half_width) * scale, (height/2 - y + half_height) * scale
        ]

    draw.ellipse(box(0, -0.5, 6.5, 8), fill=(240, 200, 165))
    draw.ellipse(box(-2.6, 1.8, 1.5, 0.9), fill=(255, 255, 255))
    draw.ellipse(box(2.6, 1.8, 1.5, 0.9), fill=(255, 255, 255))
    draw.ellipse(box(-2.6, 1.8, 0.7, 0.7), fill=(40, 60, 160))
    draw.ellipse(box(2.6, 1.8, 0.7, 0.7), fill=(40, 60, 160))
    draw.line([((width/2) * scale, (height/2 - 0.8) * scale), ((width/2 + 0.7) * scale, (height/2 + 1.6) * scale)], fill=(150, 100, 80), width=4)
    draw.arc(box(0, -2.8, 3, 1.8), 20, 160, fill=(180, 40, 40), width=5)

    font = ImageFont.truetype('arial.ttf', round(3.2 * scale))

    draw.text(((width/2 - 8.2) * scale, (height/2 - 10.8) * scale), 'R', fill=(230, 40, 40), font=font)

    return np.asarray(image, dtype=float) / 255

def photo(path, width, height):
    image = Image.open(path).convert('RGB').resize((round(width * TEXTURE_PIXELS_PER_MM), round(height * TEXTURE_PIXELS_PER_MM)))

    return np.asarray(image, dtype=float) / 255

def mesh(parts):
    triangles = []

    for part in parts:
        vertices, faces = part.tessellate(TESSELLATION, 0.3)

        points = np.array([v.toTuple() for v in vertices])

        triangles.append(points[np.array(faces)])

    triangles = np.concatenate(triangles).astype(np.float32)

    return triangles[:, 0], triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]

def first_hit(origins, directions, triangles):
    v0, e1, e2 = triangles

    distance = np.full(len(origins), np.inf)
    normal = np.zeros((len(origins), 3))

    for start in range(0, len(origins), CHUNK):
        part = slice(start, start + CHUNK)

        o = origins[part].astype(np.float32)[:, None, :]
        d = directions[part].astype(np.float32)[:, None, :]

        p = np.cross(d, e2[None])
        det = np.sum(e1[None] * p, axis=-1)

        with np.errstate(divide='ignore', invalid='ignore'):
            inverse = 1 / det

            s = o - v0[None]
            u = np.sum(s * p, axis=-1) * inverse

            q = np.cross(s, e1[None])
            v = np.sum(d * q, axis=-1) * inverse

            t = np.sum(e2[None] * q, axis=-1) * inverse

        hit = (np.abs(det) > 1e-9) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-3)

        t = np.where(hit, t, np.inf)

        nearest = np.argmin(t, axis=1)

        distance[part] = t[np.arange(len(nearest)), nearest]

        normal[part] = np.cross(e1[nearest], e2[nearest])

    return distance, unit(normal + 1e-12)

class Optics:
    def __init__(self, arca, texture):
        self.arca = arca
        self.texture = texture

        self.channels = []

        for degrees in arca.angles():
            angle = math.radians(degrees)

            outward = np.array([math.cos(angle), math.sin(angle), 0])
            across = np.array([-math.sin(angle), math.cos(angle), 0])

            outer, outer_normal = arca.outer_mirror(degrees)
            inner, inner_normal = arca.inner_mirror(degrees)

            self.channels.append({
                'degrees': degrees,
                'outward': outward,
                'across': across,
                'outer': vector(outer),
                'outer_normal': vector(outer_normal),
                'inner': vector(inner),
                'inner_normal': vector(inner_normal),
                'lens': vector(arca.lens(degrees))
            })

    def mirror_hit(self, origins, directions):
        arca = self.arca

        distance = np.full(len(origins), np.inf)
        channel = np.full(len(origins), -1)

        for index, c in enumerate(self.channels):
            with np.errstate(divide='ignore', invalid='ignore'):
                t = dot(c['outer'] - origins, c['outer_normal']) / dot(directions, c['outer_normal'])

            points = origins + t[:, None] * directions

            inside = (
                (t > 0)
                & (dot(directions, c['outer_normal']) < 0)
                & (np.linalg.norm(points - c['outer'], axis=-1) <= arca.OUTER_MIRROR_DIAMETER/2)
                & (t < distance)
            )

            distance = np.where(inside, t, distance)
            channel = np.where(inside, index, channel)

        return distance, channel

    def through(self, points, directions, index):
        arca = self.arca

        c = self.channels[index]

        color = np.tile(GOLD * AMBIENT, (len(points), 1))

        d = reflect(directions, c['outer_normal'])

        with np.errstate(divide='ignore', invalid='ignore'):
            t = (arca.lens_z - points[:, 2]) / d[:, 2]

        on_lens = points + t[:, None] * d

        passed = (t > 0) & (np.linalg.norm(on_lens[:, :2] - c['lens'][:2], axis=-1) <= arca.lens_clear_radius)

        color = np.where(passed[:, None], INSIDE, color)

        focus = c['lens'] + d * (arca.LENS_FOCAL_LENGTH / np.abs(d[:, 2]))[:, None]

        d = unit(focus - on_lens)

        with np.errstate(divide='ignore', invalid='ignore'):
            t = dot(c['inner'] - on_lens, c['inner_normal']) / dot(d, c['inner_normal'])

        on_inner = on_lens + t[:, None] * d

        passed &= (t > 0) & (np.linalg.norm(on_inner - c['inner'], axis=-1) <= arca.INNER_MIRROR_DIAMETER/2)

        d = reflect(d, c['inner_normal'])

        with np.errstate(divide='ignore', invalid='ignore'):
            t = (arca.film_apothem - dot(on_inner, c['outward'])) / dot(d, c['outward'])

        on_film = on_inner + t[:, None] * d

        across = dot(on_film, c['across'])
        height = on_film[:, 2] - arca.inner_mirror_z

        window = (
            passed
            & (t > 0)
            & (np.abs(across) <= arca.LANTERN_WINDOW_WIDTH/2)
            & (np.abs(height) <= arca.LANTERN_WINDOW_HEIGHT/2)
        )

        gain = FILM_LUMINANCE * MIRROR_REFLECTANCE ** 2 * LENS_TRANSMITTANCE

        color = np.where(window[:, None], self.sample(across, height) * gain, color)

        return color, across, height, window

    def sample(self, across, height):
        arca = self.arca

        rows, columns, _ = self.texture.shape

        column = np.clip(((across + arca.LANTERN_WINDOW_WIDTH/2) / arca.LANTERN_WINDOW_WIDTH * columns).astype(int), 0, columns - 1)
        row = np.clip(((arca.LANTERN_WINDOW_HEIGHT/2 - height) / arca.LANTERN_WINDOW_HEIGHT * rows).astype(int), 0, rows - 1)

        return self.texture[row, column]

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

        self.forward, self.right, self.up = forward, right, up

def render(optics, triangles, camera):
    arca = optics.arca

    origins = np.tile(camera.position, (len(camera.rays), 1))

    solid, normal = first_hit(origins, camera.rays, triangles)

    mirror, channel = optics.mirror_hit(origins, camera.rays)

    color = np.tile(BACKGROUND, (len(origins), 1))

    lit = AMBIENT + DIFFUSE * np.abs(dot(normal, unit(SUN)))

    points = origins + np.where(np.isfinite(solid), solid, 0)[:, None] * camera.rays

    surface = np.isfinite(solid) & (solid < mirror)

    color = np.where(surface[:, None], GOLD * lit[:, None], color)

    color = np.where((surface & (points[:, 2] < arca.lid_bottom - 1e-3) & (np.abs(points[:, 0]) < arca.inner_length/2) & (np.abs(points[:, 1]) < arca.inner_width/2))[:, None], INSIDE, color)

    seen = np.isfinite(mirror) & (mirror <= solid)

    for index in range(len(optics.channels)):
        rays = seen & (channel == index)

        if not rays.any():
            continue

        hit = origins[rays] + mirror[rays][:, None] * camera.rays[rays]

        light, _, _, _ = optics.through(hit, camera.rays[rays], index)

        color[rays] = light * MIRROR_REFLECTANCE

    return color.reshape(HEIGHT, WIDTH, 3)

def orientation(optics, eye, index):
    arca = optics.arca

    image = vector(arca.image(arca.angles()[index]))

    forward = unit(image - eye)
    right = unit(np.cross(forward, [0, 0, 1.0]))
    up = np.cross(right, forward)

    step = 2

    targets = np.array([image, image + right * step, image + up * step])

    directions = unit(targets - eye)

    origins = np.tile(eye, (3, 1))

    mirror, channel = optics.mirror_hit(origins, directions)

    hits = origins + mirror[:, None] * directions

    _, across, height, window = optics.through(hits, directions, index)

    film = np.stack([across, height], axis=-1)

    return (film[1] - film[0]) / step, (film[2] - film[0]) / step, window.all()

def oriented(texture, right, up):
    if abs(right[0]) < abs(right[1]):
        texture = np.transpose(texture, (1, 0, 2))
        right, up = right[::-1], up[::-1]

    if right[0] < 0:
        texture = texture[:, ::-1]

    if up[1] < 0:
        texture = texture[::-1]

    return np.ascontiguousarray(texture)

def print_sheet(arca, texture, path):
    pixels = PRINT_DPI / 25.4

    width = round(arca.LANTERN_WINDOW_WIDTH * pixels)
    height = round(arca.LANTERN_WINDOW_HEIGHT * pixels)

    gap = round(PRINT_GAP * pixels)

    film = Image.fromarray((texture * 255).astype(np.uint8)).resize((width, height), Image.LANCZOS)

    sheet = Image.new('RGB', (3 * width + 4 * gap, 2 * height + 3 * gap), (255, 255, 255))

    draw = ImageDraw.Draw(sheet)

    for index in range(arca.POINTS):
        x = gap + (index % 3) * (width + gap)
        y = gap + (index // 3) * (height + gap)

        sheet.paste(film, (x, y))

        draw.rectangle([x - 1, y - 1, x + width, y + height], outline=(180, 180, 180))

    sheet.save(path, dpi=(PRINT_DPI, PRINT_DPI))

def eye_at(arca, degrees, distance, sideways=0, lift=0):
    image = vector(arca.image(degrees))

    exit = vector(arca.exit(degrees))

    across = unit(np.cross(exit, [0, 0, 1.0]))

    up = np.cross(across, exit)

    return image + exit * distance + across * sideways + up * lift, image

def main():
    arca = load(ARCA_PATH)

    if len(sys.argv) > 1:
        wanted = photo(sys.argv[1], arca.LANTERN_WINDOW_WIDTH, arca.LANTERN_WINDOW_HEIGHT)
    else:
        wanted = drawn_face(arca.LANTERN_WINDOW_WIDTH, arca.LANTERN_WINDOW_HEIGHT)

    optics = Optics(arca, wanted)

    eye, _ = eye_at(arca, 60, EYE_DISTANCE)

    right, up, inside = orientation(optics, eye, 1)

    texture = oriented(wanted, right, up)

    optics.texture = texture

    triangles = mesh([arca.chest().val(), arca.lid().val(), arca.cherub(0).val(), arca.cherub(180).val()])

    print(f'{len(triangles[0])} triangles')

    half = EYE_SEPARATION / 2

    views = [
        ('dal canale del disco, sopra il cherubino', eye_at(arca, 0, EYE_DISTANCE)),
        ('di tre quarti, occhio sinistro', eye_at(arca, 60, EYE_DISTANCE, -half)),
        ('di tre quarti, occhio destro', eye_at(arca, 60, EYE_DISTANCE, half)),
        ('di tre quarti, 60 mm di lato', eye_at(arca, 60, EYE_DISTANCE, 60 + half)),
        ('di tre quarti, 15 gradi piu in basso', eye_at(arca, 60, EYE_DISTANCE, 0, -EYE_DISTANCE * math.tan(math.radians(15)))),
        ('davanti, fra due canali', ((0, -EYE_DISTANCE * math.cos(math.radians(arca.BEAM_RISE_DEGREES)), arca.image_z + EYE_DISTANCE * math.sin(math.radians(arca.BEAM_RISE_DEGREES))), (0, 0, arca.image_z)))
    ]

    panels = []

    for label, (position, target) in views:
        radiance = render(optics, triangles, Camera(position, target))

        picture = Image.fromarray((np.clip(radiance, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).resize((WIDTH * UPSCALE, HEIGHT * UPSCALE), Image.NEAREST)

        panels.append((label, picture))

        print(f'rendered: {label}')

    title = 34

    width, height = panels[0][1].size

    canvas = Image.new('RGB', (2 * width, math.ceil(len(panels) / 2) * (height + title)), (20, 20, 20))

    draw = ImageDraw.Draw(canvas)

    font = ImageFont.truetype('arial.ttf', 20)

    for index, (label, picture) in enumerate(panels):
        x = (index % 2) * width
        y = (index // 2) * (height + title)

        draw.text((x + 10, y + 6), label, fill=(230, 230, 230), font=font)

        canvas.paste(picture, (x, y + title))

    OUTPUT.mkdir(exist_ok=True)

    canvas.save(OUTPUT / 'aerial.png')

    print_sheet(arca, texture, OUTPUT / 'lantern.png')

    pupil = arca.lens_clear_radius * EYE_DISTANCE / arca.image_distance

    field = 2 * arca.lens_clear_radius * EYE_DISTANCE / (EYE_DISTANCE + arca.image_distance)

    print()
    print(f'image floats {arca.image_z - arca.lid_top:.1f} mm above the lid, {arca.image_reach:.1f} mm from the center toward its mirror')
    print(f'seen from {EYE_DISTANCE} mm at {arca.BEAM_RISE_DEGREES} degrees up: eye box {2 * pupil:.0f} mm wide, visible patch of the image {field:.1f} mm across')
    print(f'film mapping, film mm per viewer mm: right {np.round(right, 2)}, up {np.round(up, 2)}, inside the window {inside}')
    print(f'views: {OUTPUT / "aerial.png"}')
    print(f'films to print at {PRINT_DPI} dpi, six per sheet, already oriented: {OUTPUT / "lantern.png"}')

if __name__ == '__main__':
    main()
