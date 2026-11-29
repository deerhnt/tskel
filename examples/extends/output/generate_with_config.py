"""Configure extraction and inspect generation metadata.

Examples:
    python examples/extends/output/generate_with_config.py
    python -m examples.extends.output.generate_with_config
"""

from pathlib import Path

from tskel import GeneratorConfig, create_generator


def main() -> None:
    """Display a diagram and the processed-file metadata."""
    path = Path(__file__).resolve().parents[3] / "examples/basic/sample.py"
    config = GeneratorConfig(public_only=True, enable_comment=False, format="mermaid")
    result = create_generator(config).generate_with_report([str(path)])
    print(result.document)
    print("Processed files:", result.processed_file_count)
    print("Classes:", result.class_names)


if __name__ == "__main__":
    main()
