import importlib.util
import json
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

from codex_usage import remaining_percent


class ParserTests(unittest.TestCase):
    def test_explicit_remaining_and_used(self):
        for text, window, result in (
            ("5-hour limit\n98% left", "five_hour", 98),
            ("5h limit\n0% left", "five_hour", 0),
            ("Weekly limit: 0 % used", "weekly", 100),
            ("5‑часовой лимит\nОсталось 87 %", "five_hour", 87),
            ("Недельный лимит\nИспользовано 9%", "weekly", 91),
            ("5 ч.\n40％ remaining", "five_hour", 40),
        ):
            with self.subTest(text=text):
                self.assertEqual(remaining_percent(text, window), result)

    def test_bare_percent_requires_explicit_mode(self):
        self.assertIsNone(remaining_percent("Weekly limit\n20%", "weekly"))
        self.assertEqual(remaining_percent("Weekly limit\n20%", "weekly", "remaining"), 20)
        self.assertEqual(remaining_percent("Weekly limit\n20%", "weekly", "used"), 80)
        self.assertEqual(remaining_percent("Weekly limit\n20% left", "weekly", "used"), 20)

    def test_uncertain_values_are_not_guessed(self):
        for text in (
            "", "98% left", "5h: 98% left", "Weekly and 5h: 98% left",
            "Weekly limit\n98% left / 2% used", "Weekly limit\n101% left",
            "Weekly limit\n99.9% left", "Weekly limit\n99,9% left",
            "Weekly limit\n-5% left", "Weekly limit\n− 5% left",
            "Weekly limit\n5%% left", "Weekly limit\n60% left and used",
            "Weekly limit\n25% left\n205% used",
        ):
            with self.subTest(text=text):
                self.assertIsNone(remaining_percent(text, "weekly"))


class Frame:
    shape = (100, 160, 3)

    def __init__(self):
        self.crops = []

    def __getitem__(self, slices):
        region = tuple((s.start, s.stop) for s in slices)
        self.crops.append(region)
        return region


def mock_server(usage_only=False):
    """Import the production module with only its external capture/MCP dependencies stubbed."""
    class MCPServer:
        def __init__(self, name):
            self.tools = {}

        def tool(self):
            def register(fn):
                self.tools[fn.__name__] = fn
                return fn
            return register

    fake_mcp = types.ModuleType("mcp.server.mcpserver")
    fake_mcp.MCPServer = MCPServer
    fake_mcp.Image = type("Image", (), {})
    fake_cv2 = types.ModuleType("cv2")
    fake_cv2.INTER_CUBIC = 2
    fake_cv2.resize = lambda crop, *args, **kwargs: crop
    modules = {
        "mcp": types.ModuleType("mcp"),
        "mcp.server": types.ModuleType("mcp.server"),
        "mcp.server.mcpserver": fake_mcp,
        "cv2": fake_cv2,
    }
    spec = importlib.util.spec_from_file_location(
        "capture_ocr_server_under_test", Path(__file__).resolve().parents[1] / "server.py"
    )
    module = importlib.util.module_from_spec(spec)
    with (
        patch.dict(sys.modules, modules),
        patch.dict(os.environ, {"CODEX_USAGE_ONLY": "1" if usage_only else "0"}),
    ):
        spec.loader.exec_module(module)
    return module


def meter(label, amount, score=0.99):
    return [
        (1, 1, 70, 10, label, 0.99),
        (1, 20, 70, 10, amount, score),
        (1, 40, 70, 10, "PRIVATE TEXT", 0.99),
    ]


class UsageToolTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.server = mock_server()
        self.tool = self.server.mcp.tools["get_codex_usage"]
        self.env = {
            "CODEX_USAGE_5H_REGION": "2,1,80,40",
            "CODEX_USAGE_WEEKLY_REGION": "2,50,80,40",
        }

    async def test_one_frame_two_configured_crops_no_plaintext(self):
        frame = Frame()
        with (
            patch.dict(os.environ, self.env, clear=True),
            patch.object(self.server, "_grab", return_value=frame) as grab,
            patch.object(self.server, "_ocr_rapid", side_effect=[
                meter("5-hour limit", "98% left"), meter("Weekly limit", "12% used"),
            ]) as ocr,
        ):
            actual = await self.tool()
        self.assertEqual(actual, {"five_hour_remaining_pct": 98, "weekly_remaining_pct": 88})
        self.assertNotIn("PRIVATE", json.dumps(actual))
        self.assertEqual(frame.crops, [((1, 41), (2, 82)), ((50, 90), (2, 82))])
        grab.assert_called_once_with()
        self.assertEqual(ocr.call_count, 2)

    def test_usage_only_hides_raw_tools(self):
        self.assertEqual(set(mock_server(usage_only=True).mcp.tools), {"get_codex_usage"})
        self.assertEqual(set(self.server.mcp.tools), {"get_codex_usage", "read_screen", "screenshot"})

    async def test_unconfigured_never_captures(self):
        with patch.dict(os.environ, {"CODEX_USAGE_5H_REGION": "-1,0,20,20"}, clear=True):
            with patch.object(self.server, "_grab") as grab:
                result = await self.tool()
        self.assertEqual(result, {"five_hour_remaining_pct": None, "weekly_remaining_pct": None})
        grab.assert_not_called()

    async def test_out_of_bounds_crop_abstains(self):
        env = self.env | {"CODEX_USAGE_5H_REGION": "160,10,1,1"}
        frame = Frame()
        with (
            patch.dict(os.environ, env, clear=True),
            patch.object(self.server, "_grab", return_value=frame),
            patch.object(self.server, "_ocr_rapid", return_value=meter("Weekly", "90% left")) as ocr,
        ):
            result = await self.tool()
        self.assertEqual(result, {"five_hour_remaining_pct": None, "weekly_remaining_pct": 90})
        ocr.assert_called_once()

    async def test_low_confidence_and_ocr_failure_are_null(self):
        with (
            patch.dict(os.environ, self.env, clear=True),
            patch.object(self.server, "_grab", return_value=Frame()),
            patch.object(self.server, "_ocr_rapid", side_effect=[
                meter("5h limit", "98% left", 0.4), RuntimeError("PRIVATE TEXT"),
            ]),
        ):
            result = await self.tool()
        self.assertEqual(result, {"five_hour_remaining_pct": None, "weekly_remaining_pct": None})

    async def test_no_capture_signal_is_null(self):
        with (
            patch.dict(os.environ, self.env, clear=True),
            patch.object(self.server, "_grab", side_effect=RuntimeError("no signal")),
        ):
            result = await self.tool()
        self.assertEqual(result, {"five_hour_remaining_pct": None, "weekly_remaining_pct": None})
