import os
import runpy
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

SETTINGS_FILE = Path(__file__).resolve().parent.parent / "settings.py"

AWS_ENV = {
    "AWS_ACCESS_KEY_ID": "test-access-key",
    "AWS_SECRET_ACCESS_KEY": "test-secret-key",
    "AWS_STORAGE_BUCKET_NAME": "test-bucket",
    "AWS_S3_REGION_NAME": "us-east-2",
}


def load_settings(**env):
    """Evaluate settings.py under the given environment, without the
    machine's own AWS or Heroku variables leaking in."""
    clean = {
        key: value
        for key, value in os.environ.items()
        if key not in AWS_ENV and key != "DYNO"
    }
    with mock.patch.dict(os.environ, {**clean, **env}, clear=True):
        return runpy.run_path(str(SETTINGS_FILE))


class StorageSettingsTests(SimpleTestCase):
    """Uploads go to S3 when the AWS variables are set, as on Heroku."""

    def test_aws_variables_switch_uploads_to_private_regional_s3(self):
        settings = load_settings(**AWS_ENV)

        storage = settings["STORAGES"]["default"]
        options = storage["OPTIONS"]
        self.assertEqual(storage["BACKEND"], "storages.backends.s3.S3Storage")
        self.assertEqual(options["bucket_name"], "test-bucket")
        self.assertEqual(options["region_name"], "us-east-2")
        self.assertEqual(options["endpoint_url"], "https://s3.us-east-2.amazonaws.com")
        self.assertEqual(options["signature_version"], "s3v4")
        self.assertEqual(options["location"], "media")
        self.assertIsNone(options["default_acl"])
        self.assertTrue(options["querystring_auth"])
        self.assertFalse(options["file_overwrite"])

    def test_missing_aws_variable_keeps_uploads_local(self):
        partial = {**AWS_ENV, "AWS_SECRET_ACCESS_KEY": ""}

        settings = load_settings(**partial)

        self.assertEqual(
            settings["STORAGES"]["default"]["BACKEND"],
            "django.core.files.storage.FileSystemStorage",
        )

    def test_heroku_without_s3_refuses_to_start(self):
        with self.assertRaisesMessage(RuntimeError, "Amazon S3 configuration"):
            load_settings(DYNO="web.1")
