"""pdf_exporter.py Türkçe Unicode PDF rapor üretimi birim testleri."""

from __future__ import annotations

import io

from pypdf import PdfReader

from pdf_exporter import (
    BUNDLED_REGULAR_FONT,
    DISCLAIMER_TEXT,
    generate_analysis_pdf,
    resolve_unicode_fonts,
    sanitize_pdf_text,
)
from sample_generator import build_freelance_demo_result, build_rental_demo_result


def test_bundled_dejavu_font_exists_and_is_preferred() -> None:
    assert BUNDLED_REGULAR_FONT.exists()
    reg_font, _ = resolve_unicode_fonts()
    assert reg_font == BUNDLED_REGULAR_FONT


def test_sanitize_pdf_text_replaces_emojis_cleanly() -> None:
    cleaned = sanitize_pdf_text("🔴 Yüksek Risk — 🟡 Dikkat — 🚩 Kırmızı Bayrak")
    assert "[YÜKSEK RİSK]" in cleaned
    assert "[DİKKAT]" in cleaned
    assert "🔴" not in cleaned
    assert "🚩" not in cleaned


def test_generate_analysis_pdf_preserves_turkish_characters_and_disclaimer() -> None:
    result = build_rental_demo_result()
    pdf_bytes = generate_analysis_pdf(
        result,
        document_name="örnek_kira_sözleşmesi_ĞÜŞİÖÇ.pdf",
        model_used="gemini-3.5-flash-lite",
        was_truncated=True,
        original_page_count=18,
    )

    assert pdf_bytes.startswith(b"%PDF-")
    reader = PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 1

    full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    for ch in ("ğ", "Ğ", "ü", "Ü", "ş", "Ş", "ı", "İ", "ö", "Ö", "ç", "Ç"):
        assert ch in full_text, f"Türkçe karakter '{ch}' PDF çıktısında eksik!"

    assert f"{result.safety_score} / 100" in full_text
    assert "resmi hukuki danışmanlık yerine geçmez" in full_text
    assert "18 sayfa" in full_text
    assert DISCLAIMER_TEXT.split(";")[0] in full_text


def test_generate_freelance_pdf_succeeds() -> None:
    result = build_freelance_demo_result()
    pdf_bytes = generate_analysis_pdf(result, document_name="freelance.pdf")
    assert pdf_bytes.startswith(b"%PDF-")
    reader = PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 2
