"""Unit tests for the Inkscape exporter, with the renderer mocked."""

import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

# Load the script without changing the hyphenated filename used by Inkscape.
SCRIPT = Path(__file__).resolve().parents[1] / "export-square-pngs.py"
SPEC = importlib.util.spec_from_file_location("export_square_pngs", SCRIPT)
exporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)


class SquarePNGTests(unittest.TestCase):
    """Exercise the exporter with isolated source, destination and preferences."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.source = self.directory / "source icon.svg"
        self.destination = self.directory / "new" / "pngs"

    def svg(self, attributes='width="64" height="64"'):
        """Write a minimal SVG with the requested root attributes."""
        self.source.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" '
            'xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" '
            f'{attributes}/>', encoding="utf-8"
        )
        return self.source

    @staticmethod
    def render(arguments, **kwargs):
        """Simulate a successful renderer by writing the requested staging file."""
        filename = next(arg.partition("=")[2] for arg in arguments if arg.startswith("--export-filename="))
        Path(filename).write_bytes(b"rendered")
        return subprocess.CompletedProcess(arguments, 0, stdout="", stderr="")

    def test_square_page_supports_pixels_mixed_units_and_viewbox(self):
        for dimensions in ('width="128" height="128px"', 'width="1in" height="25.4mm"',
                           'viewBox="0,0,64,64"'):
            with self.subTest(dimensions=dimensions):
                self.assertEqual(exporter.check_square(self.svg(dimensions)).tag, exporter.SVG_TAG)

    def test_rejects_rectangular_or_invalid_page(self):
        for dimensions in ('width="24" height="48"', 'width="0" height="0"',
                           'viewBox="0 0 32 64"', 'width="100%" height="50%"', ''):
            with self.subTest(dimensions=dimensions), self.assertRaises(ValueError):
                exporter.check_square(self.svg(dimensions))

    def test_custom_sizes_preserve_order_and_reject_invalid_values(self):
        self.assertEqual(exporter.parse_sizes("512, 32, 128"), (512, 32, 128))
        for invalid in ("", "0", "-16", "32.5", "32,", "32,32"):
            with self.subTest(invalid=invalid), self.assertRaises(argparse.ArgumentTypeError):
                exporter.parse_sizes(invalid)

    def test_environment_command_takes_precedence(self):
        with patch.dict(os.environ, {"INKSCAPE_COMMAND": "/custom/Inkscape"}):
            self.assertEqual(exporter.inkscape_command(), "/custom/Inkscape")

    def test_exports_requested_sizes_and_opaque_background(self):
        with patch.object(exporter, "inkscape_command", return_value="inkscape"), \
             patch.object(exporter.subprocess, "run", side_effect=self.render) as render:
            outputs = exporter.export_pngs(self.svg(), self.destination, "A1B2C3", (32, 512))

        self.assertEqual([file.name for file in outputs], ["source icon-32x32.png", "source icon-512x512.png"])
        self.assertEqual(set(self.destination.iterdir()), set(outputs))
        for size, call in zip((32, 512), render.call_args_list):
            arguments = call.args[0]
            self.assertEqual(arguments[:2], ["inkscape", str(self.source)])
            for flag in (f"--export-width={size}", f"--export-height={size}", "--export-area-page",
                         "--export-background=#A1B2C3", "--export-background-opacity=1", "--export-png-color-mode=RGB_8"):
                self.assertIn(flag, arguments)

    def test_open_document_uses_document_name_or_drawing(self):
        for attributes, stem in (('sodipodi:docname="My Icon.svg" viewBox="0 0 16 16"', "My Icon"),
                                 ('viewBox="0 0 16 16"', "drawing")):
            with self.subTest(stem=stem), patch.object(exporter, "inkscape_command", return_value="inkscape"), \
                 patch.object(exporter.subprocess, "run", side_effect=self.render):
                outputs = exporter.export_pngs(
                    self.svg(attributes), self.destination, "FFFFFF", (16,), use_document_name=True
                )
                self.assertEqual(outputs[0].name, f"{stem}-16x16.png")

    def test_invalid_background_stops_before_creating_the_destination(self):
        for background in ("#FFFFFF", "FFF", "zzzzzz"):
            with self.subTest(background=background), self.assertRaisesRegex(ValueError, "six-digit"):
                exporter.export_pngs(self.svg(), self.destination, background, (16,))
        self.assertFalse(self.destination.exists())

    def test_existing_output_is_preserved_and_render_is_skipped(self):
        self.destination.mkdir(parents=True)
        existing = self.destination / "source icon-32x32.png"
        existing.write_bytes(b"existing")
        with patch.object(exporter, "inkscape_command", return_value="inkscape"), \
             patch.object(exporter.subprocess, "run") as render:
            with self.assertRaisesRegex(ValueError, "already exists"):
                exporter.export_pngs(self.svg(), self.destination, "FFFFFF", (16, 32))
            render.assert_not_called()
        self.assertEqual(existing.read_bytes(), b"existing")

    def test_failed_render_does_not_publish_partial_output(self):
        def fail_second_render(arguments, **kwargs):
            if "--export-width=32" in arguments:
                return subprocess.CompletedProcess(arguments, 1, stdout="", stderr="render failed")
            return self.render(arguments, **kwargs)

        with patch.object(exporter, "inkscape_command", return_value="inkscape"), \
             patch.object(exporter.subprocess, "run", side_effect=fail_second_render):
            with self.assertRaisesRegex(ValueError, "render failed"):
                exporter.export_pngs(self.svg(), self.destination, "FFFFFF", (16, 32))
        self.assertEqual(list(self.destination.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
