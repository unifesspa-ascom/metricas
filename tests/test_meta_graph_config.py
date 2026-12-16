import os
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from meta_graph_config import graph_config, DEFAULT_VERSION, CANDIDATE_VERSION


class GraphConfigTests(unittest.TestCase):
    def test_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(graph_config(), (DEFAULT_VERSION, "https://graph.facebook.com/" + DEFAULT_VERSION))

    def test_candidate_override(self):
        with patch.dict(os.environ, {"META_GRAPH_API_VERSION": CANDIDATE_VERSION}):
            self.assertEqual(graph_config(), (CANDIDATE_VERSION, "https://graph.facebook.com/" + CANDIDATE_VERSION))

    def test_invalid_version(self):
        for value in ("", "latest", "https://example.com", "v26.0/anything", "v26.0 "):
            with patch.dict(os.environ, {"META_GRAPH_API_VERSION": value}):
                with self.assertRaises(ValueError):
                    graph_config()
