"""schemas.py Pydantic v2 veri modelleri ve doğrulama kuralları birim testleri."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from schemas import (
    CATEGORIZED_ROLES,
    CUSTOM_ROLE_OPTION,
    ContractAnalysisResult,
    RiskClause,
    RiskLevel,
    UserRole,
    map_role_to_display_option,
)


def _make_clause(level: RiskLevel, title: str) -> RiskClause:
    return RiskClause(
        clause_title=title,
        page_or_section="Sayfa 1",
        risk_level=level,
        exact_quote="Örnek sözleşme maddesi birebir alıntı metni.",
        risk_explanation="Bu maddenin kullanıcı açısından oluşturduğu risk açıklaması.",
        suggested_revision="Kullanıcıyı koruyan dengeli ve güvenli revize önerisi.",
    )


def test_clauses_sorted_by_severity_and_counters_match() -> None:
    result = ContractAnalysisResult(
        document_type="Konut Kira Sözleşmesi",
        analyzed_role=UserRole.TENANT.value,
        safety_score=35,
        executive_summary=(
            "Birinci özet cümlesi buradadır. İkinci özet cümlesi riskleri özetler. "
            "Üçüncü özet cümlesi imza öncesi revize önerir."
        ),
        clauses=[
            _make_clause(RiskLevel.LOW, "Madde 1 — Standart"),
            _make_clause(RiskLevel.HIGH, "Madde 2 — Kritik Ceza"),
            _make_clause(RiskLevel.MEDIUM, "Madde 3 — Belirsiz Süre"),
            _make_clause(RiskLevel.HIGH, "Madde 4 — Tek Taraflı Fesih"),
        ],
        revision_email_text="Sayın ilgili, sözleşmedeki maddelerin revizesini rica ederim.",
        revision_whatsapp_text="Merhaba, sözleşmedeki birkaç maddeyi birlikte revize edebilir miyiz?",
    )

    assert [c.risk_level for c in result.clauses] == [
        RiskLevel.HIGH,
        RiskLevel.HIGH,
        RiskLevel.MEDIUM,
        RiskLevel.LOW,
    ]
    assert result.high_risk_count == 2
    assert result.medium_risk_count == 1
    assert result.low_risk_count == 1
    assert result.total_clause_count == 4
    assert result.score_color_hex == "#DC2626"


@pytest.mark.parametrize("bad_score", [-1, 101])
def test_safety_score_bounds_enforced(bad_score: int) -> None:
    with pytest.raises(ValidationError):
        ContractAnalysisResult(
            document_type="Hizmet Sözleşmesi",
            analyzed_role=UserRole.FREELANCER.value,
            safety_score=bad_score,
            executive_summary="Geçerli uzunlukta örnek yönetici özeti metni burada yer alır.",
            clauses=[_make_clause(RiskLevel.HIGH, "Madde 1")],
            revision_email_text="Sayın ilgili, revize talebimi bilginize sunarım.",
            revision_whatsapp_text="Merhaba, sözleşme maddeleri için revize rica ediyorum.",
        )


def test_blank_quote_rejected() -> None:
    with pytest.raises(ValidationError):
        RiskClause(
            clause_title="Madde 1",
            risk_level=RiskLevel.HIGH,
            exact_quote="     ",
            risk_explanation="Geçerli risk açıklaması metni.",
            suggested_revision="Geçerli önerilen revize metni.",
        )


@pytest.mark.parametrize("bad_level", ["CRITICAL", "YUKSEK", "UNKNOWN", ""])
def test_invalid_risk_level_rejected(bad_level: str) -> None:
    with pytest.raises(ValidationError):
        RiskClause(
            clause_title="Madde 1",
            risk_level=bad_level,  # type: ignore[arg-type]
            exact_quote="Geçerli birebir sözleşme alıntısı.",
            risk_explanation="Geçerli risk açıklaması metni.",
            suggested_revision="Geçerli önerilen revize metni.",
        )


def test_categorized_roles_structure_and_legacy_mapping() -> None:
    assert len(CATEGORIZED_ROLES) == 17
    assert CATEGORIZED_ROLES[0] == "Gayrimenkul & Kira — Kiracı"
    assert CATEGORIZED_ROLES[-1] == CUSTOM_ROLE_OPTION
    assert map_role_to_display_option(UserRole.TENANT) == "Gayrimenkul & Kira — Kiracı"
    assert map_role_to_display_option(UserRole.FREELANCER) == "Ticaret & Hizmet — Freelancer / Hizmet Veren"


@pytest.mark.parametrize(
    "role_label",
    [
        "Finans & Borç — Kefil",
        "Menajerlik & Medya — Sanatçı / İçerik Üreticisi / Sporcu",
        "İş Hukuku — Çalışan / Personel",
        "Yazılım Lisans Alan",
        "Araç Kiralayan",
    ],
)
def test_schema_accepts_categorized_and_custom_roles(role_label: str) -> None:
    result = ContractAnalysisResult(
        document_type="Özel Sözleşme",
        analyzed_role=role_label,
        safety_score=60,
        executive_summary="Sözleşme genel olarak orta risklidir. Kritik maddeler işaretlendi. Revize önerildi.",
        clauses=[_make_clause(RiskLevel.MEDIUM, "Madde 1 — Genel Koşul")],
        revision_email_text="Sayın ilgili, sözleşmedeki maddelerin revizesini rica ederim.",
        revision_whatsapp_text="Merhaba, sözleşmedeki birkaç maddeyi birlikte revize edebilir miyiz?",
    )
    assert result.analyzed_role == role_label


