import traceback
import unittest
from unittest.mock import patch

import requests
from reopt_pysam_vn.reopt import preprocess
from reopt_pysam_vn.reopt.sanitize import redact_sensitive_fields


class TestApiResultSanitization(unittest.TestCase):
    def test_redact_sensitive_fields_removes_api_keys_recursively(self):
        payload = {
            "api_key": "top-secret",
            "inputs": {
                "nested": {
                    "api_key": "nested-secret",
                    "keep": 123,
                }
            },
            "items": [
                {"api_key": "array-secret", "name": "row1"},
                "safe",
            ],
        }

        sanitized = redact_sensitive_fields(payload)

        self.assertNotIn("api_key", sanitized)
        self.assertNotIn("api_key", sanitized["inputs"]["nested"])
        self.assertNotIn("api_key", sanitized["items"][0])
        self.assertEqual(sanitized["inputs"]["nested"]["keep"], 123)
        self.assertEqual(sanitized["items"][1], "safe")


class TestApiKeyStaysOutOfErrors(unittest.TestCase):
    def test_http_error_text_hides_the_key(self):
        reply = requests.Response()
        reply.status_code = 403
        reply.url = "https://example.test/job/?api_key=s3cret"
        with (
            patch.object(preprocess.requests, "post", return_value=reply),
            self.assertRaises(requests.HTTPError) as caught,
        ):
            preprocess.run_vietnam_reopt({}, "s3cret", apply_defaults=False)
        self.assertNotIn("s3cret", "".join(traceback.format_exception(caught.exception)))

    def test_connection_error_text_hides_the_key(self):
        failure = requests.ConnectionError("Max retries exceeded with url: /job/?api_key=s3cret")
        with (
            patch.object(preprocess.requests, "post", side_effect=failure),
            self.assertRaises(requests.ConnectionError) as caught,
        ):
            preprocess.run_vietnam_reopt({}, "s3cret", apply_defaults=False)
        self.assertNotIn("s3cret", "".join(traceback.format_exception(caught.exception)))

    def test_error_text_stays_readable_without_a_key(self):
        failure = requests.ConnectionError("Max retries exceeded")
        with (
            patch.object(preprocess.requests, "post", side_effect=failure),
            self.assertRaisesRegex(requests.ConnectionError, "^Max retries exceeded$"),
        ):
            preprocess.run_vietnam_reopt({}, "", apply_defaults=False)


if __name__ == "__main__":
    unittest.main()
