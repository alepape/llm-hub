"""Catalogue consistency checks; no downloads or inference required."""

from pathlib import Path
import shlex
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]


class ModelConfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host = yaml.safe_load(
            (ROOT / "config/llama-swap/m4pro.yaml").read_text()
        )
        cls.routes = yaml.safe_load(
            (ROOT / "config/router/config.yaml").read_text()
        )["model_list"]

    def test_qwen36_download_is_exact_q6_k(self):
        model = self.host["models"]["qwen36-35b-q6"]
        args = shlex.split(model["cmd"])
        self.assertEqual(
            args[args.index("-hf") + 1],
            "bartowski/Qwen_Qwen3.6-35B-A3B-GGUF",
        )
        self.assertEqual(
            args[args.index("-hff") + 1],
            "Qwen_Qwen3.6-35B-A3B-Q6_K.gguf",
        )
        self.assertIn("--no-mmproj", args)
        self.assertIn("big36", model["aliases"])

    def test_qwen36_context_and_concurrency(self):
        model = self.host["models"]["qwen36-35b-q6"]
        args = shlex.split(model["cmd"])
        self.assertEqual(args[args.index("-c") + 1], "32768")
        self.assertEqual(args[args.index("-np") + 1], "1")
        self.assertEqual(model["capabilities"]["context"], 32768)
        self.assertEqual(model["ttl"], 900)

    def test_qwen36_router_matches_host(self):
        routes = [route for route in self.routes if route["model_name"] == "big36"]
        self.assertEqual(len(routes), 1)
        route = routes[0]
        self.assertEqual(route["litellm_params"]["model"], "openai/qwen36-35b-q6")
        self.assertEqual(route["litellm_params"]["api_base"], "os.environ/M4PRO_BASE")
        self.assertEqual(route["model_info"]["max_input_tokens"], 32768)
        self.assertGreaterEqual(
            route["litellm_params"]["timeout"], self.host["healthCheckTimeout"]
        )

    def test_gemma4_download_is_exact_q5_k_m(self):
        model = self.host["models"]["gemma4-31b-q5"]
        args = shlex.split(model["cmd"])
        self.assertEqual(
            args[args.index("-hf") + 1],
            "bartowski/google_gemma-4-31B-it-GGUF",
        )
        self.assertEqual(
            args[args.index("-hff") + 1],
            "google_gemma-4-31B-it-Q5_K_M.gguf",
        )
        self.assertIn("--no-mmproj", args)
        self.assertIn("gemma4", model["aliases"])

    def test_gemma4_context_and_concurrency(self):
        model = self.host["models"]["gemma4-31b-q5"]
        args = shlex.split(model["cmd"])
        self.assertEqual(args[args.index("-c") + 1], "32768")
        self.assertEqual(args[args.index("-np") + 1], "1")
        self.assertEqual(model["capabilities"]["context"], 32768)
        self.assertEqual(model["capabilities"]["in"], ["text"])
        self.assertEqual(model["ttl"], 900)

    def test_gemma4_router_matches_host(self):
        routes = [route for route in self.routes if route["model_name"] == "gemma4"]
        self.assertEqual(len(routes), 1)
        route = routes[0]
        self.assertEqual(route["litellm_params"]["model"], "openai/gemma4-31b-q5")
        self.assertEqual(route["litellm_params"]["api_base"], "os.environ/M4PRO_BASE")
        self.assertEqual(route["model_info"]["max_input_tokens"], 32768)
        self.assertGreaterEqual(
            route["litellm_params"]["timeout"], self.host["healthCheckTimeout"]
        )

    def test_existing_routes_still_use_original_models(self):
        for route in self.routes:
            if route["model_name"] == "big":
                self.assertEqual(route["litellm_params"]["model"], "openai/qwen35-35b")
            elif route["model_name"] == "auto":
                self.assertIn(
                    route["litellm_params"]["model"],
                    ("openai/qwen35-35b", "openai/qwen3-8b"),
                )
        # No custom grouping that could keep multiple laptop models resident.
        self.assertNotIn("groups", self.host)
        self.assertNotIn("profiles", self.host)


if __name__ == "__main__":
    unittest.main()
