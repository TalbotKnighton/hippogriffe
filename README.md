# Hippogriffe

A lightweight tool to generate simplified documentation from Python packages using Griffe.

## Installation

```bash
pip install hippogriffe
```

## Usage

### Command Line

```bash
# Basic usage - outputs to numpy.json
hippogriffe numpy

# Specify output file
hippogriffe numpy -o numpy_simplified.json

# Exclude docstrings for smaller output
hippogriffe numpy --no-docstrings
```

### Python API

```python
from hippogriffe import simplify_package

# Generate and save to file
simplify_package("numpy", "numpy_simplified.json")

# Just get the data without saving
data = simplify_package("numpy", output_file=None)

# Exclude docstrings
data = simplify_package("numpy", include_docstring=False)
```

## Purpose

Hippogriffe creates concise documentation of Python packages that can be used as context for
Large Language Models (LLMs). It extracts function signatures, class constructors, and 
docstrings while minimizing duplication to save on token usage.

## License

MIT