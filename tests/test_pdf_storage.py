"""Tests for PDF storage filename parsing."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from hr_breaker.services.pdf_storage import PDFStorage


class TestListAllWithLanguageSuffix:
    def _make_pdf(self, tmp_path: Path, name: str) -> Path:
        p = tmp_path / name
        p.write_bytes(b"%PDF-fake")
        return p

    def test_parse_filename_with_lang_suffix(self, tmp_path):
        """john_doe_acme_engineer_en.pdf should parse correctly."""
        self._make_pdf(tmp_path, "john_doe_acme_engineer_en.pdf")
        with patch("hr_breaker.services.pdf_storage.get_settings") as m:
            m.return_value = MagicMock(output_dir=tmp_path)
            storage = PDFStorage()
            records = storage.list_all()
        assert len(records) == 1
        r = records[0]
        assert r.first_name == "John"
        assert r.last_name == "Doe"
        assert "Acme" in r.company
        assert "Engineer" in r.job_title
        # Lang code should NOT be the entire job_title
        assert r.job_title != "En"

    def test_parse_filename_with_ru_suffix(self, tmp_path):
        """john_doe_acme_engineer_ru.pdf should parse the same metadata."""
        self._make_pdf(tmp_path, "john_doe_acme_engineer_ru.pdf")
        with patch("hr_breaker.services.pdf_storage.get_settings") as m:
            m.return_value = MagicMock(output_dir=tmp_path)
            storage = PDFStorage()
            records = storage.list_all()
        assert len(records) == 1
        r = records[0]
        assert r.first_name == "John"
        assert r.last_name == "Doe"
        assert "Engineer" in r.job_title

    def test_parse_old_filename_without_lang_suffix(self, tmp_path):
        """Backward compat: john_doe_acme_engineer.pdf (no lang) still works."""
        self._make_pdf(tmp_path, "john_doe_acme_engineer.pdf")
        with patch("hr_breaker.services.pdf_storage.get_settings") as m:
            m.return_value = MagicMock(output_dir=tmp_path)
            storage = PDFStorage()
            records = storage.list_all()
        assert len(records) == 1
        r = records[0]
        assert r.first_name == "John"
        assert r.last_name == "Doe"


def test_run_ids_distinguish_same_minute(tmp_path):
    from hr_breaker.services.pdf_storage import generate_run_id

    with patch("hr_breaker.services.pdf_storage.datetime") as clock:
        clock.now.return_value.strftime.return_value = "0312_1423"
        ids = [generate_run_id(), generate_run_id(), "0312_1423"]
    with patch("hr_breaker.services.pdf_storage.get_settings") as settings:
        settings.return_value.output_dir = tmp_path
        storage = PDFStorage()
    assert len(set(ids)) == 3
    for run_id in ids:
        storage.generate_path(None, None, "Example", "Role", run_id=run_id).touch()
    assert {pdf.run_id for pdf in storage.list_all()} == set(ids)
