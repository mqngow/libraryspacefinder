import io
import shutil
import tempfile
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from spaces.models import ConditionReply, ConditionReport, Library, Space

User = get_user_model()
TEMP_MEDIA = tempfile.mkdtemp()


def png_upload(name="issue.png"):
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), "orange").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


@override_settings(
    MEDIA_ROOT=TEMP_MEDIA,
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
)
class ReportDeleteAndImageTests(TestCase):
    """Authors and staff can delete threads; threads can carry a photo."""

    @classmethod
    def setUpTestData(cls):
        library = Library.objects.create(name="Photo Library", location="2 Lens Way")
        cls.space = Space.objects.create(
            library=library,
            name="Snapshot Room",
            space_type=Space.SpaceType.STUDY_ROOM,
            floor="1",
            capacity=4,
        )
        cls.author = User.objects.create_user(username="author", email="a@virginia.edu")
        cls.stranger = User.objects.create_user(username="stranger", email="s@virginia.edu")
        cls.staff = User.objects.create_user(
            username="staff", email="staff@virginia.edu", is_staff=True
        )

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def make_report(self):
        report = ConditionReport.objects.create(
            space=self.space,
            author=self.author,
            category=ConditionReport.Category.OTHER,
            body="Chair is broken.",
        )
        ConditionReply.objects.create(report=report, author=self.stranger, body="Same.")
        return report

    def delete_url(self, report):
        return reverse("condition_report_delete", args=[self.space.pk, report.pk])

    def test_author_can_delete_own_thread(self):
        report = self.make_report()
        self.client.force_login(self.author)

        response = self.client.post(self.delete_url(report))

        self.assertRedirects(response, reverse("space_detail", args=[self.space.pk]))
        self.assertFalse(ConditionReport.objects.exists())
        self.assertFalse(ConditionReply.objects.exists())

    def test_staff_can_delete_any_thread(self):
        report = self.make_report()
        self.client.force_login(self.staff)

        self.client.post(self.delete_url(report))

        self.assertFalse(ConditionReport.objects.filter(pk=report.pk).exists())

    def test_other_user_cannot_delete_thread(self):
        report = self.make_report()
        self.client.force_login(self.stranger)

        response = self.client.post(self.delete_url(report))

        self.assertEqual(response.status_code, 403)
        self.assertTrue(ConditionReport.objects.filter(pk=report.pk).exists())

    def test_anonymous_user_is_sent_to_login(self):
        report = self.make_report()

        response = self.client.post(self.delete_url(report))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)
        self.assertTrue(ConditionReport.objects.filter(pk=report.pk).exists())

    def test_delete_requires_post(self):
        report = self.make_report()
        self.client.force_login(self.author)

        self.assertEqual(self.client.get(self.delete_url(report)).status_code, 405)

    def test_delete_button_only_shown_to_author_and_staff(self):
        self.make_report()
        detail = reverse("space_detail", args=[self.space.pk])

        self.assertNotContains(self.client.get(detail), "Delete thread")
        self.client.force_login(self.stranger)
        self.assertNotContains(self.client.get(detail), "Delete thread")
        self.client.force_login(self.author)
        self.assertContains(self.client.get(detail), "Delete thread")
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(detail), "Delete thread")

    def test_thread_with_photo_is_saved_and_displayed(self):
        self.client.force_login(self.author)

        self.client.post(
            reverse("condition_report_create", args=[self.space.pk]),
            {"category": "cleanliness", "body": "Spill on the table.", "image": png_upload()},
        )

        report = ConditionReport.objects.get()
        self.assertTrue(report.image.name.startswith("condition_reports/"))
        response = self.client.get(reverse("space_detail", args=[self.space.pk]))
        self.assertContains(response, report.image.url)

    def test_non_image_upload_is_rejected(self):
        self.client.force_login(self.author)
        bogus = SimpleUploadedFile("notes.png", b"not an image", content_type="image/png")

        response = self.client.post(
            reverse("condition_report_create", args=[self.space.pk]),
            {"category": "other", "body": "See attached.", "image": bogus},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(ConditionReport.objects.exists())

    def test_oversized_photo_is_rejected(self):
        self.client.force_login(self.author)

        with mock.patch("spaces.forms.IMAGE_MAX_BYTES", 10):
            response = self.client.post(
                reverse("condition_report_create", args=[self.space.pk]),
                {"category": "other", "body": "Big photo.", "image": png_upload()},
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Keep the photo under 5 MB.")
        self.assertFalse(ConditionReport.objects.exists())

    def test_deleting_thread_removes_photo_from_storage(self):
        self.client.force_login(self.author)
        self.client.post(
            reverse("condition_report_create", args=[self.space.pk]),
            {"category": "other", "body": "Broken lamp.", "image": png_upload()},
        )
        report = ConditionReport.objects.get()
        storage, name = report.image.storage, report.image.name
        self.assertTrue(storage.exists(name))

        self.client.post(self.delete_url(report))

        self.assertFalse(storage.exists(name))
