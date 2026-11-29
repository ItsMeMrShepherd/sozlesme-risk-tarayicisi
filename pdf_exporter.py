"""Türkçe Unicode karakter destekli PDF analiz raporu üreticisi (`fpdf2`).

© 2026 Ahmet Enes Kıral — Kırmızı Bayrak AI Sözleşme & Evrak Risk Tarayıcısı

Proje içine gömülü `assets/fonts/DejaVuSans.ttf` (ve varsa `DejaVuSans-Bold.ttf`)
fontlarını kullanarak tüm Türkçe karakterlerin (ğ, Ğ, ü, Ü, ş, Ş, ı, İ, ö, Ö, ç, Ç)
Windows, macOS ve Linux (Streamlit Community Cloud) ortamlarında kusursuz
görünmesini garanti eder.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Optional

from fpdf import FPDF

from schemas import ContractAnalysisResult, RISK_METADATA, RiskLevel

PROJECT_ROOT: Path = Path(__file__).resolve().parent
FONTS_DIR: Path = PROJECT_ROOT / "assets" / "fonts"
BUNDLED_REGULAR_FONT: Path = FONTS_DIR / "DejaVuSans.ttf"
BUNDLED_BOLD_FONT: Path = FONTS_DIR / "DejaVuSans-Bold.ttf"

DISCLAIMER_TEXT: str = (
    "Bu uygulama yapay zeka destekli ön bilgilendirme sağlar; "
    "resmi hukuki danışmanlık yerine geçmez."
)

PDF_AUTHOR: str = "Ahmet Enes Kıral"
PDF_CREATOR: str = "Kırmızı Bayrak AI — Ahmet Enes Kıral"
PDF_FOOTER_CREDIT_TEXT: str = (
    "Kırmızı Bayrak AI Sözleşme Analiz Sistemi • Geliştirici: Ahmet Enes Kıral (© 2026)"
)

# Renk paleti (RGB)
COLOR_SLATE_DARK: tuple[int, int, int] = (15, 23, 42)
COLOR_SLATE_MID: tuple[int, int, int] = (51, 65, 85)
COLOR_SLATE_MUTED: tuple[int, int, int] = (100, 116, 139)
COLOR_BORDER: tuple[int, int, int] = (203, 213, 225)
COLOR_CARD_BG: tuple[int, int, int] = (248, 250, 252)
COLOR_RED: tuple[int, int, int] = (220, 38, 38)
COLOR_RED_SOFT: tuple[int, int, int] = (254, 242, 242)
COLOR_AMBER: tuple[int, int, int] = (217, 119, 6)
COLOR_AMBER_SOFT: tuple[int, int, int] = (255, 251, 235)
COLOR_GREEN: tuple[int, int, int] = (22, 163, 74)
COLOR_GREEN_SOFT: tuple[int, int, int] = (240, 253, 244)

RISK_RGB: dict[RiskLevel, tuple[int, int, int]] = {
    RiskLevel.HIGH: COLOR_RED,
    RiskLevel.MEDIUM: COLOR_AMBER,
    RiskLevel.LOW: COLOR_GREEN,
}

RISK_SOFT_RGB: dict[RiskLevel, tuple[int, int, int]] = {
    RiskLevel.HIGH: COLOR_RED_SOFT,
    RiskLevel.MEDIUM: COLOR_AMBER_SOFT,
    RiskLevel.LOW: COLOR_GREEN_SOFT,
}


def resolve_unicode_fonts() -> tuple[Path, Optional[Path]]:
    """Öncelikle proje içi DejaVuSans.ttf fontunu, yoksa sistem yedeklerini döner."""
    if BUNDLED_REGULAR_FONT.exists():
        bold_path = BUNDLED_BOLD_FONT if BUNDLED_BOLD_FONT.exists() else None
        return BUNDLED_REGULAR_FONT, bold_path

    fallback_candidates: list[tuple[Path, Optional[Path]]] = [
        (
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ),
        (
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("C:/Windows/Fonts/arialbd.ttf"),
        ),
        (
            Path("C:/Windows/Fonts/segoeui.ttf"),
            Path("C:/Windows/Fonts/segoeuib.ttf"),
        ),
    ]
    for reg, bold in fallback_candidates:
        if reg.exists():
            return reg, (bold if bold and bold.exists() else None)

    raise FileNotFoundError(
        "Türkçe karakterleri destekleyen Unicode TrueType font (assets/fonts/DejaVuSans.ttf) bulunamadı."
    )


def sanitize_pdf_text(text: str) -> str:
    """TrueType metin fontlarının desteklemediği renkli emojileri temiz Türkçe etiketlere çevirir."""
    if not text:
        return ""
    replacements = {
        "🔴": "[YÜKSEK RİSK]",
        "🟡": "[DİKKAT]",
        "🟢": "[GÜVENLİ]",
        "🚩": "[KIRMIZI BAYRAK]",
        "📄": "",
        "💼": "",
        "⚠️": "[UYARI]",
        "✅": "[ONAY]",
        "•": "-",
        "\u00a0": " ",
        "\r\n": "\n",
        "\r": "\n",
    }
    cleaned = text
    for src, dst in replacements.items():
        cleaned = cleaned.replace(src, dst)

    # Ek desteklenmeyen emoji (astral plane U+10000 ve üzeri) karakterleri temizle
    cleaned = re.sub(r"[\U00010000-\U0010FFFF]", "", cleaned)
    # Variation selector / zero-width joiner temizliği
    cleaned = cleaned.replace("\ufe0f", "").replace("\u200d", "")
    return cleaned.strip()


class TurkishReportPDF(FPDF):
    """Üst bilgi ve yasal uyarı alt bilgili Türkçe PDF rapor sınıfı."""

    def __init__(self, document_name: str, report_date: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.document_name = sanitize_pdf_text(document_name) or "Sözleşme Belgesi"
        self.report_date = report_date
        self.font_family_name = "DejaVuTR"

        reg_font, bold_font = resolve_unicode_fonts()
        self.add_font(self.font_family_name, style="", fname=str(reg_font))
        self.add_font(
            self.font_family_name,
            style="B",
            fname=str(bold_font if bold_font else reg_font),
        )

        self.set_author(PDF_AUTHOR)
        self.set_creator(PDF_CREATOR)
        self.set_margins(left=15, top=16, right=15)
        self.set_auto_page_break(auto=True, margin=26)
        self.alias_nb_pages()

    def header(self) -> None:
        # İnce üst vurgu şeridi
        self.set_fill_color(*COLOR_RED)
        self.rect(0, 0, self.w, 3.5, style="F")

        self.set_y(7)
        self.set_font(self.font_family_name, "B", 10)
        self.set_text_color(*COLOR_SLATE_DARK)
        self.cell(
            0,
            5,
            "KIRMIZI BAYRAK — AI Sözleşme & Evrak Risk Tarayıcısı",
            new_x="LMARGIN",
            new_y="NEXT",
        )

        self.set_font(self.font_family_name, "", 8)
        self.set_text_color(*COLOR_SLATE_MUTED)
        self.cell(
            0,
            4.5,
            f"Belge: {self.document_name}  |  Rapor Tarihi: {self.report_date}",
            new_x="LMARGIN",
            new_y="NEXT",
        )

        self.set_draw_color(*COLOR_BORDER)
        self.line(self.l_margin, self.get_y() + 1.5, self.w - self.r_margin, self.get_y() + 1.5)
        self.ln(5)

    def footer(self) -> None:
        self.set_y(-23)
        self.set_draw_color(*COLOR_BORDER)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(1.8)

        self.set_font(self.font_family_name, "", 7.5)
        self.set_text_color(*COLOR_SLATE_MUTED)
        self.multi_cell(
            w=self.epw - 24,
            h=3.6,
            text=DISCLAIMER_TEXT,
            new_x="RIGHT",
            new_y="TOP",
        )
        self.set_font(self.font_family_name, "B", 7.5)
        self.cell(
            w=24,
            h=3.6,
            text=f"Sayfa {self.page_no()}/{{nb}}",
            align="R",
        )

        self.set_y(-11.5)
        self.set_font(self.font_family_name, "", 8)
        self.set_text_color(*COLOR_SLATE_MUTED)
        self.cell(
            w=0,
            h=4.2,
            text=PDF_FOOTER_CREDIT_TEXT,
            align="C",
        )


def _score_rgb(score: int) -> tuple[int, int, int]:
    if score < 45:
        return COLOR_RED
    if score < 75:
        return COLOR_AMBER
    return COLOR_GREEN


def generate_analysis_pdf(
    result: ContractAnalysisResult,
    *,
    document_name: str = "Sözleşme Belgesi",
    model_used: Optional[str] = None,
    was_truncated: bool = False,
    original_page_count: Optional[int] = None,
) -> bytes:
    """`ContractAnalysisResult` nesnesinden Türkçe karakter destekli PDF raporu üretir."""
    report_date = datetime.now().strftime("%d.%m.%Y %H:%M")
    pdf = TurkishReportPDF(document_name=document_name, report_date=report_date)
    pdf.add_page()
    family = pdf.font_family_name

    # --- Başlık ve Özet Bandı ---
    pdf.set_font(family, "B", 15)
    pdf.set_text_color(*COLOR_SLATE_DARK)
    pdf.multi_cell(0, 7.5, "Sözleşme Risk Analiz Raporu", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    meta_parts = [
        f"Belge Türü: {sanitize_pdf_text(result.document_type)}",
        f"İncelenen Rol: {sanitize_pdf_text(result.analyzed_role)}",
    ]
    if model_used:
        meta_parts.append(f"Model: {sanitize_pdf_text(model_used)}")
    pdf.set_font(family, "", 9)
    pdf.set_text_color(*COLOR_SLATE_MID)
    pdf.multi_cell(0, 5, "  |  ".join(meta_parts), new_x="LMARGIN", new_y="NEXT")

    if was_truncated and original_page_count:
        pdf.ln(1.5)
        pdf.set_fill_color(*COLOR_AMBER_SOFT)
        pdf.set_text_color(*COLOR_AMBER)
        pdf.set_font(family, "B", 8.5)
        pdf.multi_cell(
            0,
            5,
            f"Not: Belge {original_page_count} sayfadır; ücretsiz katman token sınırı kapsamında ilk 15 sayfa analiz edilmiştir.",
            fill=True,
            new_x="LMARGIN",
            new_y="NEXT",
        )

    pdf.ln(3)

    # --- 4 Sütunlu KPI Kutuları ---
    gap = 3
    box_w = (pdf.epw - gap * 3) / 4
    box_h = 20
    start_y = pdf.get_y()
    start_x = pdf.l_margin

    kpi_cards = [
        ("GÜVENLİK SKORU", f"{result.safety_score} / 100", _score_rgb(result.safety_score), COLOR_CARD_BG),
        ("YÜKSEK RİSK", str(result.high_risk_count), COLOR_RED, COLOR_RED_SOFT),
        ("DİKKAT EDİLMELİ", str(result.medium_risk_count), COLOR_AMBER, COLOR_AMBER_SOFT),
        ("STANDART / GÜVENLİ", str(result.low_risk_count), COLOR_GREEN, COLOR_GREEN_SOFT),
    ]

    for idx, (label, val, accent_rgb, bg_rgb) in enumerate(kpi_cards):
        bx = start_x + idx * (box_w + gap)
        pdf.set_fill_color(*bg_rgb)
        pdf.set_draw_color(*COLOR_BORDER)
        pdf.rect(bx, start_y, box_w, box_h, style="DF")

        pdf.set_fill_color(*accent_rgb)
        pdf.rect(bx, start_y, box_w, 2, style="F")

        pdf.set_xy(bx + 2, start_y + 4)
        pdf.set_font(family, "B", 7.2)
        pdf.set_text_color(*COLOR_SLATE_MUTED)
        pdf.cell(box_w - 4, 4, label, align="C")

        pdf.set_xy(bx + 2, start_y + 10)
        pdf.set_font(family, "B", 13)
        pdf.set_text_color(*accent_rgb)
        pdf.cell(box_w - 4, 7, val, align="C")

    pdf.set_y(start_y + box_h + 4)

    # --- Yönetici Özeti ---
    pdf.set_font(family, "B", 10.5)
    pdf.set_text_color(*COLOR_SLATE_DARK)
    pdf.cell(
        0,
        6,
        f"Yönetici Özeti ({sanitize_pdf_text(result.risk_grade_label)})",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_fill_color(*COLOR_CARD_BG)
    pdf.set_draw_color(*COLOR_BORDER)
    pdf.set_font(family, "", 9.2)
    pdf.set_text_color(*COLOR_SLATE_DARK)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(
        0,
        5.5,
        sanitize_pdf_text(result.executive_summary),
        border=1,
        fill=True,
        padding=3,
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(5)

    # --- Madde Bazlı Risk Analizi ---
    pdf.set_font(family, "B", 11.5)
    pdf.set_text_color(*COLOR_SLATE_DARK)
    pdf.cell(0, 7, "Tespit Edilen Maddeler ve Revize Önerileri", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.5)

    for index, clause in enumerate(result.clauses, start=1):
        # Sayfa sonuna çok yakınsa yeni sayfaya geç
        if pdf.get_y() > pdf.h - 62:
            pdf.add_page()

        accent = RISK_RGB[clause.risk_level]
        soft_bg = RISK_SOFT_RGB[clause.risk_level]
        tag = RISK_METADATA[clause.risk_level]["pdf_tag"]

        # Madde Başlık Şeridi
        pdf.set_fill_color(*soft_bg)
        pdf.set_draw_color(*accent)
        pdf.set_font(family, "B", 9.5)
        pdf.set_text_color(*accent)
        loc_suffix = f"  ({sanitize_pdf_text(clause.page_or_section)})" if clause.page_or_section else ""
        header_line = f"{index}. {tag} {sanitize_pdf_text(clause.clause_title)}{loc_suffix}"
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            0,
            6,
            header_line,
            border="LTR",
            fill=True,
            padding=2.2,
            new_x="LMARGIN",
            new_y="NEXT",
        )

        # Mevcut Riskli İfade (Birebir Alıntı)
        pdf.set_fill_color(255, 255, 255)
        pdf.set_draw_color(*COLOR_BORDER)
        pdf.set_font(family, "B", 8.5)
        pdf.set_text_color(*COLOR_SLATE_MID)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            0,
            4.8,
            "Mevcut İfade (Belgeden Birebir Alıntı):",
            border="LR",
            fill=True,
            padding=(2, 2.5, 0.5, 2.5),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.set_font(family, "", 8.8)
        pdf.set_text_color(*COLOR_SLATE_DARK)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            0,
            4.8,
            f'"{sanitize_pdf_text(clause.exact_quote)}"',
            border="LR",
            fill=True,
            padding=(0.5, 2.5, 2, 2.5),
            new_x="LMARGIN",
            new_y="NEXT",
        )

        # Risk Açıklaması
        pdf.set_font(family, "B", 8.5)
        pdf.set_text_color(*COLOR_SLATE_MID)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            0,
            4.8,
            "Sade Dille Risk Açıklaması:",
            border="LR",
            fill=True,
            padding=(1, 2.5, 0.5, 2.5),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.set_font(family, "", 8.8)
        pdf.set_text_color(*COLOR_SLATE_DARK)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            0,
            4.8,
            sanitize_pdf_text(clause.risk_explanation),
            border="LR",
            fill=True,
            padding=(0.5, 2.5, 2, 2.5),
            new_x="LMARGIN",
            new_y="NEXT",
        )

        # Önerilen Güvenli Revize
        pdf.set_fill_color(*COLOR_GREEN_SOFT)
        pdf.set_font(family, "B", 8.5)
        pdf.set_text_color(*COLOR_GREEN)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            0,
            4.8,
            "Önerilen Güvenli Revize Maddesi:",
            border="LR",
            fill=True,
            padding=(1.5, 2.5, 0.5, 2.5),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.set_font(family, "", 8.8)
        pdf.set_text_color(*COLOR_SLATE_DARK)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            0,
            4.8,
            sanitize_pdf_text(clause.suggested_revision),
            border="LRB",
            fill=True,
            padding=(0.5, 2.5, 2.5, 2.5),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(3.5)

    # --- Karşı Tarafa Gönderilecek Hazır Revize Metinleri ---
    if pdf.get_y() > pdf.h - 70:
        pdf.add_page()

    pdf.set_font(family, "B", 11.5)
    pdf.set_text_color(*COLOR_SLATE_DARK)
    pdf.cell(0, 7, "Karşı Tarafa Gönderilecek Hazır Revize Talebi", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    pdf.set_font(family, "B", 9)
    pdf.set_text_color(*COLOR_SLATE_MID)
    pdf.cell(0, 5.5, "E-posta Taslağı:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_fill_color(*COLOR_CARD_BG)
    pdf.set_draw_color(*COLOR_BORDER)
    pdf.set_font(family, "", 8.8)
    pdf.set_text_color(*COLOR_SLATE_DARK)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(
        0,
        5,
        sanitize_pdf_text(result.revision_email_text),
        border=1,
        fill=True,
        padding=3,
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3.5)

    if pdf.get_y() > pdf.h - 50:
        pdf.add_page()

    pdf.set_font(family, "B", 9)
    pdf.set_text_color(*COLOR_SLATE_MID)
    pdf.cell(0, 5.5, "WhatsApp / Kısa Mesaj Taslağı:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_fill_color(*COLOR_CARD_BG)
    pdf.set_draw_color(*COLOR_BORDER)
    pdf.set_font(family, "", 8.8)
    pdf.set_text_color(*COLOR_SLATE_DARK)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(
        0,
        5,
        sanitize_pdf_text(result.revision_whatsapp_text),
        border=1,
        fill=True,
        padding=3,
        new_x="LMARGIN",
        new_y="NEXT",
    )

    return bytes(pdf.output())
