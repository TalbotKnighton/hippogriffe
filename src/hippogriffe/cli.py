"""Command-line interface for hippogriffe."""

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from .core import simplify_package


def parse_args(args: Optional[List[str]] = None) -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Generate simplified documentation from Python packages"
    )
    parser.add_argument(
        "packages",
        nargs="+",  # Now accepts one or more packages
        help="Names of the packages to process",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Output file path (default: packages.json or {package_name}.json for single package)",
        type=str,
    )
    parser.add_argument(
        "--no-docstrings",
        help="Exclude docstrings from the output",
        action="store_true",
    )
    parser.add_argument(
        "--include-source",
        help="Include source code for objects",
        action="store_true",
    )
    parser.add_argument(
        "--include-tests",
        help="Include test modules and functions",
        action="store_true",
    )
    parser.add_argument(
        "--include-simple",
        help="Include simple signatures like func()",
        action="store_true",
    )
    parser.add_argument(
        "--include-private",
        help="Include private variables and methods (starting with underscore)",
        action="store_true",
    )
    parser.add_argument(
        "--include-deprecated",
        help="Include deprecated functions and methods",
        action="store_true",
    )
    parser.add_argument(
        "--sanitize",
        help="Replace numbers with placeholders to protect proprietary data",
        action="store_true",
    )
    parser.add_argument(
        "--number-placeholder",
        help="Placeholder to use for sanitized numbers (default: <NUMBER>)",
        type=str,
        default="<NUMBER>",
    )
    parser.add_argument(
        "--exclude-modules",
        help="Comma-separated list of module patterns to exclude",
        type=str,
        default="",
    )
    parser.add_argument(
        "--internal-modules",
        help="Comma-separated list of internal module names to exclude",
        type=str,
        default="__config__,__path__,__builtin__,__builtins__,__spec__,__loader__,__credits__,__version__,__doc__,__file__,__name__,__package__",
    )
    parser.add_argument(
        "--minify", help="Minify JSON output (removes whitespace)", action="store_true"
    )
    parser.add_argument(
        "--compact",
        help="Use even more aggressive space-saving techniques",
        action="store_true",
    )
    parser.add_argument(
        "--debug",
        help="Enable debug mode for detailed error reporting",
        action="store_true",
    )

    return parser.parse_args(args)


def main(args: Optional[List[str]] = None) -> int:
    """Main entry point for the CLI."""
    parsed_args = parse_args(args)

    # Determine output path
    output_file = parsed_args.output
    if not output_file:
        # If multiple packages, use a default name
        if len(parsed_args.packages) > 1:
            output_file = "packages.json"
        else:
            # For single package, use package name
            output_file = f"{parsed_args.packages[0]}.json"

    # Process exclude modules list
    exclude_modules = []
    if parsed_args.exclude_modules:
        exclude_modules = [m.strip() for m in parsed_args.exclude_modules.split(",")]

    # Process internal modules list
    internal_modules = []
    if parsed_args.internal_modules:
        internal_modules = [m.strip() for m in parsed_args.internal_modules.split(",")]

    try:
        # Generate simplified package documentation
        result = simplify_package(
            packages=parsed_args.packages,
            output_file=output_file,
            include_docstring=not parsed_args.no_docstrings,
            include_source=parsed_args.include_source,
            skip_tests=not parsed_args.include_tests,
            skip_simple_signatures=not parsed_args.include_simple,
            skip_private=not parsed_args.include_private,
            skip_deprecated=not parsed_args.include_deprecated,
            sanitize_data=parsed_args.sanitize,
            number_placeholder=parsed_args.number_placeholder,
            module_blocklist=exclude_modules,
            internal_modules=internal_modules,
            minify=parsed_args.minify,
            compact=parsed_args.compact,
            debug=parsed_args.debug,
        )

        print(f"Generated documentation for {len(result)} package(s)")
        return 0
    except Exception as e:
        print(f"Error generating documentation: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
