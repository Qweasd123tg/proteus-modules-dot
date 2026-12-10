"""Compare exact fixture PNG files, metadata and setup allocations."""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import tracemalloc


def load(version):
    path = Path(version) / "examples/performance/native-images/fixture.py"
    spec = importlib.util.spec_from_file_location(version, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


before, after = map(load, ("clean", "tree"))
shapes = ((32, 32), (63, 33), (257, 129), (2048, 1024), (2048, 2048))
with TemporaryDirectory() as directory:
    root = Path(directory)
    matched = 0
    for width, height in shapes:
        for index in (0, 7, 15):
            old, new = root / "old" / "image.png", root / "new" / "image.png"
            old.parent.mkdir(exist_ok=True)
            new.parent.mkdir(exist_ok=True)
            images = []
            for module, path in ((before, old), (after, new)):
                measure = (width, height, index) == (2048, 2048, 15)
                if measure:
                    tracemalloc.start()
                metadata = module.write_png(path, width, height, index)
                if measure:
                    _, peak = tracemalloc.get_traced_memory()
                    tracemalloc.stop()
                    print(module.__name__, "encoded_bytes", metadata["encoded_bytes"], "python_peak_bytes", peak)
                del metadata["path"]
                images.append((path.read_bytes(), metadata))
            assert images[0] == images[1], (width, height, index)
            matched += 1
    print("matching_pngs_and_metadata", matched)
