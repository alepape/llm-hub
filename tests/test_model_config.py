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
        self.assertIn("qwen36", model["aliases"])
        self.assertNotIn("big36", model["aliases"])

    def test_qwen36_context_and_concurrency(self):
        model = self.host["models"]["qwen36-35b-q6"]
        args = shlex.split(model["cmd"])
        self.assertEqual(args[args.index("-c") + 1], "32768")
        self.assertEqual(args[args.index("-np") + 1], "1")
        self.assertEqual(model["capabilities"]["context"], 32768)
        self.assertEqual(model["ttl"], 900)

    def test_qwen36_router_matches_host(self):
        self.assertNotIn("big36", [route["model_name"] for route in self.routes])
        routes = [route for route in self.routes if route["model_name"] == "qwen36"]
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

    def test_qwen4_download_selects_first_shard(self):
        model = self.host["models"]["qwen4-35b-q4"]
        args = shlex.split(model["cmd"])
        self.assertEqual(
            args[args.index("-hf") + 1], "unsloth/Qwen4-35B-A3B-GGUF"
        )
        self.assertEqual(
            args[args.index("-hff") + 1],
            "UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf",
        )
        self.assertIn("--no-mmproj", args)
        self.assertIn("qwen4", model["aliases"])

    def test_qwen4_memory_and_context_settings(self):
        model = self.host["models"]["qwen4-35b-q4"]
        args = shlex.split(model["cmd"])
        for flag, value in (
            ("--load-mode", "mmap"),
            ("--lazy-mode", "on"),
            ("-ot", "per_layer_token_embd=CPU"),
            ("-c", "131072"),
            ("-np", "1"),
            ("-ctk", "f16"),
            ("-ctv", "f16"),
        ):
            self.assertEqual(args[args.index(flag) + 1], value)
        self.assertEqual(model["capabilities"]["context"], 131072)
        self.assertEqual(model["capabilities"]["in"], ["text"])
        self.assertEqual(model["ttl"], 900)
        self.assertNotIn("--spec-type", args)

    def test_qwen4_router_matches_host(self):
        routes = [route for route in self.routes if route["model_name"] == "qwen4"]
        self.assertEqual(len(routes), 1)
        route = routes[0]
        self.assertEqual(route["litellm_params"]["model"], "openai/qwen4-35b-q4")
        self.assertEqual(route["litellm_params"]["api_base"], "os.environ/M4PRO_BASE")
        self.assertEqual(route["model_info"]["max_input_tokens"], 131072)
        self.assertGreaterEqual(
            route["litellm_params"]["timeout"], self.host["healthCheckTimeout"]
        )

    def test_existing_routes_still_use_original_models(self):
        for route in self.routes:
            if route["model_name"] == "qwen35":
                self.assertEqual(route["litellm_params"]["model"], "openai/qwen35-35b")
            elif route["model_name"] == "auto":
                self.assertIn(
                    route["litellm_params"]["model"],
                    ("openai/qwen4-35b-q4", "openai/qwen3-8b"),
                )
        self.assertNotIn("big", [route["model_name"] for route in self.routes])
        # No custom grouping that could keep multiple laptop models resident.
        self.assertNotIn("groups", self.host)
        self.assertNotIn("profiles", self.host)


if __name__ == "__main__":
    unittest.main()
