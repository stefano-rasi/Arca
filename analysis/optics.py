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

OBJECT_LUMINANCE = 30

OFFSET = 1

def load(path):
    spec = importlib.util.spec_from_file_location('arca', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Arca()

def unit(vector):
    return vector / np.linalg.norm(vector)

def reflect_point(point, center, normal):
    return point - 2 * np.dot(point - center, normal) * normal

def reflect_direction(direction, normal):
    return direction - 2 * np.dot(direction, normal) * normal

def hit(origin, direction, center, normal):
    return origin + direction * np.dot(center - origin, normal) / np.dot(direction, normal)

class Channel:
    def __init__(self, arca):
        root = math.sqrt(0.5)

        self.pinhole = np.array([arca.radius, 0, arca.pinhole_z])

        self.inner = np.array([arca.radius, 0, arca.inner_mirror_z])
        self.inner_normal = np.array([-root, 0, root])

        self.outer = np.array([arca.radius, 0, arca.outer_mirror_z])
        self.outer_normal = np.array([-root, 0, -root])

        self.object = np.array([0, 0, arca.inner_mirror_z])

        self.object_distance = arca.radius + (arca.pinhole_z - arca.inner_mirror_z)
        self.image_distance = (arca.outer_mirror_z - arca.pinhole_z) + arca.radius

        self.inner_drop = arca.pinhole_z - arca.inner_mirror_z
        self.outer_rise = arca.outer_mirror_z - arca.pinhole_z

    def trace(self, point):
        virtual = reflect_point(self.pinhole, self.inner, self.inner_normal)

        on_inner = hit(point, unit(virtual - point), self.inner, self.inner_normal)

        up = unit(self.pinhole - on_inner)

        on_outer = hit(self.pinhole, up, self.outer, self.outer_normal)

        back = reflect_direction(up, self.outer_normal)

        return hit(on_outer, back, np.zeros(3), np.array([1.0, 0, 0]))

def field(reach, half_diameter, distance):
    return {
        'outward': math.degrees(math.atan(reach / (distance - reach))),
        'inward': math.degrees(math.atan(reach / (distance + reach))),
        'across': math.degrees(math.atan(half_diameter / distance))
    }

def main():
    arca = load(Path(sys.argv[1]) if len(sys.argv) > 1 else ARCA_PATH)

    channel = Channel(arca)

    egyptian = arca.CUBIT**3 * arca.LENGTH_CUBITS * arca.WIDTH_CUBITS * arca.HEIGHT_CUBITS / 1e6
    hebrew = HEBREW_CUBIT**3 * arca.LENGTH_CUBITS * arca.WIDTH_CUBITS * arca.HEIGHT_CUBITS / 1e6

    print(f'scale 1:{1 / arca.SCALE:.0f}   chest {arca.length:.1f} x {arca.width:.1f} x {arca.height:.1f} mm')
    print(f'full size volume: royal cubit {egyptian:.0f} l, hebrew cubit {hebrew:.0f} l (+{100 * (egyptian / hebrew - 1):.0f}%)')
    print()

    print(f'hexagram radius        {arca.radius:7.1f} mm')
    print(f'inner mirror below pinhole {channel.inner_drop:5.1f} mm, {arca.inner_mirror_z:.1f} mm above the floor of the model')
    print(f'outer mirror above pinhole {channel.outer_rise:5.1f} mm')
    print(f'object distance        {channel.object_distance:7.1f} mm')
    print(f'image distance         {channel.image_distance:7.1f} mm')

    magnification = channel.image_distance / channel.object_distance

    print(f'magnification          {magnification:7.2f}')
    print()

    inner = field(arca.inner_reach, arca.INNER_MIRROR_DIAMETER/2, channel.inner_drop)
    outer = field(arca.outer_reach, arca.OUTER_MIRROR_DIAMETER/2, channel.outer_rise)

    print('half field (deg)   outward  inward  across')
    print(f'inner mirror       {inner["outward"]:7.1f} {inner["inward"]:7.1f} {inner["across"]:7.1f}')
    print(f'outer mirror       {outer["outward"]:7.1f} {outer["inward"]:7.1f} {outer["across"]:7.1f}')

    limit = {side: min(inner[side], outer[side]) for side in inner}

    height = channel.object_distance * (math.tan(math.radians(limit['outward'])) + math.tan(math.radians(limit['inward'])))
    width = 2 * channel.object_distance * math.tan(math.radians(limit['across']))

    print(f'seen of the object      {width:6.1f} x {height:5.1f} mm ({width / arca.SCALE / 10:.0f} x {height / arca.SCALE / 10:.0f} cm at full size)')
    print(f'image on the smoke      {width * magnification:6.1f} x {height * magnification:5.1f} mm')
    print()

    reference = channel.trace(channel.object)

    up = channel.trace(channel.object + np.array([0, 0, OFFSET])) - reference
    right = channel.trace(channel.object + np.array([0, OFFSET, 0])) - reference

    upright = up[2] > 0
    mirrored = right[1] < 0

    print(f'traced magnification   {np.linalg.norm(up) / OFFSET:.2f} up, {np.linalg.norm(right) / OFFSET:.2f} across')
    print(f'image {"upright" if upright else "upside down"}, {"mirrored" if mirrored else "not mirrored"} for whoever watches from the side of its cherub')
    print()

    for label, scale in (('model', 1), ('full size', 1 / arca.SCALE)):
        object_distance = channel.object_distance * scale
        image_distance = channel.image_distance * scale

        focal = object_distance * image_distance / (object_distance + image_distance)

        best = RAYLEIGH_FACTOR * math.sqrt(WAVELENGTH * focal)

        chosen = arca.PINHOLE_DIAMETER if scale == 1 else best

        geometric = chosen * (object_distance + image_distance) / object_distance
        diffraction = 2.44 * WAVELENGTH * image_distance / chosen

        f_number = image_distance / chosen

        illuminance = math.pi * OBJECT_LUMINANCE * MIRROR_REFLECTANCE**2 / (4 * f_number**2)

        print(f'{label}: best pinhole {best:.2f} mm, using {chosen:.2f} mm, f/{f_number:.0f}')
        print(f'  blur on the smoke {math.hypot(geometric, diffraction):.2f} mm, {illuminance * 1000:.2f} mlx on it for a {OBJECT_LUMINANCE} cd/m2 face')

if __name__ == '__main__':
    main()
