import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from app import lambda_handler


class APITests(unittest.TestCase):
    def invoke(self, path, method="GET"):
        result = lambda_handler({"httpMethod": method, "path": path}, None)
        return result["statusCode"], json.loads(result["body"])

    def test_health_is_explicit_about_rag_scope(self):
        status, body = self.invoke("/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertFalse(body["ragEnabled"])

    def test_disallowed_write(self):
        self.assertEqual(self.invoke("/documents", "POST")[0], 405)

    def test_unknown_route(self):
        self.assertEqual(self.invoke("/unknown")[0], 404)

    def test_documents_require_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(self.invoke("/documents")[0], 503)

    def test_documents_filter_directory_markers(self):
        s3 = Mock()
        s3.list_objects_v2.return_value = {"Contents": [
            {"Key": "documents/", "Size": 0},
            {"Key": "documents/sample.txt", "Size": 20}], "IsTruncated": False}
        sdk = SimpleNamespace(client=Mock(return_value=s3))
        with patch.dict(os.environ, {"DOCUMENT_BUCKET": "test-bucket"}), patch.dict(sys.modules, {"boto3": sdk}):
            status, body = self.invoke("/documents")
        self.assertEqual(status, 200)
        self.assertEqual(body["count"], 1)
        s3.list_objects_v2.assert_called_once_with(Bucket="test-bucket", Prefix="documents/", MaxKeys=20)

    def test_storage_failure_does_not_expose_exception(self):
        sdk = SimpleNamespace(client=Mock(side_effect=RuntimeError("private-internal-value")))
        with patch.dict(os.environ, {"DOCUMENT_BUCKET": "test"}), patch.dict(sys.modules, {"boto3": sdk}):
            status, body = self.invoke("/documents")
        self.assertEqual(status, 503)
        self.assertNotIn("private-internal-value", json.dumps(body))


if __name__ == "__main__":
    unittest.main()
