"""Core functionality for the hippogriffe package."""

import inspect
from pathlib import Path
import json
import re
import griffe
from typing import Dict, Any, List, Optional, Set, Union, Pattern

import traceback

# Patterns for detecting deprecation
DEPRECATED_PATTERN: Pattern = re.compile(
    r"(?:deprecated|deprecation|this function is deprecated|this method is deprecated|will be removed in|is deprecated)",
    re.IGNORECASE,
)

# Regular expressions to match common docstring sections
PARAM_PATTERN: Pattern = re.compile(
    r"(?:Parameters|Args|Arguments)[\s]*?[-]+\s*?(.*?)(?:(?:Returns|Raises|Yields|Examples|Notes|See Also)|$)",
    re.DOTALL | re.MULTILINE,
)

RETURNS_PATTERN: Pattern = re.compile(
    r"Returns[\s]*?[-]+\s*?(.*?)(?:(?:Raises|Yields|Examples|Notes|See Also)|$)",
    re.DOTALL | re.MULTILINE,
)

RAISES_PATTERN: Pattern = re.compile(
    r"(?:Raises|Exceptions)[\s]*?[-]+\s*?(.*?)(?:(?:Returns|Yields|Examples|Notes|See Also)|$)",
    re.DOTALL | re.MULTILINE,
)


def is_deprecated(obj) -> bool:
    """
    Check if an object is deprecated.

    Args:
        obj: The object to check

    Returns:
        True if the object is deprecated, False otherwise
    """
    # Check if the name contains _deprecated_
    if "_deprecated_" in getattr(obj, "name", ""):
        return True

    # Check docstring for deprecation notices
    if hasattr(obj, "docstring") and obj.docstring and obj.docstring.value:
        if DEPRECATED_PATTERN.search(obj.docstring.value):
            return True

    # Check decorators if available
    if hasattr(obj, "decorators") and obj.decorators:
        for decorator in obj.decorators:
            if "deprecated" in str(decorator).lower():
                return True

    return False


def sanitize_numbers(
    text: str, placeholder: str = "<NUMBER>", debug: bool = False
) -> str:
    """
    Replace floating point and integer numbers with a placeholder to protect proprietary data.

    Args:
        text: The text to sanitize
        placeholder: The placeholder to use for numbers
        debug: Whether to enable debug mode

    Returns:
        Text with numbers replaced by the placeholder
    """
    try:
        if not text:
            return text

        # This pattern matches:
        # 1. Numbers with decimal points (1.23, .123, 123.)
        # 2. Scientific notation (1e10, 1.23e-4, etc.)
        # 3. Integer numbers that aren't part of identifiers
        number_pattern = re.compile(
            r"(?<![a-zA-Z0-9_])[-+]?"  # Optional sign, not preceded by alphanumeric or underscore
            r"(?:"
            r"(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?"  # Decimal or scientific notation
            r"|"
            r"\d+"  # Integer
            r")"
            r"(?![a-zA-Z0-9_])"  # Not followed by alphanumeric or underscore
        )

        # Replace all matches with the placeholder
        sanitized = number_pattern.sub(placeholder, text)
        return sanitized
    except Exception as e:
        if debug:
            print(f"Error in sanitize_numbers: {str(e)}")
            traceback.print_exc()
        # On error, just return the original text
        return text


def compress_indentation(text: str) -> str:
    """
    Compress indentation in text to save space.

    Args:
        text: The text to compress (code or docstring)

    Returns:
        Text with compressed indentation using \n notation
    """
    lines = text.split("\n")
    compressed_lines = []

    for line in lines:
        if not line.strip():  # Skip empty lines
            compressed_lines.append("")
            continue

        # Count leading spaces
        leading_spaces = len(line) - len(line.lstrip(" "))

        # Convert to indent level (4 spaces = 1 level)
        indent_level = leading_spaces // 4

        if indent_level > 0:
            # Replace leading spaces with level notation
            compressed_line = rf"\{indent_level}{line.lstrip(' ')}"
            compressed_lines.append(compressed_line)
        else:
            compressed_lines.append(line)

    return "\n".join(compressed_lines)


