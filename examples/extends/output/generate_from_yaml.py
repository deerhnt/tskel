"""Explicitly load YAML before generating a document.

Examples:
    python examples/extends/output/generate_from_yaml.py
    python -m examples.extends.output.generate_from_yaml
"""

from pathlib import Path

from tskel import create_generator
from tskel.configuration import CliOverrides, ConfigurationLoader


def main() -> None:
    """Load the existing sample settings and supply an absolute input path."""
    samples = Path(__file__).resolve().parents[3] / "examples" / "basic"
    config = ConfigurationLoader().load(CliOverrides(
        config=str(samples / "tskel.yaml"),
        paths=[str(samples / "sample.py")],
    ))
    print(create_generator(config).generate(config.paths))


if __name__ == "__main__":
    main()
