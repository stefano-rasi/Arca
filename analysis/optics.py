import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

ARCA_PATH = Path(__file__).resolve().parent.parent / 'arca.py'

WAVELENGTH = 550e-6

HEBREW_CUBIT = 444.5

RAYLEIGH_FACTOR = 1.9

MIRROR_REFLECTANCE = 0.85
LENS_TRANSMITTANCE = 0.92

LAMP_LUMINANCE = 2
LED_LUMINANCE = 80

FOCAL_TOLERANCE = 2

APERTURE_SAMPLES = 400

FIELD_STEP = 0.5

OFFSET = 1

def load(path):
    spec = importlib.util.spec_from_file_location('arca', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Arca()

def reflect_point(point, center, normal):
    return point - 2 * np.dot(point - center, normal) * normal

def hit(origin, direction, center, normal):
    return origin + direction * np.dot(center - origin, normal) / np.dot(direction, normal)

class Channel:
    def __init__(self, arca):
        root = math.sqrt(0.5)

        self.arca = arca

        self.lens = np.array([arca.radius, 0, arca.lens_z])

        self.inner = np.array([arca.radius, 0, arca.inner_mirror_z])
        self.inner_normal = np.array([-root, 0, root])

        self.outer = np.array([arca.radius, 0, arca.outer_mirror_z])
        self.outer_normal = np.array([-root, 0, -root])

        self.object = np.array([0, 0, arca.inner_mirror_z])

        golden = math.pi * (3 - math.sqrt(5))

        self.aperture = [
            self.lens + arca.lens_clear_radius * math.sqrt((index + 0.5) / APERTURE_SAMPLES) * np.array([math.cos(index * golden), math.sin(index * golden), 0])
            for index in range(APERTURE_SAMPLES)
        ]

    def unfolded_image(self, point):
        virtual = reflect_point(point, self.inner, self.inner_normal)

        distance = self.lens[2] - virtual[2]

        image_distance = 1 / (1 / self.arca.LENS_FOCAL_LENGTH - 1 / distance)

        scale = image_distance / distance

        return np.array([
            self.lens[0] - (virtual[0] - self.lens[0]) * scale,
            self.lens[1] - (virtual[1] - self.lens[1]) * scale,
            self.lens[2] + image_distance
        ])

    def image(self, point):
        return reflect_point(self.unfolded_image(point), self.outer, self.outer_normal)

    def transmission(self, point):
        virtual = reflect_point(point, self.inner, self.inner_normal)

        target = self.unfolded_image(point)

        passed = 0

        for spot in self.aperture:
            on_inner = hit(virtual, spot - virtual, self.inner, self.inner_normal)

            if np.linalg.norm(on_inner - self.inner) > self.arca.INNER_MIRROR_DIAMETER/2:
                continue

            on_outer = hit(spot, target - spot, self.outer, self.outer_normal)

            if np.linalg.norm(on_outer - self.outer) > self.arca.OUTER_MIRROR_DIAMETER/2:
                continue

            passed += 1

        return passed / len(self.aperture)

    def reach(self, direction, threshold):
        offset = 0

        while self.transmission(self.object + direction * (offset + FIELD_STEP)) >= threshold:
            offset += FIELD_STEP

        return offset

def main():
    arca = load(Path(sys.argv[1]) if len(sys.argv) > 1 else ARCA_PATH)

    channel = Channel(arca)

    egyptian = arca.CUBIT**3 * arca.LENGTH_CUBITS * arca.WIDTH_CUBITS * arca.HEIGHT_CUBITS / 1e6
    hebrew = HEBREW_CUBIT**3 * arca.LENGTH_CUBITS * arca.WIDTH_CUBITS * arca.HEIGHT_CUBITS / 1e6

    print(f'scale 1:{1 / arca.SCALE:.0f}   chest {arca.length:.1f} x {arca.width:.1f} x {arca.height:.1f} mm')
    print(f'full size volume: royal cubit {egyptian:.0f} l, hebrew cubit {hebrew:.0f} l (+{100 * (egyptian / hebrew - 1):.0f}%)')
    print()

    print(f'lens                   {arca.LENS_DIAMETER} mm, f {arca.LENS_FOCAL_LENGTH} mm, {2 * arca.lens_clear_radius:.0f} mm clear')
    print(f'hexagram radius        {arca.radius:7.1f} mm')
    print(f'object distance        {arca.object_distance:7.1f} mm, face centered {arca.inner_mirror_z - arca.FLOOR_THICKNESS:.1f} mm above the floor inside')
    print(f'image distance         {arca.image_distance:7.1f} mm, outer mirrors {arca.outer_mirror_z - arca.lid_top:.1f} mm above the lid')
    print(f'magnification          {arca.MAGNIFICATION:7.2f}')
    print()

    focus = channel.image(channel.object)

    print(f'focus off the axis by  {abs(focus[0]):7.2f} mm')

    reference = focus

    up = channel.image(channel.object + np.array([0, 0, OFFSET])) - reference
    right = channel.image(channel.object + np.array([0, OFFSET, 0])) - reference

    print(f'traced magnification   {np.linalg.norm(up) / OFFSET:.2f} up, {np.linalg.norm(right) / OFFSET:.2f} across')
    print(f'image {"upright" if up[2] > 0 else "upside down"}, {"mirrored" if right[1] < 0 else "not mirrored"} for whoever watches from the side of its cherub')
    print()

    print(f'light reaching the screen from the center of the face: {100 * channel.transmission(channel.object):.0f}%')

    directions = {'up': np.array([0, 0, 1.0]), 'down': np.array([0, 0, -1.0]), 'across': np.array([0, 1.0, 0])}

    for threshold in (0.9, 0.5, 0.1):
        reaches = {name: channel.reach(direction, threshold) for name, direction in directions.items()}

        print(
            f'seen with at least {100 * threshold:3.0f}% of the light: '
            f'{2 * reaches["across"]:5.1f} wide x {reaches["up"] + reaches["down"]:5.1f} tall mm '
            f'(+{reaches["up"]:.1f} / -{reaches["down"]:.1f} from the center)'
        )

    print()

    working = arca.image_distance / (2 * arca.lens_clear_radius)

    focal = arca.object_distance * arca.image_distance / (arca.object_distance + arca.image_distance)

    pinhole = RAYLEIGH_FACTOR * math.sqrt(WAVELENGTH * focal)

    pinhole_working = arca.image_distance / pinhole

    for label, luminance in (('oil lamps', LAMP_LUMINANCE), ('LED', LED_LUMINANCE)):
        lens = math.pi * luminance * LENS_TRANSMITTANCE * MIRROR_REFLECTANCE**2 / (4 * working**2)
        hole = math.pi * luminance * MIRROR_REFLECTANCE**2 / (4 * pinhole_working**2)

        print(f'{label:9} face at {luminance:3} cd/m2: lens f/{working:.1f} gives {lens:.2f} lx, a {pinhole:.2f} mm pinhole f/{pinhole_working:.0f} gives {hole * 1000:.3f} mlx')

    print(f'the lens gathers {(pinhole_working / working)**2 * LENS_TRANSMITTANCE:.0f} times the light of the pinhole')
    print()

    shift = (arca.image_distance / arca.LENS_FOCAL_LENGTH)**2 * FOCAL_TOLERANCE

    print(f'a lens {FOCAL_TOLERANCE} mm off its focal length moves the sharp image {shift:.0f} mm: slide the screen to focus')
    print(f'blur on the screen per mm out of focus: {2 * arca.lens_clear_radius / arca.image_distance:.2f} mm')

if __name__ == '__main__':
    main()
