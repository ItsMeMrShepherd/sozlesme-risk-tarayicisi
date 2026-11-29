"""Pydantic v2 veri modelleri, enum tanımları ve doğrulama kuralları.

© 2026 Ahmet Enes Kıral — Kırmızı Bayrak AI Sözleşme & Evrak Risk Tarayıcısı

Bu modül yalnızca veri sözleşmelerini (schema) içerir; dış API çağrısı veya
arayüz kodu barındırmaz.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class UserRole(str, Enum):
    """Temel taraf rolleri (geriye dönük uyumluluk ve demo eşleştirmeleri için)."""

    TENANT = "Kiracı"
    LANDLORD = "Ev Sahibi"
    FREELANCER = "Freelancer / Hizmet Veren"
    CLIENT = "Hizmet Alan"
    CONSUMER = "Genel Tüketici"


CUSTOM_ROLE_OPTION: str = "Özel Rol — Kendi Rolümü Yazmak İstiyorum..."

CATEGORIZED_ROLES: tuple[str, ...] = (
    # Gayrimenkul & Kira
    "Gayrimenkul & Kira — Kiracı",
    "Gayrimenkul & Kira — Ev / Mülk Sahibi",
    "Gayrimenkul & Kira — Taşınmaz Alıcısı / Satıcısı",
    # Finans, Borç & Ortaklık
    "Finans & Borç — Alacaklı (Borç / Kredi Veren)",
    "Finans & Borç — Borçlu (Borç / Kredi Alan)",
    "Finans & Borç — Kefil",
    "Finans & Borç — Yatırımcı / Şirket Ortağı",
    # Medya, Sanat & Menajerlik
    "Menajerlik & Medya — Sanatçı / İçerik Üreticisi / Sporcu",
    "Menajerlik & Medya — Menajer / Ajans / Yapımcı",
    # Ticaret, Hizmet & Freelance
    "Ticaret & Hizmet — Freelancer / Hizmet Veren",
    "Ticaret & Hizmet — Hizmet Alan / Müşteri",
    "Ticaret & Hizmet — Tedarikçi / Satıcı",
    "Ticaret & Hizmet — Bayi / Distribütör / Franchise Alan",
    # İş & Çalışma Hayatı
    "İş Hukuku — Çalışan / Personel",
    "İş Hukuku — İşveren / Şirket",
    # Genel & Özel
    "Genel — Tüketici (Abonelik / Üyelik / Satın Alma)",
    CUSTOM_ROLE_OPTION,
)

LEGACY_ROLE_TO_CATEGORIZED: dict[str, str] = {
    UserRole.TENANT.value: "Gayrimenkul & Kira — Kiracı",
    UserRole.LANDLORD.value: "Gayrimenkul & Kira — Ev / Mülk Sahibi",
    UserRole.FREELANCER.value: "Ticaret & Hizmet — Freelancer / Hizmet Veren",
    UserRole.CLIENT.value: "Ticaret & Hizmet — Hizmet Alan / Müşteri",
    UserRole.CONSUMER.value: "Genel — Tüketici (Abonelik / Üyelik / Satın Alma)",
}


def map_role_to_display_option(role: UserRole | str) -> str:
    """Eski UserRole enum değerlerini kategorili rol seçici etiketine eşler."""
    raw = role.value if isinstance(role, UserRole) else str(role).strip()
    if raw in CATEGORIZED_ROLES:
        return raw
    if raw in LEGACY_ROLE_TO_CATEGORIZED:
        return LEGACY_ROLE_TO_CATEGORIZED[raw]
    return CUSTOM_ROLE_OPTION


def normalize_role_text(role: UserRole | str) -> str:
    """Kategorili veya özel rol metnini boşluksuz temiz dize olarak döndürür."""
    raw = role.value if isinstance(role, UserRole) else str(role)
    cleaned = " ".join(raw.strip().split())
    return cleaned or "Genel — Tüketici (Abonelik / Üyelik / Satın Alma)"


class RiskLevel(str, Enum):
    """Tespit edilen sözleşme maddelerinin risk derecesi."""

    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


RISK_PRIORITY: dict[RiskLevel, int] = {
    RiskLevel.HIGH: 0,
    RiskLevel.MEDIUM: 1,
    RiskLevel.LOW: 2,
}

RISK_METADATA: dict[RiskLevel, dict[str, str]] = {
    RiskLevel.HIGH: {
        "label_tr": "Yüksek Risk",
        "emoji": "🔴",
        "pdf_tag": "[YÜKSEK RİSK]",
        "color_hex": "#DC2626",
        "bg_rgba": "rgba(220, 38, 38, 0.12)",
    },
    RiskLevel.MEDIUM: {
        "label_tr": "Dikkat Edilmeli",
        "emoji": "🟡",
        "pdf_tag": "[DİKKAT EDİLMELİ]",
        "color_hex": "#D97706",
        "bg_rgba": "rgba(217, 119, 6, 0.12)",
    },
    RiskLevel.LOW: {
        "label_tr": "Standart / Güvenli",
        "emoji": "🟢",
        "pdf_tag": "[STANDART / GÜVENLİ]",
        "color_hex": "#16A34A",
        "bg_rgba": "rgba(22, 163, 74, 0.12)",
    },
}


class RiskClause(BaseModel):
    """Sözleşmeden çıkarılan tek bir maddeye ait risk değerlendirmesi."""

    model_config = ConfigDict(str_strip_whitespace=True)

    clause_title: str = Field(
        ...,
        min_length=2,
        description="İlgili sözleşme maddesinin başlığı ve varsa madde numarası (ör. 'Madde 5 — Cezai Şart').",
    )
    page_or_section: Optional[str] = Field(
        default=None,
        description="Maddenin belgedeki konumu (ör. 'Sayfa 2, Madde 7').",
    )
    risk_level: RiskLevel = Field(
        ...,
        description="Maddenin risk seviyesi: HIGH (Kırmızı), MEDIUM (Sarı) veya LOW (Yeşil).",
    )
    exact_quote: str = Field(
        ...,
        min_length=5,
        description="Belgede geçen ilgili ifadenin değiştirilmeden birebir alıntısı.",
    )
    risk_explanation: str = Field(
        ...,
        min_length=10,
        description="Hukuki jargondan arındırılmış, kullanıcının rolü açısından sade ve net risk açıklaması.",
    )
    suggested_revision: str = Field(
        ...,
        min_length=5,
        description="Kullanıcıyı koruyan, dengeli ve profesyonel önerilen revize madde metni.",
    )

    @field_validator("clause_title", "exact_quote", "risk_explanation", "suggested_revision")
    @classmethod
    def _must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Metin alanı boş bırakılamaz.")
        return cleaned


class ContractAnalysisResult(BaseModel):
    """Gemini API'den %100 yapılandırılmış JSON olarak alınan tam analiz çıktısı."""

    model_config = ConfigDict(str_strip_whitespace=True)

    document_type: str = Field(
        ...,
        min_length=2,
        description="Belgenin tespit edilen türü (ör. 'Konut Kira Sözleşmesi', 'Freelance Hizmet Sözleşmesi').",
    )
    analyzed_role: str = Field(
        ...,
        min_length=2,
        description="Analizin hangi taraf rolü gözetilerek yapıldığı (ör. 'Kiracı').",
    )
    safety_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="Seçilen taraf açısından 0 (çok tehlikeli) ile 100 (çok güvenli) arasında genel güvenlik puanı.",
    )
    executive_summary: str = Field(
        ...,
        min_length=20,
        description="Sözleşmenin genel risk tablosunu özetleyen tam 3 cümlelik Türkçe yönetici özeti.",
    )
    clauses: list[RiskClause] = Field(
        ...,
        min_length=1,
        description="Tespit edilen tüm yüksek riskli, dikkat edilmesi gereken ve standart maddelerin listesi.",
    )
    revision_email_text: str = Field(
        ...,
        min_length=20,
        description="Tespit edilen tüm kırmızı ve sarı maddeler için karşı tarafa e-posta ile gönderilebilecek kibar, profesyonel ve hukuki açıdan net revize talep metni.",
    )
    revision_whatsapp_text: str = Field(
        ...,
        min_length=20,
        description="Karşı tarafa WhatsApp veya kısa mesaj üzerinden gönderilebilecek öz, kibar ve net revize talep metni.",
    )

    @model_validator(mode="after")
    def _sort_clauses_by_severity(self) -> ContractAnalysisResult:
        """Maddeleri daima Yüksek -> Orta -> Düşük risk sırasına dizer."""
        self.clauses = sorted(self.clauses, key=lambda c: RISK_PRIORITY[c.risk_level])
        return self

    @property
    def high_risk_count(self) -> int:
        return sum(1 for clause in self.clauses if clause.risk_level == RiskLevel.HIGH)

    @property
    def medium_risk_count(self) -> int:
        return sum(1 for clause in self.clauses if clause.risk_level == RiskLevel.MEDIUM)

    @property
    def low_risk_count(self) -> int:
        return sum(1 for clause in self.clauses if clause.risk_level == RiskLevel.LOW)

    @property
    def total_clause_count(self) -> int:
        return len(self.clauses)

    @property
    def risk_grade_label(self) -> str:
        if self.safety_score < 45:
            return "Yüksek Riskli — İmza Öncesi Revize Şart"
        if self.safety_score < 75:
            return "Orta Riskli — Pazarlık Önerilir"
        return "Genel Olarak Dengeli"

    @property
    def score_color_hex(self) -> str:
        if self.safety_score < 45:
            return "#DC2626"
        if self.safety_score < 75:
            return "#D97706"
        return "#16A34A"


class AnalysisMetadata(BaseModel):
    """Analiz çalıştırma meta verileri (önbellek, model, sayfa kırpma ve KVKK maskeleme bilgisi)."""

    model_used: str
    cache_key: str
    from_cache: bool = False
    from_demo_cache: bool = False
    was_truncated: bool = False
    original_page_count: Optional[int] = None
    analyzed_page_count: Optional[int] = None
    filename: str = ""
    masking_mode: str = "local_text_masked"
    total_masked: int = 0
    masking_breakdown: dict[str, int] = Field(default_factory=dict)
    was_sanitized: bool = False
    sanitized_text_preview: Optional[str] = None
