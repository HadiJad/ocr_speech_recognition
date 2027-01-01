import os
from pathlib import Path

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from . import catalog
from .engine import build_srt, words_to_text


class TextHelpersTests(SimpleTestCase):
    def test_words_to_text_spacing_and_join(self):
        words = [
            {"text": "Hello,", "start": 0.0, "end": 0.5},
            {"text": "world", "start": 0.5, "end": 1.0},
            {"text": "!", "start": 1.0, "end": 1.1, "join": True},
        ]
        self.assertEqual(words_to_text(words), "Hello, world!")
        self.assertEqual(words_to_text([]), "")

    def test_words_to_text_preserves_newlines(self):
        words = [
            {"text": "First", "start": 0.0, "end": 0.4},
            {"text": "line.", "start": 0.4, "end": 0.8},
            {"text": "\n\n", "start": 0.8, "end": 0.8, "join": True},
            {"text": "Second", "start": 1.0, "end": 1.4},
        ]
        self.assertEqual(words_to_text(words), "First line.\n\n Second")

    def test_build_srt_basic(self):
        words = [
            {"text": "سلام", "start": 0.1, "end": 0.6},
            {"text": "دنیا", "start": 0.6, "end": 1.0},
            {"text": "خداحافظ", "start": 3.5, "end": 4.2},
        ]
        srt = build_srt(words)
        self.assertIn("1\n00:00:00,100 --> 00:00:01,000\nسلام دنیا", srt)
        self.assertIn("2\n00:00:03,500 --> 00:00:04,200\nخداحافظ", srt)

    def test_build_srt_empty(self):
        self.assertEqual(build_srt([]), "")


class CatalogTests(SimpleTestCase):
    def test_catalog_loaded(self):
        self.assertGreaterEqual(len(catalog.MODELS), 30)
        self.assertIn("fa", catalog.MODELS_BY_ID)
        self.assertIn("en-fa", catalog.MODELS_BY_ID)
        self.assertEqual(catalog.MODELS_BY_ID["fa"]["langs"], ["fa"])

    def test_language_labels_and_rtl(self):
        self.assertEqual(catalog.language_label("fa"), "فارسی")
        self.assertEqual(catalog.language_label("en"), "انگلیسی")
        self.assertTrue(catalog.is_rtl("fa"))
        self.assertTrue(catalog.is_rtl("ar-EG"))
        self.assertFalse(catalog.is_rtl("en"))
        self.assertIn("فارسی", catalog.model_title(catalog.MODELS_BY_ID["en-fa"]))

    def test_catalog_json_is_valid_for_downloads(self):
        for model in catalog.MODELS:
            self.assertIn("id", model)
            self.assertIn("langs", model)
            self.assertTrue(model["langs"])
            self.assertNotIn("/", model["id"])


class AuthAndUiTests(TestCase):
    def test_default_admin_migration(self):
        User = get_user_model()
        admin = User.objects.filter(username="admin").first()
        self.assertIsNotNone(admin)
        self.assertTrue(admin.is_superuser)
        self.assertIsNotNone(authenticate(username="admin", password="admin123"))

    def test_anonymous_redirected_to_login(self):
        client = Client()
        for name in ("asr:index", "asr:history", "asr:settings", "asr:models", "ocr:index"):
            resp = client.get(reverse(name))
            self.assertEqual(resp.status_code, 302, name)
            self.assertIn("/login/", resp["Location"])

    def test_anonymous_api_gets_401_json(self):
        client = Client()
        resp = client.get(reverse("asr:api_models"))
        self.assertEqual(resp.status_code, 401)
        self.assertFalse(resp.json()["ok"])
        self.assertTrue(resp.json()["login_required"])

    def test_login_logout_flow(self):
        client = Client()
        resp = client.get(reverse("asr:login"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "login-form")
        resp = client.post(reverse("asr:login"), {"username": "admin", "password": "wrong"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "نام کاربری یا رمز عبور اشتباه است")
        resp = client.post(reverse("asr:login"), {"username": "admin", "password": "admin123"})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(client.get(reverse("asr:index")).status_code, 200)
        resp = client.post(reverse("asr:logout"))
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(client.get(reverse("asr:index")).status_code, 302)

    def test_set_language_cookie_and_direction(self):
        client = Client()
        client.force_login(get_user_model().objects.create_user("u1", password="p"))
        resp = client.post(reverse("asr:set_language"), {"language": "en", "next": "/"})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.cookies[settings.LANGUAGE_COOKIE_NAME].value, "en")
        page = client.get(reverse("asr:index"))
        self.assertContains(page, 'dir="ltr"')
        self.assertContains(page, "Speech transcription")
        self.assertContains(page, "theme-toggle")
        self.assertContains(page, "lang-menu")
        resp = client.post(reverse("asr:set_language"), {"language": "de", "next": "/"})
        self.assertEqual(resp.cookies[settings.LANGUAGE_COOKIE_NAME].value, "de")
        self.assertContains(client.get(reverse("asr:index")), "Sprachtranskription")
        resp = client.post(reverse("asr:set_language"), {"language": "ru", "next": "/"})
        self.assertEqual(resp.cookies[settings.LANGUAGE_COOKIE_NAME].value, "ru")
        self.assertContains(client.get(reverse("asr:index")), "Распознавание речи")


class PageTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = get_user_model().objects.create_user("tester", password="secret")
        self.client.force_login(self.user)

    def test_index_ok(self):
        resp = self.client.get(reverse("asr:index"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "TinyASR")
        self.assertIn("csrftoken", resp.cookies)

    def test_history_ok(self):
        resp = self.client.get(reverse("asr:history"))
        self.assertEqual(resp.status_code, 200)

    def test_models_page_ok(self):
        resp = self.client.get(reverse("asr:models"))
        self.assertEqual(resp.status_code, 200)

    def test_api_models_ok(self):
        resp = self.client.get(reverse("asr:api_models"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertIsInstance(data["models"], list)
        self.assertIsInstance(data["languages"], list)

    def test_settings_page_ok(self):
        resp = self.client.get(reverse("asr:settings"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "js-download")
        self.assertContains(resp, "language-search")

    def test_api_models_ok_after_login(self):
        resp = self.client.post(reverse("asr:api_transcribe"), {})
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(resp.json()["ok"])

    def test_api_unknown_model_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        audio = SimpleUploadedFile("a.wav", b"RIFF0000WAVE", content_type="audio/wav")
        resp = self.client.post(
            reverse("asr:api_transcribe"),
            {"audio": audio, "model": "does-not-exist", "language": "fa"},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(resp.json()["ok"])


class NativeIntegrationTests(SimpleTestCase):
    """Optional integration test: set TINYASR_TEST_SAMPLE to a speech audio file to run it."""

    def test_transcribe_sample(self):
        sample = os.environ.get("TINYASR_TEST_SAMPLE", "")
        if not sample or not Path(sample).is_file():
            self.skipTest("TINYASR_TEST_SAMPLE not set")
        lib = Path(settings.TINYASR_LIB)
        if not lib.is_file():
            self.skipTest("native library not built")
        from .engine import get_engine

        engine = get_engine()
        installed = catalog.installed_languages()
        if not installed:
            self.skipTest("no models installed")
        lang, model_id = installed[0]
        result = engine.transcribe(sample, model_id, lang, beam=4)
        self.assertIn("text", result)
        self.assertGreater(result["duration"], 0)
        self.assertIsInstance(result["words"], list)
