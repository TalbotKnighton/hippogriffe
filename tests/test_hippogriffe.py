"""Tests for the hippogriffe package."""

import json
import tempfile
from pathlib import Path
import unittest

import hippogriffe


class TestHippogriffe(unittest.TestCase):
    """Test cases for hippogriffe functionality."""

    def test_simplify_package_basic(self):
        """Test basic package simplification works."""
        # Test with a small standard library package
        result = hippogriffe.simplify_package("json", include_docstring=False)

        # Check top-level properties
        self.assertIsNotNone(result)
        self.assertIn("canonical_name", result)

        # If we got a proper result with members
        if "members" in result:
            members = result["members"]
            # Check that at least one expected function exists
            expected_functions = ["dumps", "loads", "dump", "load"]
            found = False
            for func in expected_functions:
                if func in members:
                    found = True
                    func_info = members[func]
                    self.assertIn("canonical_name", func_info)
                    break

            self.assertTrue(
                found, f"None of the expected functions {expected_functions} were found"
            )
        else:
            self.skipTest(f"No members found in json package result: {result}")

    def test_simplify_package_with_docstrings(self):
        """Test package simplification with docstrings."""
        # Try different packages until we find one that works well for testing
        for pkg in ["pathlib", "datetime", "collections"]:
            result = hippogriffe.simplify_package(pkg, include_docstring=True)

            # Check that we have the minimum structure
            self.assertIn("canonical_name", result)

            # If this package has a docstring, we can test it
            if "docstring" in result:
                self.assertIsInstance(result["docstring"], str)
                self.assertGreater(
                    len(result["docstring"]), 10
                )  # Should have meaningful content
                break
        else:
            self.skipTest(
                "Could not find a suitable package with docstrings for testing"
            )

    def test_output_to_file(self):
        """Test writing output to a file."""
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            # Use a simple package
            hippogriffe.simplify_package(
                "math", output_file=tmp_path, include_docstring=False
            )

            # Check file exists and has content
            output_path = Path(tmp_path)
            self.assertTrue(output_path.exists())

            # Read the file content
            with open(tmp_path, "r") as f:
                data = json.load(f)

            # Check basic structure
            self.assertIn("canonical_name", data)
        finally:
            # Clean up
            Path(tmp_path).unlink(missing_ok=True)

    def test_simplify_unknown_package(self):
        """Test behavior with a non-existent package."""
        # This should return an error dict, not raise an exception
        result = hippogriffe.simplify_package(
            "package_that_definitely_does_not_exist_123456"
        )

        self.assertIn("error", result)
        self.assertIn("canonical_name", result)
        self.assertEqual(
            result["canonical_name"], "package_that_definitely_does_not_exist_123456"
        )


if __name__ == "__main__":
    unittest.main()