def clean_docstring(
    docstring: str,
    has_params: bool = False,
    has_returns: bool = False,
    has_raises: bool = False,
) -> str:
    """
    Clean a docstring by removing sections that are redundant with structured fields.

    Args:
        docstring: The docstring to clean
        has_params: Whether parameter info is included elsewhere
        has_returns: Whether return info is included elsewhere
        has_raises: Whether exception info is included elsewhere

    Returns:
        The cleaned docstring
    """
    # Remove parameters section if we have parameter info
    if has_params:
        docstring = PARAM_PATTERN.sub("", docstring)

    # Remove returns section if we have return info
    if has_returns:
        docstring = RETURNS_PATTERN.sub("", docstring)

    # Remove raises section if we have exception info
    if has_raises:
        docstring = RAISES_PATTERN.sub("", docstring)

    # Normalize whitespace and clean up
    docstring = re.sub(r"\n\s*\n\s*\n", "\n\n", docstring)
    docstring = docstring.strip()

    return docstring


def is_data_class(obj) -> bool:
    """
    Determine if an object is a data class (either Python dataclass or Pydantic model).

    Args:
        obj: The object to check

    Returns:
        True if the object is a data class, False otherwise
    """
    # Check class name or inheritance patterns for Pydantic models
    if hasattr(obj, "obj") and obj.obj:
        cls_name = obj.obj.__name__
        module_name = getattr(obj.obj, "__module__", "")

        # Check if it's a Pydantic BaseModel subclass
        if hasattr(obj.obj, "__mro__"):
            for base in obj.obj.__mro__:
                if base.__name__ == "BaseModel" and "pydantic" in getattr(
                    base, "__module__", ""
                ):
                    return True

        # Look for dataclass decorator
        if hasattr(obj.obj, "__dataclass_params__") or getattr(
            obj.obj, "__dataclass_fields__", None
        ):
            return True

    # Check for class body indicators of a data class
    if hasattr(obj, "source") and obj.source:
        source = str(obj.source)
        # Check for field definitions typical in dataclasses
        if re.search(r"^\s*\w+\s*:\s*\w+", source, re.MULTILINE):
            return True
        # Check for Pydantic model indicators
        if "BaseModel" in source and re.search(
            r"class\s+\w+\s*\(\s*BaseModel\s*\)", source
        ):
            return True

    return False


