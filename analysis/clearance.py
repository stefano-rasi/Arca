import importlib.util
import sys
from pathlib import Path

ARCA_PATH = Path(__file__).resolve().parent.parent / 'arca.py'

TOLERANCE = 1e-3

BEAM_NAMES = ['mirror to lens', 'lens to mirror', 'mirror to image', 'image to eye']

def load(path):
    spec = importlib.util.spec_from_file_location('arca', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Arca()

def main():
    arca = load(Path(sys.argv[1]) if len(sys.argv) > 1 else ARCA_PATH)

    parts = {
        'chest': arca.chest().val(),
        'lid': arca.lid().val(),
        'cherub at 0': arca.cherub(0).val(),
        'cherub at 180': arca.cherub(180).val()
    }

    for name, part in parts.items():
        print(f'{name:14} valid {part.isValid()}  volume {part.Volume() / 1000:8.1f} cm3')

    print()

    blocked = 0

    for degrees in arca.angles():
        for beam_name, beam in zip(BEAM_NAMES, arca.beams(degrees)):
            for name, part in parts.items():
                shared = part.intersect(beam).Volume()

                if shared > TOLERANCE:
                    blocked += 1
                    print(f'{degrees:5.0f} deg  {beam_name:18} blocked by {name}: {shared:.3f} mm3')

    print('no part blocks the light' if not blocked else f'{blocked} beams blocked')

    return blocked

if __name__ == '__main__':
    sys.exit(1 if main() else 0)
