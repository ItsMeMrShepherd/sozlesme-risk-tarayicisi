"""app.py önizleme, güvenli dosya adı ve uçtan uca demo akışı duman testleri."""

from __future__ import annotations

import app as app_module
from analyzer import compute_analysis_cache_key, DEFAULT_MODEL
from pdf_exporter import generate_analysis_pdf
from sample_generator import load_demo_cache, load_sample_pdf_bytes


def test_render_pdf_pages_to_png_returns_valid_png_per_page() -> None:
    pdf_bytes, _, _ = load_sample_pdf_bytes("kira")
    pages, total_pages = app_module.render_pdf_pages_to_png.__wrapped__(pdf_bytes)

    assert total_pages == 2
    assert len(pages) == 2
    for img_bytes in pages:
        assert img_bytes.startswith(b"\x89PNG\r\n\x1a\n")
        assert len(img_bytes) > 5_000


def test_end_to_end_demo_flow_generates_cached_key_and_pdf_report() -> None:
    for sample_key in ("kira", "freelance"):
        pdf_bytes, filename, role = load_sample_pdf_bytes(sample_key)
        cache_key = compute_analysis_cache_key(pdf_bytes, role, DEFAULT_MODEL)
        assert len(cache_key) == 64

        result = load_demo_cache(sample_key)
        report_pdf = generate_analysis_pdf(result, document_name=filename)
        assert report_pdf.startswith(b"%PDF-")
        assert len(report_pdf) > 10_000


def test_safe_filename_stem_preserves_turkish_and_strips_unsafe_chars() -> None:
    stem = app_module._safe_filename_stem("../örnek kira/sözleşmesi (2026)!.pdf")
    assert "/" not in stem
    assert ".." not in stem
    assert "sözleşmesi" in stem


def test_escape_ui_text_neutralizes_xss_script_and_closing_div() -> None:
    malicious_quote = (
        'Madde 8: Kiracı <script>alert(\'xss\')</script> '
        '</div><img src="x" onerror="alert(1)"> şartını kabul eder.'
    )
    escaped = app_module.escape_ui_text(malicious_quote)

    assert "<script>" not in escaped
    assert "</script>" not in escaped
    assert "</div>" not in escaped
    assert "<img" not in escaped
    assert "&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;" in escaped
    assert "&lt;/div&gt;&lt;img src=&quot;x&quot; onerror=&quot;alert(1)&quot;&gt;" in escaped
    assert app_module.escape_ui_text(None) == ""
    assert app_module.escape_ui_text("") == ""
    assert app_module.escape_ui_text(0) == "0"


def test_rendered_ui_html_blocks_escape_malicious_ai_and_user_inputs(monkeypatch) -> None:
    from contextlib import nullcontext
    from schemas import AnalysisMetadata, ContractAnalysisResult, RiskClause, RiskLevel

    captured_html: list[str] = []

    monkeypatch.setattr(
        app_module.st,
        "markdown",
        lambda body, **kwargs: captured_html.append(str(body)),
    )
    monkeypatch.setattr(app_module.st, "expander", lambda label, **kwargs: nullcontext())
    monkeypatch.setattr(app_module.st, "warning", lambda *args, **kwargs: None)

    xss_payload = "<script>alert('xss')</script></div><img src=\"x\" onerror=\"alert(1)\">"
    clause = RiskClause(
        clause_title=f"Tuzak Başlık {xss_payload}",
        risk_level=RiskLevel.HIGH,
        exact_quote=f"Alıntı {xss_payload}",
        risk_explanation=f"Açıklama {xss_payload}",
        suggested_revision=f"Öneri {xss_payload}",
        page_or_section=f"Madde 4 {xss_payload}",
    )
    result = ContractAnalysisResult(
        document_type=f"Sözleşme {xss_payload}",
        analyzed_role=f"Özel Rol {xss_payload}",
        safety_score=25,
        executive_summary=f"Özet {xss_payload}",
        clauses=[clause],
        high_risk_count=1,
        medium_risk_count=0,
        low_risk_count=0,
        revision_email_text="Sayın yetkili, sözleşme maddelerinin revizesini talep ederim.",
        revision_whatsapp_text="Merhaba, sözleşmedeki riskli maddeler için revize önerim var.",
    )
    metadata = AnalysisMetadata(
        filename=f"sozlesme_{xss_payload}.pdf",
        model_used="gemini-3.5-flash-lite",
        cache_key="a" * 64,
    )

    monkeypatch.setitem(app_module.st.session_state, "selected_role", f"Özel Rol {xss_payload}")
    monkeypatch.setattr(app_module.st, "error", lambda *args, **kwargs: None)

    app_module._render_hero_header(result, metadata)
    app_module._render_document_preview(b"not-a-valid-image", "image/png", metadata.filename, metadata=metadata)
    app_module._render_summary_card(result, metadata)
    app_module._render_risk_clause_card(clause, index=1, expanded_default=True)

    joined = "\n".join(captured_html)
    assert "<script>" not in joined
    assert "<img " not in joined
    assert "&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;" in joined
    assert "&lt;/div&gt;&lt;img src=&quot;x&quot; onerror=&quot;alert(1)&quot;&gt;" in joined
    assert "sozlesme_&lt;script&gt;" in joined


def test_format_safe_ui_error_never_leaks_api_key() -> None:
    from analyzer import ContractAnalysisError, REDACTED_API_KEY_TOKEN

    secret_key = "AIzaSyUiTestSecretKey000011112222"

    err_known = ContractAnalysisError(
        f"Bağlantı hatası: https://generativelanguage.googleapis.com/?key={secret_key}"
    )
    msg_known = app_module.format_safe_ui_error(err_known, api_key=secret_key)
    assert secret_key not in msg_known
    assert "AIza" not in msg_known
    assert "key=" not in msg_known
    assert REDACTED_API_KEY_TOKEN in msg_known

    err_unknown = ConnectionError(f"DNS lookup failed for key={secret_key}")
    msg_unknown = app_module.format_safe_ui_error(err_unknown, api_key=secret_key)
    assert secret_key not in msg_unknown
    assert "AIza" not in msg_unknown
    assert "key=" not in msg_unknown
    assert REDACTED_API_KEY_TOKEN in msg_unknown


def test_privacy_shield_shows_ephemeral_notice_for_image_fallback(monkeypatch) -> None:
    from schemas import AnalysisMetadata

    captured: list[str] = []
    monkeypatch.setattr(app_module.st, "markdown", lambda body, **kwargs: captured.append(str(body)))

    meta = AnalysisMetadata(
        filename="taranmis_sozlesme.png",
        model_used="gemini-3.5-flash-lite",
        cache_key="b" * 64,
        masking_mode="image_fallback",
        was_sanitized=False,
    )
    app_module._render_privacy_shield(meta)

    joined = "\n".join(captured)
    assert "Görsel Belge Modu:" in joined
    assert "yerel metin" in joined and "sansürü uygulanamaz" in joined
    assert "diske önbelleklenmeden yalnızca mevcut oturumunuzda işlendi" in joined


