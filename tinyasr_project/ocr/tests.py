import os
import shutil
import tempfile
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from . import engine
from .models import OcrDocument
from .templatetags.ocr_extras import conf_fa, ocr_line_html


class EngineHelperTests(SimpleTestCase):
    def test_normalize_pages_spec_translates_persian_digits_and_separators(self):
        self.assertEqual(engine.normalize_pages_spec(" ۱ - ۳ ، ۵ "), "1-3,5")
        self.assertEqual(engine.normalize_pages_spec("٢–٤"), "2-4")
        self.assertEqual(engine.normalize_pages_spec(""), "")

    def test_detect_kind(self):
        self.assertEqual(engine.detect_kind("scan.PDF"), "pdf")
        self.assertEqual(engine.detect_kind("photo.jpeg"), "image")
        self.assertEqual(engine.detect_kind("a/b/scan.tiff"), "image")
        with self.assertRaisesMessage(engine.OcrError, "فرمت فایل پشتیبانی نمی‌شود"):
            engine.detect_kind("song.mp3")

    def test_parse_pages(self):
        self.assertEqual(engine.parse_pages("", 4), [0, 1, 2, 3])
        if engine.package_available():
            self.assertEqual(engine.parse_pages("2-3", 4), [1, 2])
            self.assertEqual(engine.parse_pages("۴", 4), [3])
            with self.assertRaises(engine.OcrError):
                engine.parse_pages("9-10", 4)
        with override_settings(KHATKHAN_MAX_PAGES=1), self.assertRaises(engine.OcrError):
            engine.parse_pages("", 4)

    def test_line_record_and_page_text(self):
        if not engine.package_available():
            self.skipTest("khatkhan package not installed")

        from khatkhan.reader import Line

        line = Line(
            box=(1, 2, 30, 40),
            text="سلام دنیا",
            conf=0.91234,
            weakest_digit=None,
            unsure=[(0, 4)],
        )
        rec = engine._line_record(line, as_printed=False)
        self.assertEqual(rec["text"], "⟦سلام⟧ دنیا")
        self.assertEqual(rec["plain"], "سلام دنیا")
        self.assertEqual(rec["conf"], 0.9123)
        self.assertTrue(rec["sure"])
        self.assertEqual(rec["box"], [1.0, 2.0, 30.0, 40.0])

        # A doubtful line with a ک/گ edition proposal, shown as printed + proposal.
        line2 = Line(
            box=(1, 2, 30, 40),
            text="كتاب من",
            conf=0.72,
            weakest_digit=None,
            unsure=[],
            edition="کتاب من",
            proposed=[(0, 4)],
        )
        rec2 = engine._line_record(line2, as_printed=True)
        self.assertEqual(rec2["text"], "كتاب من")
        self.assertFalse(rec2["sure"])
        self.assertIn("«کتاب»", rec2["proposed"])
        rec3 = engine._line_record(line2, as_printed=False)
        self.assertEqual(rec3["text"], "کتاب من")
        self.assertFalse(rec3["sure"])
        self.assertEqual(rec3["proposed"], "")

        text = engine._build_page_text(
            [
                {"sure": True, "text": "خط اول"},
                {"sure": False, "text": "خط ⟦دوم⟧", "proposed": ""},
            ]
        )
        self.assertEqual(text, "خط اول\n? خط ⟦دوم⟧")

    def test_model_info_shape(self):
        info = engine.model_info()
        for key in ("available", "package_available", "missing", "nastaliq_available", "docx_available", "max_pages"):
            self.assertIn(key, info)
        self.assertIsInstance(info["missing"], list)


class TemplateFilterTests(SimpleTestCase):
    def test_ocr_line_html_marks_and_escapes(self):
        out = ocr_line_html("سلام ⟦<b>عدد</b>⟧ دنیا")
        self.assertIn("&lt;b&gt;عدد&lt;/b&gt;", out)
        self.assertNotIn("<b>", out)
        self.assertIn('<mark class="ocr-unsure"', out)
        self.assertTrue(out.startswith("سلام "))

    def test_conf_fa(self):
        self.assertEqual(conf_fa(0.975), "۹۸٪")
        self.assertEqual(conf_fa("bad"), "—")


class PageTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.client.force_login(get_user_model().objects.create_user("tester", password="secret"))

    def test_index_ok(self):
        resp = self.client.get(reverse("ocr:index"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "ocr-dropzone")
        self.assertContains(resp, 'name="csrf-token"')
        self.assertIn("csrftoken", resp.cookies)

    def test_history_ok(self):
        resp = self.client.get(reverse("ocr:history"))
        self.assertEqual(resp.status_code, 200)

    def test_api_health(self):
        resp = self.client.get(reverse("ocr:api_health"))
        data = resp.json()
        self.assertIn(resp.status_code, (200, 503))
        self.assertEqual(data["ok"], resp.status_code == 200)
        self.assertIn("available", data)

    def test_api_ocr_requires_file(self):
        resp = self.client.post(reverse("ocr:api_ocr"), {})
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(resp.json()["ok"])

    def test_api_ocr_rejects_empty_file(self):
        upload = SimpleUploadedFile("empty.png", b"", content_type="image/png")
        resp = self.client.post(reverse("ocr:api_ocr"), {"file": upload})
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(resp.json()["ok"])

    def test_api_ocr_rejects_unsupported_extension(self):
        upload = SimpleUploadedFile("song.mp3", b"ID3xxxx", content_type="audio/mpeg")
        resp = self.client.post(reverse("ocr:api_ocr"), {"file": upload})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("فرمت فایل", resp.json()["error"])
        self.assertEqual(OcrDocument.objects.count(), 0)

    def test_api_ocr_too_large(self):
        upload = SimpleUploadedFile("big.png", b"0" * 64, content_type="image/png")
        with override_settings(KHATKHAN_MAX_UPLOAD_BYTES=16):
            resp = self.client.post(reverse("ocr:api_ocr"), {"file": upload})
        self.assertEqual(resp.status_code, 413)
        self.assertFalse(resp.json()["ok"])

    def test_detail_and_delete(self):
        doc = OcrDocument.objects.create(
            original_name="scan.png",
            kind="image",
            status=OcrDocument.STATUS_ERROR,
            error="مدل نیست",
        )
        resp = self.client.get(reverse("ocr:detail", args=[doc.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "مدل نیست")
        resp = self.client.get(reverse("ocr:detail", args=[999999]))
        self.assertEqual(resp.status_code, 404)
        resp = self.client.delete(reverse("ocr:api_document", args=[doc.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(OcrDocument.objects.filter(pk=doc.pk).exists())

    def test_page_delete_redirects(self):
        doc = OcrDocument.objects.create(original_name="x.png", kind="image", status=OcrDocument.STATUS_ERROR)
        resp = self.client.post(reverse("ocr:delete", args=[doc.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(OcrDocument.objects.filter(pk=doc.pk).exists())


class MockedApiFlowTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.client.force_login(get_user_model().objects.create_user("tester", password="secret"))
        self.tmp = Path(tempfile.mkdtemp(prefix="ocr_test_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def _fake_result(self):
        pages = [
            {
                "page": 1,
                "width": 800,
                "height": 400,
                "line_count": 2,
                "unsure_lines": 1,
                "lines": [
                    {"text": "⟦سلام⟧ دنیا", "plain": "سلام دنیا", "sure": True, "conf": 0.98,
                     "nastaliq": False, "proposed": "", "box": [0, 0, 10, 10]},
                    {"text": "خط دوم", "plain": "خط دوم", "sure": False, "conf": 0.7,
                     "nastaliq": False, "proposed": "  → «...» —", "box": [0, 0, 10, 10]},
                ],
                "text": "⟦سلام⟧ دنیا\n? خط دوم\n  → «...» —",
            }
        ]
        return {
            "text": pages[0]["text"],
            "pages": pages,
            "page_count": 1,
            "processed_pages": 1,
            "processing_time": 0.42,
            "pages_spec": "",
        }

    def test_upload_success_txt_and_detail(self):
        info = engine.model_info()
        fake_info = dict(info, available=True, package_available=True, missing=[])
        upload = SimpleUploadedFile("sample.png", b"\x89PNG\r\n\x1a\nfake", content_type="image/png")
        with mock.patch.object(engine, "model_info", return_value=fake_info), \
                mock.patch.object(engine, "read_document", return_value=self._fake_result()) as read_mock, \
                override_settings(MEDIA_ROOT=self.tmp):
            resp = self.client.post(reverse("ocr:api_ocr"), {"file": upload, "as_printed": "1"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["lines_count"], 2)
        self.assertEqual(data["unsure_lines"], 1)
        self.assertEqual(data["unsure_words"], 1)
        self.assertEqual(data["kind"], "image")
        self.assertTrue(data["as_printed"])
        self.assertEqual(read_mock.call_args.kwargs["as_printed"], True)

        doc = OcrDocument.objects.get(pk=data["id"])
        self.assertEqual(doc.status, OcrDocument.STATUS_DONE)
        self.assertEqual(doc.processing_time, 0.42)
        self.assertEqual(doc.unsure_words, 1)

        txt = self.client.get(reverse("ocr:api_txt", args=[doc.pk]))
        self.assertEqual(txt.status_code, 200)
        self.assertIn("⟦سلام⟧", txt.content.decode("utf-8"))
        self.assertIn('attachment; filename="khatkhan-', txt["Content-Disposition"])

        detail = self.client.get(reverse("ocr:detail", args=[doc.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, '<mark class="ocr-unsure"', html=False)
        self.assertContains(detail, "ocr-proposed")

        api_doc = self.client.get(reverse("ocr:api_document", args=[doc.pk])).json()
        self.assertEqual(api_doc["pages"][0]["lines"][0]["plain"], "سلام دنیا")

        # cleanup uploaded file
        doc.delete_files()

    def test_upload_engine_error_returns_422(self):
        info = engine.model_info()
        fake_info = dict(info, available=True, package_available=True, missing=[])
        upload = SimpleUploadedFile("sample.png", b"\x89PNG\r\n\x1a\nfake", content_type="image/png")
        with mock.patch.object(engine, "model_info", return_value=fake_info), \
                mock.patch.object(engine, "read_document", side_effect=engine.OcrError("صفحهٔ 1 باز نشد")), \
                override_settings(MEDIA_ROOT=self.tmp):
            resp = self.client.post(reverse("ocr:api_ocr"), {"file": upload})
        self.assertEqual(resp.status_code, 422)
        data = resp.json()
        self.assertFalse(data["ok"])
        self.assertIn("باز نشد", data["error"])
        doc = OcrDocument.objects.get(pk=data["id"])
        self.assertEqual(doc.status, OcrDocument.STATUS_ERROR)
        self.assertIn("باز نشد", doc.error)
        doc.delete_files()


class KhatkhanIntegrationTests(TestCase):
    """Run when a real sample image/PDF is given via KHATKHAN_TEST_SAMPLE."""

    def test_ocr_sample(self):
        sample = os.environ.get("KHATKHAN_TEST_SAMPLE", "")
        if not sample or not Path(sample).is_file():
            self.skipTest("KHATKHAN_TEST_SAMPLE not set")
        info = engine.model_info()
        if not info["available"]:
            self.skipTest("Khatkhan model or package not installed")
        client = Client()
        client.force_login(get_user_model().objects.create_user("tester", password="secret"))
        with open(sample, "rb") as fh:
            upload = SimpleUploadedFile(Path(sample).name, fh.read())
            resp = client.post(reverse("ocr:api_ocr"), {"file": upload})
        self.assertEqual(resp.status_code, 200, resp.content[:300])
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertGreater(data["lines_count"], 0)
        doc = OcrDocument.objects.get(pk=data["id"])
        self.assertEqual(doc.status, OcrDocument.STATUS_DONE)
        if engine.docx_available():
            rr = client.get(reverse("ocr:api_docx", args=[doc.pk]))
            self.assertEqual(rr.status_code, 200)
            body = b"".join(rr.streaming_content) if hasattr(rr, "streaming_content") else rr.content
            self.assertTrue(body.startswith(b"PK"))
            rr.close()
        doc.refresh_from_db()
        doc.delete_files()
        doc.delete()
