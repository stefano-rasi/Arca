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

    LID_THICKNESS = 4
    LID_CLEARANCE = 0.2
    LID_LIP_DEPTH = 4
    LID_LIP_THICKNESS = 2

    FILM_DEPTH = 14
    FILM_LEDGE = 1.5
    FILM_WIDTH = 34
    FILM_LENGTH = 40
    FILM_MARGIN = 1
    FILM_CLEARANCE = 0.2

    WELL_WALL = 2
    WELL_FLOOR = 2

    PLATE_LIFT = 1
    PLATE_WIDTH = 60
    PLATE_LENGTH = 70
    PLATE_THICKNESS = 0.5
    PLATE_CLEARANCE = 0.2

    HOLDER_SLOT = 3
    HOLDER_WALL = 2
    HOLDER_CHEEK = 4
    HOLDER_BAR_HEIGHT = 4

    CHERUB_INNER_X = 42
    CHERUB_DEPTH = 22
    CHERUB_WIDTH = 30
    CHERUB_HEIGHT = 55

    DISC_DIAMETER = 24
    DISC_THICKNESS = 3
    DISC_DROP = 12

    HORN_GAP = 1
    HORN_WIDTH = 3
    HORN_SWEEP_DEGREES = 240

    WING_SPREAD = 22
    WING_TIP_GAP = 6
    WING_THICKNESS = 3
    WING_TIP_HEIGHT = 8
    WING_ROOT_HEIGHT = 14
    WING_TIP_RISE = 72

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

    LED_GAP = 35
    LED_DIAMETER = 60
    LED_THICKNESS = 15

    LIGHTBOX_RIM = 3
    LIGHTBOX_FLOOR = 3
    LIGHTBOX_WALL = 2
    LIGHTBOX_COLUMN = 14
    LIGHTBOX_BASE_DIAMETER = 50
    LIGHTBOX_BASE_THICKNESS = 3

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
        self.lid_top = self.lid_bottom + self.LID_THICKNESS

        self.film_z = self.lid_top - self.FILM_DEPTH

        self.image_height = self.FILM_LENGTH/2 + self.FILM_DEPTH + self.PLATE_LIFT + self.FILM_MARGIN

        self.film_y = -self.image_height

        self.image_z = self.film_z + self.image_height

        self.plate_bottom_y = -(self.lid_top + self.PLATE_LIFT - self.film_z)
        self.plate_top_y = self.plate_bottom_y - self.PLATE_LENGTH * math.cos(math.radians(45))

        self.holder_y = self.film_z - self.lid_top

        self.holder_x = self.PLATE_WIDTH/2 + self.PLATE_CLEARANCE - self.HOLDER_SLOT + self.HOLDER_CHEEK/2
        self.holder_peg_x = self.PLATE_WIDTH/4

        self.cherub_outer_x = self.CHERUB_INNER_X + self.CHERUB_DEPTH
        self.cherub_x = (self.CHERUB_INNER_X + self.cherub_outer_x) / 2
        self.cherub_top = self.lid_top + self.CHERUB_HEIGHT

        self.led_top = self.film_z - self.LED_GAP

        cup = self.LED_DIAMETER/2 + self.FIT_CLEARANCE + self.LIGHTBOX_WALL

        self.lightbox_y = max(self.film_y, -(self.inner_width/2 - 1 - cup))

        self.ring_hole_radius = self.POLE_DIAMETER/2 + self.RING_CLEARANCE
        self.ring_radius = self.ring_hole_radius + self.RING_THICKNESS

        self.ring_y = self.width/2 + self.POLE_DIAMETER/2 + self.RING_CLEARANCE + self.RING_WALL
        self.ring_x = self.length/2 - self.RING_INSET

    def plate_z(self, y):
        return self.film_z - y

    def pipe(self, outer_radius, inner_radius, length):
        return cq.Workplane('YZ').circle(outer_radius).circle(inner_radius).extrude(length/2, both=True)

    def rings(self):
        rings = None

        for x in (-self.ring_x, self.ring_x):
            for y in (-self.ring_y, self.ring_y):
                ring = self.pipe(self.ring_radius, self.ring_hole_radius, self.RING_LENGTH).translate((x, y, self.RING_HEIGHT))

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
            .union(crown)
            .union(self.rings())
            .cut(cavity)
        )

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

    def peg(self, x, y, clearance=0):
        size = self.PEG_WIDTH + 2 * clearance

        return (
            cq.Workplane('XY')
            .box(size, size, self.PEG_DEPTH + clearance + 1, centered=(True, True, False))
            .translate((x, y, self.lid_top - self.PEG_DEPTH - clearance))
        )

    def pegs(self, clearance=0):
        places = [(x, 0) for x in (-self.cherub_x, self.cherub_x)]
        places += [(x, self.holder_y) for x in (-self.holder_peg_x, self.holder_peg_x)]

        return [self.peg(x, y, clearance) for x, y in places]

    def well(self):
        width = self.FILM_WIDTH + 2 * self.FILM_CLEARANCE
        length = self.FILM_LENGTH + 2 * self.FILM_CLEARANCE

        bottom = self.film_z - self.WELL_FLOOR

        def block(x, y, z_from, z_to):
            return cq.Workplane('XY').box(x, y, z_to - z_from, centered=(True, True, False)).translate((0, self.film_y, z_from))

        walls = block(width + 2 * self.WELL_WALL, length + 2 * self.WELL_WALL, bottom, self.lid_bottom + 1)

        shaft = block(width, length, self.film_z, self.lid_top + 1)

        opening = block(self.FILM_WIDTH - 2 * self.FILM_LEDGE, self.FILM_LENGTH - 2 * self.FILM_LEDGE, bottom - 1, self.film_z + 1)

        return walls, shaft.union(opening)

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
            .box(self.lid_length, self.lid_width, self.LID_THICKNESS, centered=(True, True, False))
            .translate((0, 0, self.lid_bottom))
            .union(lip)
        )

        walls, hollow = self.well()

        lid = lid.union(walls).cut(hollow)

        for socket in self.pegs(self.FIT_CLEARANCE):
            lid = lid.cut(socket)

        return lid

    def plate_solid(self, clearance=0):
        thickness = self.PLATE_THICKNESS + 2 * clearance
        width = self.PLATE_WIDTH + 2 * clearance
        length = self.PLATE_LENGTH + 2 * clearance

        return (
            cq.Workplane('XY')
            .box(width, length, thickness)
            .translate((0, -length/2 + clearance, 0))
            .rotate((0, 0, 0), (1, 0, 0), -45)
            .translate((0, self.plate_bottom_y, self.plate_z(self.plate_bottom_y)))
        )

    def plate(self):
        return self.plate_solid()

    def holder(self):
        band = self.PLATE_THICKNESS + 2 * (self.PLATE_CLEARANCE + self.HOLDER_WALL)

        half = band / 2 / math.cos(math.radians(45))

        bottom = self.holder_y
        top = self.plate_top_y

        profile = [
            (bottom + half, self.lid_top),
            (bottom - half, self.lid_top),
            (top - half, self.plate_z(top)),
            (top + half, self.plate_z(top))
        ]

        holder = (
            cq.Workplane('XY')
            .box(2 * (self.holder_x + self.HOLDER_CHEEK/2), 2 * half, self.HOLDER_BAR_HEIGHT, centered=(True, True, False))
            .translate((0, bottom, self.lid_top))
        )

        for side in (-1, 1):
            cheek = (
                cq.Workplane('YZ')
                .polyline(profile)
                .close()
                .extrude(self.HOLDER_CHEEK/2, both=True)
                .translate((side * self.holder_x, 0, 0))
            )

            holder = holder.union(cheek)

        for x in (-self.holder_peg_x, self.holder_peg_x):
            holder = holder.union(self.peg(x, bottom))

        return holder.cut(self.plate_solid(self.PLATE_CLEARANCE))

    def horns(self, center, normal):
        inner = self.DISC_DIAMETER/2 + self.HORN_GAP
        outer = inner + self.HORN_WIDTH

        plane = cq.Plane(origin=center.toTuple(), xDir=(0, -1, 0), normal=normal.toTuple())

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
            .extrude(self.DISC_THICKNESS)
        )

    def wing(self, side):
        up = cq.Vector(0, 0, 1)

        root = cq.Vector(self.cherub_x, side * (self.CHERUB_WIDTH/2 - self.WING_THICKNESS/2), self.cherub_top - self.WING_ROOT_HEIGHT/2)

        tip = cq.Vector(self.WING_TIP_GAP/2, side * self.WING_SPREAD, self.lid_top + self.WING_TIP_RISE)

        across = (tip - root).normalized().cross(up).normalized()

        def section(middle, height):
            h = height/2
            t = self.WING_THICKNESS/2

            return cq.Wire.makePolygon([
                middle + up * h + across * t,
                middle + up * h - across * t,
                middle - up * h - across * t,
                middle - up * h + across * t
            ], close=True)

        return cq.Solid.makeLoft([section(root, self.WING_ROOT_HEIGHT), section(tip, self.WING_TIP_HEIGHT)], True)

    def cherub(self, degrees):
        body = (
            cq.Workplane('XY')
            .box(self.CHERUB_DEPTH, self.CHERUB_WIDTH, self.CHERUB_HEIGHT, centered=(True, True, False))
            .translate((self.cherub_x, 0, self.lid_top))
        )

        center = cq.Vector(self.CHERUB_INNER_X, 0, self.cherub_top - self.DISC_DROP)

        disc = cq.Workplane('YZ').circle(self.DISC_DIAMETER/2).extrude(-self.DISC_THICKNESS).translate(center.toTuple())

        cherub = (
            body
            .union(disc)
            .union(self.horns(center, cq.Vector(-1, 0, 0)))
            .union(self.peg(self.cherub_x, 0))
            .union(self.wing(1))
            .union(self.wing(-1))
        )

        return cherub.rotate((0, 0, 0), (0, 0, 1), degrees)

    def film(self):
        return (
            cq.Workplane('XY')
            .box(self.FILM_WIDTH, self.FILM_LENGTH, 0.2, centered=(True, True, False))
            .translate((0, self.film_y, self.film_z))
        )

    def ghost(self):
        return (
            cq.Workplane('XZ')
            .rect(self.FILM_WIDTH, self.FILM_LENGTH)
            .extrude(0.1)
            .translate((0, 0, self.image_z))
        )

    def lightbox(self):
        base = cq.Workplane('XY').circle(self.LIGHTBOX_BASE_DIAMETER/2).extrude(self.LIGHTBOX_BASE_THICKNESS)

        cup_bottom = self.led_top - self.LED_THICKNESS - self.LIGHTBOX_FLOOR

        column = cq.Workplane('XY').circle(self.LIGHTBOX_COLUMN/2).extrude(cup_bottom - self.FLOOR_THICKNESS)

        radius = self.LED_DIAMETER/2 + self.FIT_CLEARANCE

        cup = (
            cq.Workplane('XY')
            .circle(radius + self.LIGHTBOX_WALL)
            .extrude(self.LIGHTBOX_FLOOR + self.LIGHTBOX_RIM)
            .cut(cq.Workplane('XY').circle(radius).extrude(self.LIGHTBOX_RIM + 1).translate((0, 0, self.LIGHTBOX_FLOOR)))
            .translate((0, 0, cup_bottom - self.FLOOR_THICKNESS))
        )

        return base.union(column).union(cup).translate((0, self.lightbox_y, self.FLOOR_THICKNESS))

    def led(self):
        return (
            cq.Workplane('XY')
            .circle(self.LED_DIAMETER/2)
            .extrude(self.LED_THICKNESS)
            .translate((0, self.lightbox_y, self.led_top - self.LED_THICKNESS))
        )

if __name__ == '__main__':
    GOLD = 'hsl(45, 90%, 50%)'
    WOOD = 'hsl(30, 50%, 35%)'
    GLASS = 'hsl(190, 60%, 80%)'
    LIGHT = 'hsl(55, 100%, 60%)'
    PAPER = 'hsl(0, 0%, 95%)'

    OPACITY = 1

    arca = Arca()

    show_object(arca.chest(), GOLD, 0.3)
    show_object(arca.lid(), GOLD, OPACITY)
    show_object(arca.cherub(0), GOLD, OPACITY)
    show_object(arca.cherub(180), GOLD, OPACITY)
    show_object(arca.holder(), GOLD, OPACITY)
    show_object(arca.plate(), GLASS, 0.3)
    show_object(arca.film(), PAPER, OPACITY)
    show_object(arca.ghost(), PAPER, 0.4)
    show_object(arca.poles(), WOOD, OPACITY)
    show_object(arca.lightbox(), GOLD, OPACITY)
    show_object(arca.led(), LIGHT, OPACITY)
