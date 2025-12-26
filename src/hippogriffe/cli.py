"""Command-line interface for hippogriffe."""

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from hippogriffe.core import simplify_package


def parse_args(args: Optional[List[str]] = None) -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Generate simplified documentation from Python packages"
    )
    parser.add_argument("package", help="Name of the package to process")
    parser.add_argument(
        "-o",
        "--output",
        help="Output file path (default: {package_name}.json)",
        type=str,
    )
    parser.add_argument(
        "--no-docstrings",
        help="Exclude docstrings from the output",
        action="store_true",
    )

    return parser.parse_args(args)


def main(args: Optional[List[str]] = None) -> int:
    """Main entry point for the CLI."""
    parsed_args = parse_args(args)

    # Determine output path
    output_file = parsed_args.output
    if not output_file:
        output_file = f"{parsed_args.package}.json"

    # Generate simplified package documentation
    simplify_package(
        package_name=parsed_args.package,
        output_file=output_file,
        include_docstring=not parsed_args.no_docstrings,
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
