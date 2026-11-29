"""sample_generator.py örnek sözleşme PDF'leri ve demo JSON önbellekleri testleri."""

from __future__ import annotations

import io

from pypdf import PdfReader

from sample_generator import (
    generate_all_samples,
    load_demo_cache,
    load_sample_pdf_bytes,
)
from schemas import RiskLevel, UserRole


def test_generate_all_samples_creates_valid_turkish_pdfs_and_caches() -> None:
    paths = generate_all_samples(force=False)

    for key in ("kira_pdf", "freelance_pdf", "kira_cache", "freelance_cache"):
        assert paths[key].exists(), f"{key} dosyası eksik!"
        assert paths[key].stat().st_size > 0

    for sample_key, expected_role in (("kira", UserRole.TENANT), ("freelance", UserRole.FREELANCER)):
        pdf_bytes, filename, default_role = load_sample_pdf_bytes(sample_key)
        assert pdf_bytes.startswith(b"%PDF-")
        assert filename.endswith(".pdf")
        assert default_role == expected_role

        reader = PdfReader(io.BytesIO(pdf_bytes))
        assert len(reader.pages) == 2
        extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
        # Türkçe karakterlerin bozulmadan PDF'e gömüldüğünü doğrula
        for ch in ("ğ", "ü", "ş", "ı", "ö", "ç", "İ"):
            assert ch in extracted, f"'{ch}' karakteri {filename} içinde bulunamadı!"

        demo_result = load_demo_cache(sample_key)
        assert 0 <= demo_result.safety_score <= 100
        assert demo_result.high_risk_count >= 4
        assert demo_result.medium_risk_count >= 2
        assert demo_result.low_risk_count >= 1
        assert demo_result.clauses[0].risk_level == RiskLevel.HIGH
