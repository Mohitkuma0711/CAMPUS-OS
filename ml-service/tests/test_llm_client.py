import logging
import unittest
from unittest.mock import patch

from flask import Flask

from gemini_client import GeminiUnavailableError
from llm_routes import llm_routes


class BrokenStream:
    def write(self, text):
        raise OSError(5, f"Input/output error while writing {len(text)} characters")

    def flush(self):
        raise OSError(5, "Input/output error")


class LlmRouteTests(unittest.TestCase):
    def test_improve_answer_succeeds_when_stderr_is_unavailable(self):
        app = Flask(__name__)
        app.register_blueprint(llm_routes)
        logger = logging.getLogger("llm_client")
        original_handlers = logger.handlers[:]
        original_level = logger.level
        original_propagate = logger.propagate
        logger.handlers[:] = [logging.StreamHandler(BrokenStream())]
        logger.setLevel(logging.INFO)
        logger.propagate = False

        try:
            with (
                patch("sys.stderr", BrokenStream()),
                patch("logging.raiseExceptions", False),
                patch("llm_client.get_cached", return_value=None),
                patch("llm_client.set_cached"),
                patch(
                    "llm_client.generate_gemini",
                    return_value={"improved": "Built reliable software", "notes": "Clarified wording."},
                ),
            ):
                response = app.test_client().post(
                    "/api/llm/improve-answer",
                    json={"answer": "Worked on software"},
                )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json()["improved"], "Built reliable software")
        finally:
            logger.handlers[:] = original_handlers
            logger.setLevel(original_level)
            logger.propagate = original_propagate

    def test_resume_review_returns_json_when_provider_times_out(self):
        app = Flask(__name__)
        app.register_blueprint(llm_routes)

        with patch(
            "llm_routes.generate",
            side_effect=GeminiUnavailableError("Gemini request failed (ReadTimeout)"),
        ):
            response = app.test_client().post(
                "/api/llm/improve-resume",
                json={"resume": {"basics": {"name": "Test Candidate"}}},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json()["error"],
            "AI resume review is temporarily unavailable. Please try again.",
        )


if __name__ == "__main__":
    unittest.main()
