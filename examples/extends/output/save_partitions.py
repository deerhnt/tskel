"""Save returned documents only to an explicit caller-selected directory.

Examples:
    python examples/extends/output/save_partitions.py ./output/tskel
    python -m examples.extends.output.save_partitions ./output/tskel
"""

import argparse
from pathlib import Path

from tskel import Segment, create_generator


def main() -> None:
    """Generate partitions and write the index and documents under the destination."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="Output directory; matching files are overwritten.")
    destination = parser.parse_args().destination
    path = Path(__file__).resolve().parents[3] / "examples/basic/sample.py"
    result = create_generator().generate_with_report([str(path)], segment=Segment.DEPTH_1, partition_prefix="parts")
    destination.mkdir(parents=True, exist_ok=True)
    index = destination / "index.txt"
    index.write_text(result.document, encoding="utf-8")
    for partition in result.partitions:
        output = destination / "parts" / partition.relative_path
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(partition.document, encoding="utf-8")
    print(index)


if __name__ == "__main__":
    main()
