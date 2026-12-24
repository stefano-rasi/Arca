import math

import cadquery as cq

class Arca:
    CUBIT = 523
    SCALE = 1/6

    LENGTH_CUBITS = 2.5
    WIDTH_CUBITS = 1.5
    HEIGHT_CUBITS = 1.5

    WALL_THICKNESS = 3
    FLOOR_THICKNESS = 3

    CROWN_HEIGHT = 4
    CROWN_PROJECTION = 2

    LID_CLEARANCE = 0.2
    LID_LIP_DEPTH = 4
    LID_LIP_THICKNESS = 2
    LID_WALL_MARGIN = 1

    POINTS = 6

    LENS_LEDGE = 1
    LENS_DIAMETER = 25
    LENS_CLEARANCE = 0.2
    LENS_CENTER_THICKNESS = 5.6
    LENS_LEDGE_THICKNESS = 2
    LENS_FOCAL_LENGTH = 45
    LENS_FLARE_DEGREES = 45
    LENS_EDGE_THICKNESS = 2

    MAGNIFICATION = 1

    BEAM_RISE_DEGREES = 25

    MIRROR_RIM = 1.5
    MIRROR_THICKNESS = 2
    MIRROR_CLEARANCE = 0.2

    INNER_MIRROR_DIAMETER = 30
    OUTER_MIRROR_DIAMETER = 30

    HOLDER_GAP = 1
    HOLDER_WALL = 2.5
    HOLDER_FLOOR = 2.5

    CAP_GAP = 0.3
    CAP_STEP = 1.5
    CAP_NOTCH = 4
    CAP_THICKNESS = 1.5

    CHERUB_CAP = 6
    CHERUB_DEPTH = 22
    CHERUB_WIDTH = 40

    HORN_GAP = 2.5
    HORN_BACK = 3
    HORN_WIDTH = 3
    HORN_PROUD = 1.5
    HORN_SWEEP_DEGREES = 240

    WING_PLATE = 3.5
    WING_THICKNESS = 3
    WING_TIP_HEIGHT = 8
    WING_ROOT_HEIGHT = 14

    PEG_DEPTH = 3
    PEG_WIDTH = 8
    FIT_CLEARANCE = 0.15

    RING_INSET = 18
    RING_HEIGHT = 14
    RING_LENGTH = 8
    RING_THICKNESS = 2
    RING_CLEARANCE = 0.25
    RING_WALL = 1

    POLE_FLAT = 0.6
    POLE_DIAMETER = 8
    POLE_LENGTH_FACTOR = 1.6
    POLE_PEG_LENGTH = 10
    POLE_PEG_RATIO = 0.5

    LED_DIAMETER = 60
    LED_THICKNESS = 15

    CUP_WALL = 2
    CUP_FLOOR = 2
    CUP_LIP = 1

    LANTERN_SIDE = 24
    LANTERN_WALL = 1.6
    LANTERN_FRAME = 2
    LANTERN_WINDOW_WIDTH = 20
    LANTERN_WINDOW_HEIGHT = 24
    LANTERN_FLANGE = 2
    LANTERN_TOP = 2

    STAR_LINE_WIDTH = 1

    BEAM_SEGMENTS = 48

    VIEW_REACH = 150

    ENGRAVING_DEPTH = 0.4

    PATTERN_PITCH = 12
    PATTERN_LINE = 1.2
    PATTERN_DEPTH = 0.8
    PATTERN_MARGIN = 6
    PATTERN_DEGREES = 45

    def __init__(self):
        unit = self.CUBIT * self.SCALE

        self.length = self.LENGTH_CUBITS * unit
        self.width = self.WIDTH_CUBITS * unit
        self.height = self.HEIGHT_CUBITS * unit

        self.inner_length = self.length - 2 * self.WALL_THICKNESS
        self.inner_width = self.width - 2 * self.WALL_THICKNESS

        self.lid_length = self.length + 2 * self.CROWN_PROJECTION
        self.lid_width = self.width + 2 * self.CROWN_PROJECTION

        self.lid_bottom = self.height
        bulge = (self.LENS_CENTER_THICKNESS - self.LENS_EDGE_THICKNESS) / 2

        self.lid_thickness = self.LENS_LEDGE_THICKNESS + self.LENS_EDGE_THICKNESS + bulge + self.CAP_GAP + self.CAP_THICKNESS

        self.lid_top = self.lid_bottom + self.lid_thickness

        self.lens_seat_z = self.lid_bottom + self.LENS_LEDGE_THICKNESS
        self.lens_z = self.lens_seat_z + self.LENS_EDGE_THICKNESS/2

        self.lens_clear_radius = self.LENS_DIAMETER/2 - self.LENS_LEDGE
        self.lens_flare = (self.lens_seat_z - self.lid_bottom + 1) * math.tan(math.radians(self.LENS_FLARE_DEGREES))
        self.lens_hole_radius = self.lens_clear_radius + (self.lens_seat_z - self.lid_bottom) * math.tan(math.radians(self.LENS_FLARE_DEGREES))

        self.inner_reach = self.INNER_MIRROR_DIAMETER/2 * math.cos(math.radians(45))

        rise = math.radians(self.BEAM_RISE_DEGREES)

        self.outer_normal_x = -math.cos(rise)
        self.outer_normal_z = math.sin(rise) - 1

        length = math.hypot(self.outer_normal_x, self.outer_normal_z)

        self.outer_normal_x /= length
        self.outer_normal_z /= length

        self.outer_reach_x = self.OUTER_MIRROR_DIAMETER/2 * -self.outer_normal_z
        self.outer_reach_z = self.OUTER_MIRROR_DIAMETER/2 * -self.outer_normal_x

        self.outer_face = self.OUTER_MIRROR_DIAMETER/2 + math.sqrt(2) * self.MIRROR_RIM

        self.holder_top_reach = max(self.inner_reach + self.MIRROR_RIM, self.lens_hole_radius) + self.HOLDER_GAP

        holder_reach = self.holder_top_reach + self.HOLDER_WALL
        holder_half_width = self.INNER_MIRROR_DIAMETER/2 + self.MIRROR_RIM

        room = self.inner_width/2 - self.LID_CLEARANCE - self.LID_LIP_THICKNESS - self.LID_WALL_MARGIN

        side = math.radians(360 / self.POINTS)

        self.radius = (room - holder_half_width * math.cos(side)) / math.sin(side) - holder_reach

        self.object_distance = self.LENS_FOCAL_LENGTH * (self.MAGNIFICATION + 1) / self.MAGNIFICATION
        self.image_distance = self.LENS_FOCAL_LENGTH * (self.MAGNIFICATION + 1)

        self.lantern_apothem = self.LANTERN_SIDE * math.sqrt(3) / 2
        self.film_apothem = self.lantern_apothem - self.LANTERN_WALL

        self.inner_mirror_z = self.lens_z - (self.object_distance - (self.radius - self.film_apothem))
        self.outer_mirror_z = self.lens_z + (self.image_distance - self.radius)

        self.cap_radius = self.LENS_DIAMETER/2 + self.LENS_CLEARANCE + self.CAP_STEP

        self.cherub_inner_x = self.radius + max(self.outer_reach_x + self.MIRROR_RIM, self.cap_radius + self.FIT_CLEARANCE)
        self.cherub_outer_x = self.cherub_inner_x + self.CHERUB_DEPTH
        self.cherub_x = (self.cherub_inner_x + self.cherub_outer_x) / 2
        self.cherub_top = self.outer_mirror_z + self.outer_reach_z + self.MIRROR_RIM + self.CHERUB_CAP

        self.image_z = self.outer_mirror_z + self.radius * math.sin(rise)
        self.image_reach = self.radius * (1 - math.cos(rise))

        self.cup_radius = self.LED_DIAMETER/2 + self.FIT_CLEARANCE + self.CUP_WALL
        self.cup_top = self.FLOOR_THICKNESS + self.CUP_FLOOR + self.LED_THICKNESS + self.CUP_LIP

        self.window_bottom = self.inner_mirror_z - self.LANTERN_WINDOW_HEIGHT/2
        self.lantern_top = self.inner_mirror_z + self.LANTERN_WINDOW_HEIGHT/2 + self.LANTERN_FRAME

        self.ring_hole_radius = self.POLE_DIAMETER/2 + self.RING_CLEARANCE
        self.ring_radius = self.ring_hole_radius + self.RING_THICKNESS

        self.ring_y = self.width/2 + self.POLE_DIAMETER/2 + self.RING_CLEARANCE + self.RING_WALL
        self.ring_x = self.length/2 - self.RING_INSET

    def angles(self):
        return [index * 360 / self.POINTS for index in range(self.POINTS)]

    def point(self, degrees):
        angle = math.radians(degrees)

        return cq.Vector(self.radius * math.cos(angle), self.radius * math.sin(angle), 0)

    def frame(self, degrees):
        angle = math.radians(degrees)

        outward = cq.Vector(math.cos(angle), math.sin(angle), 0)

        return outward, cq.Vector(-math.sin(angle), math.cos(angle), 0), cq.Vector(0, 0, 1)

    def inner_mirror(self, degrees):
        outward, _, up = self.frame(degrees)

        return self.point(degrees) + up * self.inner_mirror_z, (up - outward).normalized()

    def outer_mirror(self, degrees):
        outward, _, up = self.frame(degrees)

        return self.point(degrees) + up * self.outer_mirror_z, outward * self.outer_normal_x + up * self.outer_normal_z

    def exit(self, degrees):
        outward, _, up = self.frame(degrees)

        rise = math.radians(self.BEAM_RISE_DEGREES)

        return up * math.sin(rise) - outward * math.cos(rise)

    def image(self, degrees):
        center, _ = self.outer_mirror(degrees)

        return center + self.exit(degrees) * self.radius

    def lens(self, degrees):
        return self.point(degrees) + cq.Vector(0, 0, self.lens_z)

    def disc(self, center, normal, radius, thickness):
        return cq.Solid.makeCylinder(radius, thickness, center - normal * thickness, normal)

    def pocket(self, center, normal, diameter):
        radius = diameter/2 + self.MIRROR_CLEARANCE

        depth = self.MIRROR_THICKNESS + self.MIRROR_CLEARANCE

        return cq.Solid.makeCylinder(radius, depth + 1, center - normal * depth, normal)

    def pipe(self, outer_radius, inner_radius, length):
        return cq.Workplane('YZ').circle(outer_radius).circle(inner_radius).extrude(length/2, both=True)

    def rings(self):
        rings = None

        for x in (-self.ring_x, self.ring_x):
            for y in (-self.ring_y, self.ring_y):
                ring = (
                    self.pipe(self.ring_radius, self.ring_hole_radius, self.RING_LENGTH)
                    .translate((x, y, self.RING_HEIGHT))
                )

                rings = ring if rings is None else rings.union(ring)

        return rings

    def chest(self):
        crown = (
            cq.Workplane('XY')
            .box(self.lid_length, self.lid_width, self.CROWN_HEIGHT, centered=(True, True, False))
            .edges('<Z')
            .chamfer(self.CROWN_PROJECTION)
            .translate((0, 0, self.height - self.CROWN_HEIGHT))
        )

        cavity = (
            cq.Workplane('XY')
            .box(self.inner_length, self.inner_width, self.height, centered=(True, True, False))
            .translate((0, 0, self.FLOOR_THICKNESS))
        )

        return (
            cq.Workplane('XY')
            .box(self.length, self.width, self.height, centered=(True, True, False))
            .cut(self.pattern())
            .union(crown)
            .union(self.rings())
            .cut(cavity)
        )

    def lattice(self, width, height):
        angle = math.radians(self.PATTERN_DEGREES)

        first = (-math.sin(angle), math.cos(angle))
        second = (math.sin(angle), math.cos(angle))

        determinant = first[0] * second[1] - first[1] * second[0]

        def corner(a, b):
            return ((a * second[1] - b * first[1]) / determinant, (first[0] * b - second[0] * a) / determinant)

        pitch = self.PATTERN_PITCH
        inset = self.PATTERN_LINE / 2

        count = math.ceil(math.hypot(width, height) / 2 / pitch) + 1

        cells = cq.Workplane('XY')

        for i in range(-count, count):
            for j in range(-count, count):
                low_a, high_a = i * pitch + inset, (i + 1) * pitch - inset
                low_b, high_b = j * pitch + inset, (j + 1) * pitch - inset

                corners = [corner(low_a, low_b), corner(high_a, low_b), corner(high_a, high_b), corner(low_a, high_b)]

                x = sum(point[0] for point in corners) / 4
                y = sum(point[1] for point in corners) / 4

                if abs(x) > width/2 + pitch or abs(y) > height/2 + pitch:
                    continue

                cells = cells.polyline(corners).close()

        islands = cells.extrude(self.PATTERN_DEPTH + 2).translate((0, 0, -0.5))

        return cq.Workplane('XY').rect(width, height).extrude(self.PATTERN_DEPTH + 1).cut(islands).translate((0, 0, -1))

    def pattern(self):
        bottom = self.RING_HEIGHT + self.ring_radius + self.PATTERN_MARGIN
        top = self.height - self.CROWN_HEIGHT - self.PATTERN_MARGIN

        middle = (bottom + top) / 2
        height = top - bottom

        grooves = None

        for along, across, degrees in ((self.length, self.width, 0), (self.width, self.length, 90)):
            face = (
                self.lattice(along - 2 * self.PATTERN_MARGIN, height)
                .rotate((0, 0, 0), (1, 0, 0), 90)
                .translate((0, across/2, middle))
            )

            for turn in (0, 180):
                placed = face.rotate((0, 0, 0), (0, 0, 1), degrees + turn)

                grooves = placed if grooves is None else grooves.union(placed)

        return grooves

    def poles(self):
        half = self.length * self.POLE_LENGTH_FACTOR / 2

        flat = (
            cq.Workplane('XY')
            .box(2 * half + 2 * self.POLE_PEG_LENGTH, self.POLE_DIAMETER + 2, self.POLE_DIAMETER, centered=(True, True, False))
            .translate((0, 0, self.POLE_FLAT - self.POLE_DIAMETER/2 - self.POLE_DIAMETER))
        )

        def rod(radius, start, end):
            return cq.Workplane('YZ').circle(radius).extrude(end - start).translate((start, 0, 0))

        peg_radius = self.POLE_DIAMETER * self.POLE_PEG_RATIO / 2

        peg = rod(peg_radius, 0, self.POLE_PEG_LENGTH)

        hole = rod(peg_radius + self.FIT_CLEARANCE, 0, self.POLE_PEG_LENGTH + self.FIT_CLEARANCE)

        left = rod(self.POLE_DIAMETER/2, -half, 0).union(peg).cut(flat)
        right = rod(self.POLE_DIAMETER/2, 0, half).cut(hole).cut(flat)

        return [piece.translate((0, y, self.RING_HEIGHT)) for y in (-self.ring_y, self.ring_y) for piece in (left, right)]

    def holder(self):
        r = self.radius
        z = self.inner_mirror_z
        reach = self.inner_reach + self.MIRROR_RIM

        face_bottom = (r - reach, z - reach)
        face_top = (r + reach, z + reach)

        top = r + self.holder_top_reach
        back = top + self.HOLDER_WALL
        floor = z - reach - self.HOLDER_FLOOR

        holder = (
            cq.Workplane('XZ')
            .polyline([face_bottom, face_top, (top, self.lid_bottom), (back, self.lid_bottom), (back, floor), (face_bottom[0], floor)])
            .close()
            .extrude(self.INNER_MIRROR_DIAMETER/2 + self.MIRROR_RIM, both=True)
        )

        center, normal = self.inner_mirror(0)

        return holder.cut(self.pocket(center, normal, self.INNER_MIRROR_DIAMETER))

    def aperture(self, degrees):
        x, y, _ = self.point(degrees).toTuple()

        seat = cq.Solid.makeCylinder(
            self.LENS_DIAMETER/2 + self.LENS_CLEARANCE, self.lid_top - self.lens_seat_z + 1,
            cq.Vector(x, y, self.lens_seat_z), cq.Vector(0, 0, 1)
        )

        counterbore = cq.Solid.makeCylinder(
            self.cap_radius, self.CAP_THICKNESS + 1,
            cq.Vector(x, y, self.lid_top - self.CAP_THICKNESS), cq.Vector(0, 0, 1)
        )

        notch = (
            cq.Workplane('XY')
            .box(self.CAP_STEP + 2, self.CAP_NOTCH, self.CAP_THICKNESS + 1, centered=(False, True, False))
            .translate((self.radius - self.cap_radius - 2, 0, self.lid_top - self.CAP_THICKNESS))
            .rotate((0, 0, 0), (0, 0, 1), degrees)
            .val()
        )

        cone = cq.Solid.makeCone(
            self.lens_clear_radius, self.lens_clear_radius + self.lens_flare, self.lens_seat_z - self.lid_bottom + 1,
            cq.Vector(x, y, self.lens_seat_z), cq.Vector(0, 0, -1)
        )

        return seat.fuse(cone).fuse(counterbore).fuse(notch)

    def star(self):
        star = None

        for start in (0, 360 / self.POINTS):
            corners = [self.point(start + step * 720 / self.POINTS).toTuple()[:2] for step in range(self.POINTS // 2)]

            def band(offset):
                return cq.Workplane('XY').polyline(corners).close().offset2D(offset).extrude(self.ENGRAVING_DEPTH + 1)

            groove = band(self.STAR_LINE_WIDTH/2).cut(band(-self.STAR_LINE_WIDTH/2))

            star = groove if star is None else star.union(groove)

        return star.translate((0, 0, self.lid_top - self.ENGRAVING_DEPTH))

    def peg(self, clearance=0):
        size = self.PEG_WIDTH + 2 * clearance

        return (
            cq.Workplane('XY')
            .box(size, size, self.PEG_DEPTH + clearance + 1, centered=(True, True, False))
            .translate((self.cherub_x, 0, self.lid_top - self.PEG_DEPTH - clearance))
        )

    def lid(self):
        lip = (
            cq.Workplane('XY')
            .rect(self.inner_length - 2 * self.LID_CLEARANCE, self.inner_width - 2 * self.LID_CLEARANCE)
            .rect(
                self.inner_length - 2 * (self.LID_CLEARANCE + self.LID_LIP_THICKNESS),
                self.inner_width - 2 * (self.LID_CLEARANCE + self.LID_LIP_THICKNESS)
            )
            .extrude(self.LID_LIP_DEPTH)
            .translate((0, 0, self.lid_bottom - self.LID_LIP_DEPTH))
        )

        lid = (
            cq.Workplane('XY')
            .box(self.lid_length, self.lid_width, self.lid_thickness, centered=(True, True, False))
            .translate((0, 0, self.lid_bottom))
            .union(lip)
        )

        holder = self.holder()

        for degrees in self.angles():
            lid = lid.union(holder.rotate((0, 0, 0), (0, 0, 1), degrees))

        for degrees in self.angles():
            lid = lid.cut(self.aperture(degrees))

        lid = lid.cut(self.star())

        for degrees in (0, 180):
            lid = lid.cut(self.peg(self.FIT_CLEARANCE).rotate((0, 0, 0), (0, 0, 1), degrees))

        return lid

    def head(self):
        r = self.radius
        z = self.outer_mirror_z

        along_x = self.outer_normal_z * self.outer_face
        along_z = -self.outer_normal_x * self.outer_face

        return (
            cq.Workplane('XZ')
            .polyline([
                (self.cherub_inner_x, self.lid_top),
                (self.cherub_outer_x, self.lid_top),
                (self.cherub_outer_x, self.cherub_top),
                (r + along_x, self.cherub_top),
                (r + along_x, z + along_z),
                (r - along_x, z - along_z)
            ])
            .close()
            .extrude(self.CHERUB_WIDTH/2, both=True)
        )

    def horns(self, center, normal):
        inner = self.OUTER_MIRROR_DIAMETER/2 + self.MIRROR_RIM + self.HORN_GAP
        outer = inner + self.HORN_WIDTH

        plane = cq.Plane(origin=(center - normal * self.HORN_BACK).toTuple(), xDir=(0, -1, 0), normal=normal.toTuple())

        half = math.radians(self.HORN_SWEEP_DEGREES / 2)

        start, end = -math.pi/2 - half, -math.pi/2 + half

        def at(radius, angle):
            return (radius * math.cos(angle), radius * math.sin(angle))

        return (
            cq.Workplane(plane)
            .moveTo(*at(outer, start))
            .threePointArc(at(outer, -math.pi/2), at(outer, end))
            .lineTo(*at(inner, end))
            .threePointArc(at(inner, -math.pi/2), at(inner, start))
            .close()
            .extrude(self.HORN_BACK + self.HORN_PROUD)
        )

    def wing(self, degrees):
        center, normal = self.outer_mirror(degrees)

        outward, _, up = self.frame(degrees)

        rise = (up - normal * normal.dot(up)).normalized()

        plate = self.disc(center, normal, self.OUTER_MIRROR_DIAMETER/2 + self.MIRROR_RIM, self.WING_PLATE)

        tip = center - normal * (self.WING_PLATE/2) + rise * (self.OUTER_MIRROR_DIAMETER/2 + self.MIRROR_RIM - self.WING_TIP_HEIGHT/2)

        side = math.copysign(1, math.sin(math.radians(degrees)))

        root = cq.Vector(self.cherub_x, side * (self.CHERUB_WIDTH/2 - self.WING_THICKNESS/2), self.cherub_top - self.WING_ROOT_HEIGHT/2)

        along = (tip - root).normalized()

        root_across = along.cross(up).normalized()

        tip_across = normal if normal.dot(root_across) > 0 else -normal

        def section(middle, height, across):
            h = height/2
            t = self.WING_THICKNESS/2

            vertical = up if middle is root else rise

            return cq.Wire.makePolygon([
                middle + vertical * h + across * t,
                middle + vertical * h - across * t,
                middle - vertical * h - across * t,
                middle - vertical * h + across * t
            ], close=True)

        blade = cq.Solid.makeLoft([
            section(root, self.WING_ROOT_HEIGHT, root_across),
            section(tip, self.WING_TIP_HEIGHT, tip_across)
        ], True)

        return plate.fuse(blade).cut(self.pocket(center, normal, self.OUTER_MIRROR_DIAMETER))

    def cherub(self, degrees):
        center, normal = self.outer_mirror(0)

        side = 360 / self.POINTS

        cherub = (
            self.head()
            .union(self.horns(center, normal))
            .cut(self.pocket(center, normal, self.OUTER_MIRROR_DIAMETER))
            .union(self.peg())
            .union(self.wing(side))
            .union(self.wing(-side))
        )

        return cherub.rotate((0, 0, 0), (0, 0, 1), degrees)

    def mirrors(self):
        mirrors = []

        for degrees in self.angles():
            center, normal = self.inner_mirror(degrees)
            mirrors.append(self.disc(center, normal, self.INNER_MIRROR_DIAMETER/2, self.MIRROR_THICKNESS))

            center, normal = self.outer_mirror(degrees)
            mirrors.append(self.disc(center, normal, self.OUTER_MIRROR_DIAMETER/2, self.MIRROR_THICKNESS))

        return cq.Compound.makeCompound(mirrors)

    def circle(self, degrees, center, normal, radius):
        outward, across, up = self.frame(degrees)

        other = normal.cross(across).normalized()

        if other.dot(outward) < -1e-9 or (abs(other.dot(outward)) <= 1e-9 and other.dot(up) < 0):
            other = -other

        return [
            center + (across * math.cos(angle) + other * math.sin(angle)) * radius
            for angle in (2 * math.pi * step / self.BEAM_SEGMENTS for step in range(self.BEAM_SEGMENTS))
        ]

    def hull(self, first, second, start, end):
        def ring(fraction):
            return cq.Wire.makePolygon([a + (b - a) * fraction for a, b in zip(first, second)], close=True)

        return cq.Solid.makeLoft([ring(start), ring(end)], True)

    def cone(self, apex, center, normal, radius, start, end):
        across = normal.cross(cq.Vector(0, 0, 1))

        if across.Length < 1e-9:
            across = cq.Vector(1, 0, 0)

        across = across.normalized()

        other = normal.cross(across).normalized()

        rim = []

        for step in range(self.BEAM_SEGMENTS):
            angle = 2 * math.pi * step / self.BEAM_SEGMENTS

            rim.append(center + (across * math.cos(angle) + other * math.sin(angle)) * radius)

        def ring(fraction):
            return cq.Wire.makePolygon([apex + (point - apex) * fraction for point in rim], close=True)

        return cq.Solid.makeLoft([ring(start), ring(end)], True)

    def reflected(self, point, center, normal):
        return point - normal * (2 * (point - center).dot(normal))

    def beams(self, degrees):
        lens = self.lens(degrees)

        inner, inner_normal = self.inner_mirror(degrees)
        outer, outer_normal = self.outer_mirror(degrees)

        aperture = self.circle(degrees, lens, cq.Vector(0, 0, 1), self.lens_clear_radius - 0.2)

        image = self.image(degrees)

        exit = self.exit(degrees)

        waist = self.lens_clear_radius * self.radius / self.image_distance

        reach = self.VIEW_REACH / self.radius

        return [
            self.hull(aperture, self.circle(degrees, inner, inner_normal, self.INNER_MIRROR_DIAMETER/2), 0, 0.99),
            self.hull(aperture, self.circle(degrees, outer, outer_normal, self.OUTER_MIRROR_DIAMETER/2), 0, 0.99),
            self.cone(image, outer, exit, waist, 0.02, 0.8),
            self.cone(image, outer, exit, waist, -0.02, -reach)
        ]

    def lenses(self):
        return cq.Compound.makeCompound([
            cq.Solid.makeCylinder(self.LENS_DIAMETER/2, self.LENS_EDGE_THICKNESS, self.point(degrees) + cq.Vector(0, 0, self.lens_seat_z))
            for degrees in self.angles()
        ])

    def cap(self, degrees):
        return (
            cq.Workplane('XY')
            .circle(self.cap_radius - self.FIT_CLEARANCE)
            .extrude(self.CAP_THICKNESS)
            .translate(self.point(degrees).toTuple())
            .translate((0, 0, self.lid_top - self.CAP_THICKNESS))
        )

    def cup(self):
        floor = self.FLOOR_THICKNESS

        return (
            cq.Workplane('XY')
            .circle(self.cup_radius)
            .extrude(self.cup_top - floor)
            .cut(
                cq.Workplane('XY')
                .circle(self.LED_DIAMETER/2 + self.FIT_CLEARANCE)
                .extrude(self.cup_top)
                .translate((0, 0, self.CUP_FLOOR))
            )
            .translate((0, 0, floor))
        )

    def hexagon(self, apothem, height):
        return (
            cq.Workplane('XY')
            .polygon(6, 2 * apothem / math.cos(math.radians(30)))
            .extrude(height)
            .rotate((0, 0, 0), (0, 0, 1), 30)
        )

    def lantern(self):
        height = self.lantern_top - self.cup_top

        flange = (
            cq.Workplane('XY')
            .circle(self.cup_radius)
            .extrude(self.LANTERN_FLANGE)
        )

        body = flange.union(self.hexagon(self.lantern_apothem, height)).cut(self.hexagon(self.film_apothem, height + 1).translate((0, 0, -0.5)))

        window = (
            cq.Workplane('XY')
            .box(self.lantern_apothem + 1, self.LANTERN_WINDOW_WIDTH, self.LANTERN_WINDOW_HEIGHT, centered=(False, True, False))
            .translate((0, 0, self.window_bottom - self.cup_top))
        )

        for degrees in self.angles():
            body = body.cut(window.rotate((0, 0, 0), (0, 0, 1), degrees))

        return body.translate((0, 0, self.cup_top))

    def reflector(self):
        cone = cq.Solid.makeCone(0, self.film_apothem - self.FIT_CLEARANCE, self.film_apothem, cq.Vector(0, 0, self.lantern_top - self.film_apothem), cq.Vector(0, 0, 1))

        return (
            self.hexagon(self.lantern_apothem, self.LANTERN_TOP)
            .translate((0, 0, self.lantern_top))
            .union(cq.Workplane('XY').add(cone))
        )

    def films(self):
        films = []

        for degrees in self.angles():
            films.append(
                cq.Workplane('XY')
                .box(0.2, self.LANTERN_WINDOW_WIDTH + 2, self.LANTERN_WINDOW_HEIGHT + 2)
                .translate((self.film_apothem - 0.1, 0, self.inner_mirror_z))
                .rotate((0, 0, 0), (0, 0, 1), degrees)
                .val()
            )

        return cq.Compound.makeCompound(films)

    def led(self):
        return cq.Workplane('XY').circle(self.LED_DIAMETER/2).extrude(self.LED_THICKNESS).translate((0, 0, self.FLOOR_THICKNESS + self.CUP_FLOOR))

if __name__ == '__main__':
    GOLD = 'hsl(45, 90%, 50%)'
    WOOD = 'hsl(30, 50%, 35%)'
    SILVER = 'hsl(210, 10%, 80%)'
    LIGHT = 'hsl(55, 100%, 60%)'
    GLASS = 'hsl(190, 60%, 80%)'
    PAPER = 'hsl(0, 0%, 95%)'

    OPACITY = 1

    OPEN_CHANNELS = (0,)

    TURN_DEGREES = 90

    arca = Arca()

    def turned(shape):
        if isinstance(shape, list):
            return [turned(piece) for piece in shape]

        return shape.rotate((0, 0, 0), (0, 0, 1), TURN_DEGREES)

    def show(shape, color, opacity):
        show_object(turned(shape), color, opacity)

    show(arca.chest(), GOLD, 0.3)
    show(arca.lid(), GOLD, OPACITY)
    show(arca.cherub(0), GOLD, OPACITY)
    show(arca.cherub(180), GOLD, OPACITY)
    show(arca.poles(), WOOD, OPACITY)
    show(arca.cup(), GOLD, OPACITY)
    show(arca.led(), LIGHT, OPACITY)
    show(arca.lantern(), GOLD, OPACITY)
    show(arca.reflector(), PAPER, OPACITY)
    show(arca.films(), GLASS, 0.6)
    show(arca.mirrors(), SILVER, OPACITY)
    show(arca.lenses(), GLASS, 0.6)

    for degrees in arca.angles():
        if degrees in OPEN_CHANNELS:
            show(arca.beams(degrees), LIGHT, 0.3)
        else:
            show(arca.cap(degrees), GOLD, OPACITY)
