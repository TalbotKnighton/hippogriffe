"""Core functionality for the hippogriffe package."""

from pathlib import Path
import json
import griffe
from typing import Dict, Any, Optional, Set, Union


def simplify_object(
    obj,
    include_docstring: bool = True,
    visited: Optional[Set[str]] = None,
    package_prefix: str = "",
) -> Dict[str, Any]:
    """
    Simplify a griffe object into a minimal representation with just signatures and docstrings.

    Args:
        obj: The griffe object to simplify
        include_docstring: Whether to include docstrings
        visited: Set of already visited objects to avoid duplicates
        package_prefix: The prefix of the package being analyzed

    Returns:
        A dictionary representation of the object
    """
    if visited is None:
        visited = set()

    try:
        # Get canonical name for the object
        canonical_name = str(getattr(obj, "canonical_path", obj.name))

        # Skip if already visited
        if canonical_name in visited:
            return {"ref": canonical_name}

        visited.add(canonical_name)

        # Skip objects with resolution errors
        if hasattr(obj, "error") and obj.error:
            return {"canonical_name": canonical_name, "error": "Resolution error"}

        result: Dict[str, Any] = {"canonical_name": canonical_name}

        # Add docstring if requested
        if include_docstring:
            try:
                if hasattr(obj, "docstring") and obj.docstring and obj.docstring.value:
                    result["docstring"] = obj.docstring.value.strip()
            except Exception:
                pass  # Skip docstrings that can't be resolved

        # Handle different object types
        try:
            # Handle functions
            if hasattr(obj, "kind") and obj.kind == "function":
                # Skip dunder methods to save space
                if obj.name.startswith("__") and obj.name.endswith("__"):
                    return {
                        "canonical_name": canonical_name,
                        "skipped": "dunder method",
                    }

                # Get function signature
                if hasattr(obj, "signature"):
                    try:
                        if callable(obj.signature):
                            result["signature"] = str(obj.signature())
                        else:
                            result["signature"] = str(obj.signature)
                    except Exception:
                        pass  # Skip problematic signatures

                # Include return annotation if available
                if hasattr(obj, "returns") and obj.returns:
                    try:
                        result["returns"] = str(obj.returns)
                    except Exception:
                        pass  # Skip problematic return annotations

            # Handle classes
            elif hasattr(obj, "kind") and obj.kind == "class":
                # Process class members
                if hasattr(obj, "members") and obj.members:
                    # Extract constructor signature if available
                    if "__init__" in obj.members:
                        try:
                            init_method = obj.members["__init__"]

                            # Get signature
                            if hasattr(init_method, "signature"):
                                try:
                                    if callable(init_method.signature):
                                        result["constructor"] = str(
                                            init_method.signature()
                                        )
                                    else:
                                        result["constructor"] = str(
                                            init_method.signature
                                        )
                                except Exception:
                                    pass  # Skip problematic signatures
                        except Exception:
                            pass  # Skip problematic constructors

                    # Process non-dunder members
                    members_dict: Dict[str, Any] = {}
                    for name, member in obj.members.items():
                        try:
                            # Skip private and dunder methods
                            if name.startswith("_"):
                                continue

                            # Skip external dependencies
                            member_path = getattr(member, "canonical_path", "")
                            if package_prefix and member_path:
                                path_str = str(member_path)
                                if not path_str.startswith(package_prefix):
                                    continue  # Skip external references

                            # Only process certain types of objects
                            if getattr(member, "kind", "") in ("class", "function"):
                                processed = simplify_object(
                                    member, include_docstring, visited, package_prefix
                                )
                                if processed:  # Only include if processing succeeded
                                    members_dict[name] = processed
                        except Exception:
                            continue  # Skip problematic members

                    # Only add members if we found any
                    if members_dict:
                        result["members"] = members_dict

            # Handle modules
            elif hasattr(obj, "kind") and obj.kind == "module":
                # Process members but avoid duplicate code
                if hasattr(obj, "members") and obj.members:
                    members_dict: Dict[str, Any] = {}
                    for name, member in obj.members.items():
                        try:
                            # Skip private members
                            if name.startswith("_"):
                                continue

                            # Skip external dependencies
                            member_path = getattr(member, "canonical_path", "")
                            if package_prefix and member_path:
                                path_str = str(member_path)
                                if not path_str.startswith(package_prefix):
                                    continue  # Skip external references

                            # Only process certain types of objects
                            if getattr(member, "kind", "") in (
                                "class",
                                "module",
                                "function",
                            ):
                                processed = simplify_object(
                                    member, include_docstring, visited, package_prefix
                                )
                                if processed:  # Only include if processing succeeded
                                    members_dict[name] = processed
                        except Exception:
                            continue  # Skip problematic members

                    # Only add members if we found any
                    if members_dict:
                        result["members"] = members_dict

        except Exception as e:
            result["processing_error"] = str(e)

        return result
    except Exception as e:
        # Return minimal information on error instead of None
        return {"error": str(e), "canonical_name": getattr(obj, "name", "unknown")}


def simplify_package(
    package_name: str,
    output_file: Optional[Union[str, Path]] = None,
    include_docstring: bool = True,
) -> Dict[str, Any]:
    """
    Create a simplified JSON representation of a package.

    Args:
        package_name: Name of the package to process
        output_file: Path to write the JSON output (optional)
        include_docstring: Whether to include docstrings

    Returns:
        Dictionary representation of the package
    """
    try:
        data = griffe.load(package_name)
        simplified = simplify_object(
            data, include_docstring, package_prefix=package_name
        )

        # Ensure we always return at least a basic structure
        if not simplified:
            simplified = {
                "canonical_name": package_name,
                "error": "Failed to simplify package",
            }

        if output_file:
            output_path = (
                Path(output_file) if isinstance(output_file, str) else output_file
            )
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(simplified, f, indent=2, ensure_ascii=False)
            print(f"Saved simplified output to {output_file}")

        return simplified
    except Exception as e:
        error_data: Dict[str, Any] = {"error": str(e), "canonical_name": package_name}
        if output_file:
            output_path = (
                Path(output_file) if isinstance(output_file, str) else output_file
            )
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(error_data, f, indent=2)
            print(f"Error occurred, saved error info to {output_file}")
        return error_data