def get_source_code(obj, obj_type: str = "unknown") -> Optional[str]:
    """
    Get the source code for an object, with docstrings removed and scope limited.

    Args:
        obj: The object to get source code for
        obj_type: The type of object ("function", "class", "module")

    Returns:
        The limited source code without docstrings, or None if it couldn't be retrieved
    """
    try:
        # Get full source code
        source = None

        # Try to get source code from griffe object
        if hasattr(obj, "source") and obj.source:
            source = str(obj.source)
        # Fallback: try to get source using inspect
        elif hasattr(obj, "obj") and obj.obj:
            try:
                source = inspect.getsource(obj.obj)
            except (TypeError, OSError):
                pass

        if not source:
            return None

        # Remove docstrings from source code
        # This regex removes triple-quoted strings that start at the beginning of a line
        # or after an assignment, which are likely to be docstrings
        source = re.sub(r'(^|\s+)"""[\s\S]*?"""', r"\1", source)
        source = re.sub(r"(^|\s+)'''[\s\S]*?'''", r"\1", source)

        # Limit the scope of the source code based on object type
        if obj_type == "class":
            # Check if it's a data class
            if is_data_class(obj):
                # For data classes, include the class definition and field definitions
                class_lines = []
                class_started = False
                in_method = False
                method_indent = 0

                for line in source.split("\n"):
                    # Start capturing at the class definition
                    if not class_started and line.strip().startswith("class "):
                        class_started = True
                        class_lines.append(line)
                        continue

                    if not class_started:
                        continue

                    # Handle the case where we're inside a method
                    if in_method:
                        # Check if this line is still part of the method
                        if (
                            not line.strip()
                            or line.startswith(" " * method_indent)
                            or line.startswith("\t" * (method_indent // 4))
                        ):
                            continue
                        else:
                            # We've exited the method
                            in_method = False

                    # Check if we're starting a method definition
                    if re.match(r"^\s+def\s+\w+\s*\(", line):
                        # Skip __init__ and add it separately
                        if not ("def __init__" in line):
                            in_method = True
                            method_indent = len(line) - len(line.lstrip())
                            continue

                    # Include the line if it's a field definition or class-level code
                    # This captures fields like "name: str" or "count: int = 0"
                    if (
                        re.match(r"^\s+\w+\s*:", line)
                        or re.match(r"^\s+\w+\s*=", line)
                        or "class " in line
                        or "__init__" in line
                    ):
                        class_lines.append(line)

                # Add __init__ method if it exists
                init_match = re.search(
                    r"(\s+def\s+__init__\s*\([^)]*\)\s*:(?:\s*\n(?:\s+[^\n]+\n)+)?)",
                    source,
                )
                if init_match and "__init__" not in "".join(class_lines):
                    class_lines.append(init_match.group(1))

                return "\n".join(class_lines).strip()
            else:
                # For regular classes, only include the class definition and __init__ method
                class_def_match = re.match(
                    r"class\s+\w+(?:\s*\([^)]*\))?\s*:\s*\n", source
                )
                if class_def_match:
                    class_def = class_def_match.group(0)

                    # Try to find the __init__ method
                    init_match = re.search(
                        r"(\s+def\s+__init__\s*\([^)]*\)\s*:(?:\s*\n(?:\s+[^\n]+\n)+)?)",
                        source,
                    )
                    if init_match:
                        # Return class definition + __init__ method
                        return (class_def + init_match.group(1)).strip()
                    else:
                        # Just return the class definition line
                        return class_def.strip()

        elif obj_type == "module":
            # For modules, only include top-level code (imports, constants, etc.)
            # Remove class and function definitions
            lines = source.split("\n")
            filtered_lines = []

            i = 0
            while i < len(lines):
                line = lines[i]
                # Skip class and function definitions and their bodies
                if re.match(r"^\s*(class|def)\s+", line):
                    # Find the end of the indented block
                    current_indent = len(line) - len(line.lstrip())
                    i += 1
                    while i < len(lines) and (
                        not lines[i].strip()
                        or len(lines[i]) - len(lines[i].lstrip()) > current_indent
                    ):
                        i += 1
                    continue
                filtered_lines.append(line)
                i += 1

            source = "\n".join(filtered_lines)

        # Clean up any blank lines created by docstring removal
        source = re.sub(r"\n\s*\n\s*\n", "\n\n", source)
        return source.strip()

    except Exception as e:
        print(f"Error getting source code: {str(e)}")
        return None


def simplify_object(
    obj,
    include_docstring: bool = True,
    include_source: bool = False,
    skip_tests: bool = True,
    skip_simple_signatures: bool = True,
    skip_private: bool = True,
    skip_deprecated: bool = True,
    sanitize_data: bool = False,
    number_placeholder: str = "<NUMBER>",
    module_blocklist: Optional[List[str]] = None,
    internal_modules: Optional[List[str]] = None,
    visited: Optional[Set[str]] = None,
    package_prefix: str = "",
    debug: bool = False,
) -> Dict[str, Any]:
    """
    Simplify a griffe object into a minimal representation with just signatures and docstrings.

    Args:
        obj: The griffe object to simplify
        include_docstring: Whether to include docstrings
        include_source: Whether to include source code (with docstrings removed)
        skip_tests: Whether to skip test modules and functions
        skip_simple_signatures: Whether to skip signatures with no arguments like func()
        skip_private: Whether to skip private variables and methods (starting with underscore)
        skip_deprecated: Whether to skip deprecated functions and methods
        sanitize_data: Whether to replace numbers with placeholders
        number_placeholder: Placeholder to use for sanitized numbers
        module_blocklist: List of module patterns to skip
        internal_modules: List of internal module names to skip even if they're dunders
        visited: Set of already visited objects to avoid duplicates
        package_prefix: The prefix of the package being analyzed
        debug: Whether to enable debug mode

    Returns:
        A dictionary with canonical paths as keys and simplified objects as values
    """
    if visited is None:
        visited = set()

    if module_blocklist is None:
        module_blocklist = []

    if internal_modules is None:
        # Common internal modules that should be skipped
        internal_modules = [
            "__config__",
            "__path__",
            "__builtin__",
            "__builtins__",
            "__spec__",
            "__loader__",
            "__credits__",
            "__version__",
            "__doc__",
            "__file__",
            "__name__",
            "__package__",
        ]

    # Build a result dictionary with canonical paths as keys
    result_dict: Dict[str, Any] = {}

    try:
        # Get canonical name for the object
        canonical_name = str(getattr(obj, "canonical_path", obj.name))

        # Skip deprecated objects if requested
        if skip_deprecated and is_deprecated(obj):
            return result_dict

        # Skip all dunder methods - check if the object name itself is a dunder
        if obj.name.startswith("__") and obj.name.endswith("__"):
            return result_dict

        # Skip if any part of the canonical path is private or in internal_modules
        path_parts = canonical_name.split(".")
        for part in path_parts:
            # Skip if any part is a known internal module
            if part in internal_modules:
                return result_dict

            # Skip if any part starts with underscore (but not standard dunders)
            if skip_private and part.startswith("_"):
                # We now skip ALL dunders - they're implementation details
                if part.startswith("__"):
                    return result_dict
                # Skip other private parts
                return result_dict

        # Skip if already visited
        if canonical_name in visited:
            return result_dict

        visited.add(canonical_name)

        # Skip test modules based on common patterns if requested
        if skip_tests:
            if (
                canonical_name.endswith(".tests")
                or ".tests." in canonical_name
                or canonical_name.endswith("_test")
                or ".test_" in canonical_name
                or canonical_name.endswith(".testing")
                or "conftest" in canonical_name
            ):
                return result_dict

        # Skip modules in blocklist
        for blocked_module in module_blocklist:
            if canonical_name.startswith(blocked_module):
                return result_dict

        # Skip objects with resolution errors
        if hasattr(obj, "error") and obj.error:
            return result_dict

        # Create object representation without canonical_name inside
        obj_dict: Dict[str, Any] = {}

        # Add docstring if requested
        if include_docstring:
            try:
                if hasattr(obj, "docstring") and obj.docstring and obj.docstring.value:
                    docstring = obj.docstring.value.strip()
                    # Compress indentation in docstring
                    docstring = compress_indentation(docstring)
                    # Sanitize numbers if requested
                    if sanitize_data:
                        docstring = sanitize_numbers(
                            docstring, number_placeholder, debug
                        )
                    obj_dict["docstring"] = docstring
            except Exception:
                pass

        # Add source code if requested
        if include_source:
            obj_type = getattr(obj, "kind", "unknown")
            # Skip source code for modules
            if obj_type != "module":
                source = get_source_code(obj, obj_type)
                source = compress_indentation(source) if source else source
                if source:
                    # Sanitize numbers if requested
                    if sanitize_data:
                        source = sanitize_numbers(source, number_placeholder)
                    obj_dict["source"] = source

        # Handle specific object types
        try:
            # Handle functions
            if hasattr(obj, "kind") and obj.kind == "function":
                # Skip test functions if requested
                if skip_tests and (
                    obj.name.startswith("test_")
                    or obj.name.endswith("_test")
                    or "test_" in canonical_name
                ):
                    return result_dict

                # Get function signature
                signature_str = None
                has_params = False
                if hasattr(obj, "signature"):
                    try:
                        if callable(obj.signature):
                            signature_str = str(obj.signature())
                        else:
                            signature_str = str(obj.signature)

                        # We have parameters if the signature has anything between parentheses
                        if (
                            signature_str
                            and "(" in signature_str
                            and not signature_str.endswith("()")
                        ):
                            has_params = True
                    except Exception:
                        pass

                # Skip simple signatures if requested
                if skip_simple_signatures and signature_str:
                    # If signature is just function() with no args, skip it
                    if signature_str.endswith("()"):
                        name_with_parens = f"{obj.name}()"
                        if signature_str == name_with_parens:
                            # Skip if there's no docstring or the docstring isn't informative
                            if not include_docstring or "docstring" not in obj_dict:
                                return result_dict

                # Include return annotation as part of the signature
                has_returns = False
                return_type = None
                if hasattr(obj, "returns") and obj.returns:
                    try:
                        return_type = str(obj.returns)
                        has_returns = True
                    except Exception:
                        pass

                # Combine signature and return type
                if signature_str:
                    if return_type:
                        # Check if the signature already has a return arrow
                        if "->" not in signature_str:
                            signature_str = f"{signature_str} -> {return_type}"
                    obj_dict["signature"] = signature_str

                # Clean up docstring if needed
                if include_docstring and "docstring" in obj_dict:
                    obj_dict["docstring"] = clean_docstring(
                        obj_dict["docstring"],
                        has_params=has_params,
                        has_returns=has_returns,
                        has_raises=False,
                    )

            # Handle classes
            elif hasattr(obj, "kind") and obj.kind == "class":
                # Skip test classes if requested
                if skip_tests and (
                    obj.name.startswith("Test")
                    or obj.name.endswith("Test")
                    or obj.name.endswith("TestCase")
                ):
                    return result_dict

                # Process class members
                if hasattr(obj, "members") and obj.members:
                    # Extract constructor signature if available
                    if "__init__" in obj.members:
                        try:
                            init_method = obj.members["__init__"]
                            # Get signature
                            has_params = False
                            if hasattr(init_method, "signature"):
                                try:
                                    if callable(init_method.signature):
                                        constructor_sig = str(init_method.signature())
                                    else:
                                        constructor_sig = str(init_method.signature)

                                    # Only add if it's not just a simple constructor
                                    if not constructor_sig.endswith("(self)"):
                                        # We have parameters if the signature has anything beyond self
                                        has_params = True

                                        # Convert __init__ signature to class signature
                                        if constructor_sig.startswith("__init__"):
                                            # Replace __init__ with the class name
                                            constructor_sig = constructor_sig.replace(
                                                "__init__", obj.name, 1
                                            )
                                            # Add return type (which is the class itself)
                                            if "->" not in constructor_sig:
                                                constructor_sig = (
                                                    f"{constructor_sig} -> {obj.name}"
                                                )
                                            obj_dict["signature"] = constructor_sig
                                        else:
                                            # Handle other cases by just showing constructor signature
                                            if "->" not in constructor_sig:
                                                constructor_sig = (
                                                    f"{constructor_sig} -> {obj.name}"
                                                )
                                            obj_dict["signature"] = constructor_sig
                                except Exception:
                                    pass

                                # Clean up docstring if needed
                                if (
                                    include_docstring
                                    and "docstring" in obj_dict
                                    and has_params
                                ):
                                    obj_dict["docstring"] = clean_docstring(
                                        obj_dict["docstring"],
                                        has_params=has_params,
                                        has_returns=False,
                                        has_raises=False,
                                    )
                        except Exception:
                            pass

                    # Process all members
                    for name, member in obj.members.items():
                        try:
                            # Skip ALL dunder methods
                            if name.startswith("__") and name.endswith("__"):
                                continue

                            # Skip private methods if requested
                            if skip_private and name.startswith("_"):
                                continue

                            # Skip external dependencies
                            member_path = getattr(member, "canonical_path", "")
                            if package_prefix and member_path:
                                path_str = str(member_path)
                                if not path_str.startswith(package_prefix):
                                    continue

                            # Only process certain types of objects
                            if getattr(member, "kind", "") in (
                                "class",
                                "module",
                                "function",
                            ):
                                # Recursively process member and get its canonical path dictionary
                                member_dict = simplify_object(
                                    member,
                                    include_docstring,
                                    include_source,
                                    skip_tests,
                                    skip_simple_signatures,
                                    skip_private,
                                    skip_deprecated,
                                    sanitize_data,
                                    number_placeholder,
                                    module_blocklist,
                                    internal_modules,
                                    visited,
                                    package_prefix,
                                )
                                # Merge the resulting dictionary into our results
                                result_dict.update(member_dict)
                        except Exception:
                            continue

            # Handle modules
            elif hasattr(obj, "kind") and obj.kind == "module":
                # For modules, only include docstring, never include source code
                if include_source:
                    # Remove any source code that might have been added
                    obj_dict.pop("source", None)

                # Skip modules without docstrings or members
                if not (
                    ("docstring" in obj_dict and obj_dict["docstring"])
                    or (hasattr(obj, "members") and obj.members)
                ):
                    return result_dict

                # Process all members
                if hasattr(obj, "members") and obj.members:
                    for name, member in obj.members.items():
                        try:
                            # Skip ALL dunder module names
                            if name.startswith("__") and name.endswith("__"):
                                continue

                            # Skip private members if requested
                            if skip_private and name.startswith("_"):
                                continue

                            # Skip external dependencies
                            member_path = getattr(member, "canonical_path", "")
                            if package_prefix and member_path:
                                path_str = str(member_path)
                                if not path_str.startswith(package_prefix):
                                    continue

                            # Only process certain types of objects
                            if getattr(member, "kind", "") in (
                                "class",
                                "module",
                                "function",
                            ):
                                # Recursively process member and get its canonical path dictionary
                                member_dict = simplify_object(
                                    member,
                                    include_docstring,
                                    include_source,
                                    skip_tests,
                                    skip_simple_signatures,
                                    skip_private,
                                    skip_deprecated,
                                    sanitize_data,
                                    number_placeholder,
                                    module_blocklist,
                                    internal_modules,
                                    visited,
                                    package_prefix,
                                )
                                # Merge the resulting dictionary into our results
                                result_dict.update(member_dict)
                        except Exception:
                            continue

        except Exception:
            pass

        # Only add this object if it has content
        if obj_dict:
            result_dict[canonical_name] = obj_dict

        return result_dict
    except Exception:
        return result_dict


def simplify_package(
    packages: Union[str, List[str]],
    output_file: Optional[Union[str, Path]] = None,
    include_docstring: bool = True,
    include_source: bool = False,
    skip_tests: bool = True,
    skip_simple_signatures: bool = True,
    skip_private: bool = True,
    skip_deprecated: bool = True,
    sanitize_data: bool = False,
    number_placeholder: str = "<NUMBER>",
    module_blocklist: Optional[List[str]] = None,
    internal_modules: Optional[List[str]] = None,
    minify: bool = False,
    compact: bool = False,
    debug: bool = False,
) -> Dict[str, Any]:
    """
    Create a simplified JSON representation of multiple packages.

    Args:
        packages: A single package name or a list of package names to process
        output_file: Path to write the JSON output (optional)
        include_docstring: Whether to include docstrings
        include_source: Whether to include source code (with docstrings removed)
        skip_tests: Whether to skip test modules and functions
        skip_simple_signatures: Whether to skip signatures with no arguments
        skip_private: Whether to skip private variables and methods (starting with underscore)
        skip_deprecated: Whether to skip deprecated functions and methods
        sanitize_data: Whether to replace numbers with placeholders
        number_placeholder: Placeholder to use for sanitized numbers
        module_blocklist: List of module patterns to skip
        internal_modules: List of internal module names to skip even if they're dunders
        minify: Whether to minify the JSON output (no whitespace)
        compact: Whether to use more aggressive space-saving techniques
        debug: Whether to enable debug mode for detailed error reporting

    Returns:
        Dictionary with package names as keys and their simplified representations
    """
    # Ensure packages is a list
    if isinstance(packages, str):
        packages = [packages]

    # Result dictionary to hold all package documentations
    result_dict: Dict[str, Any] = {}

    try:
        # Process each package
        for package_name in packages:
            print(f"Loading package: {package_name}")
            try:
                data = griffe.load(package_name)

                # Simplify the package
                package_result = simplify_object(
                    data,
                    include_docstring,
                    include_source,
                    skip_tests,
                    skip_simple_signatures,
                    skip_private,
                    skip_deprecated,
                    sanitize_data,
                    number_placeholder,
                    module_blocklist,
                    internal_modules,
                    package_prefix=package_name,
                    debug=debug,
                )

                # If package processing was successful, add to result
                if package_result:
                    result_dict[package_name] = package_result
                else:
                    print(f"Warning: No results generated for {package_name}")
                    result_dict[package_name] = {}

            except Exception as e:
                print(f"Error processing package {package_name}: {str(e)}")
                result_dict[package_name] = {"error": str(e)}

        # Apply compact mode if requested
        if compact:
            print("Applying compact mode")
            compact_dict = {}
            for pkg, pkg_data in result_dict.items():
                compact_pkg_data = {}
                for key, value in pkg_data.items():
                    compact_value = {}
                    for field, content in value.items():
                        # Shorten field names
                        if field == "docstring":
                            compact_value["d"] = content
                        elif field == "signature":
                            compact_value["s"] = content
                        elif field == "source":
                            compact_value["c"] = content  # 'c' for code
                        else:
                            compact_value[field] = content
                    compact_pkg_data[key] = compact_value
                compact_dict[pkg] = compact_pkg_data
            result_dict = compact_dict

        # Write to output file if specified
        if output_file:
            print(f"Writing output to {output_file}")
            output_path = (
                Path(output_file) if isinstance(output_file, str) else output_file
            )
            with open(output_path, "w", encoding="utf-8") as f:
                indent = None if minify else 2
                json.dump(result_dict, f, indent=indent, ensure_ascii=False)
            print(f"Saved simplified output to {output_file}")

        # Print stats
        if debug:
            print("\nPackage Processing Summary:")
            for pkg, pkg_data in result_dict.items():
                print(f"{pkg}: {len(pkg_data)} objects")

        return result_dict

    except Exception as e:
        print(f"Unexpected error in simplify_package: {str(e)}")
        return {}
