"""privacy_masker.py yerel KVKK/PII sansürleme ve API sızıntı önleme testleri."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fpdf import FPDF

from analyzer import MASKER_VERSION, analyze_contract, compute_analysis_cache_key
from pdf_exporter import resolve_unicode_fonts
from privacy_masker import (
    clean_extracted_text,
    extract_pdf_text,
    format_masking_breakdown,
    is_valid_luhn,
    is_valid_tckn,
    mask_contract_text,
    normalize_turkish,
)
from sample_generator import build_rental_demo_result
from schemas import UserRole


def _make_unicode_pdf_with_text(text: str) -> bytes:
    pdf = FPDF()
    reg_font, _ = resolve_unicode_fonts()
    pdf.add_font("DejaVuTest", style="", fname=str(reg_font))
    pdf.add_page()
    pdf.set_font("DejaVuTest", size=10)
    pdf.multi_cell(0, 6, text)
    return bytes(pdf.output())


def _make_blank_scanned_like_pdf() -> bytes:
    """Seçilebilir metin katmanı olmayan (taranmış görsel benzeri) PDF üretir."""
    pdf = FPDF()
    pdf.add_page()
    # Metin yerine yalnızca vektör dikdörtgen çiz -> extract_text() boş döner
    pdf.set_fill_color(230, 230, 230)
    pdf.rect(20, 20, 170, 80, style="F")
    return bytes(pdf.output())


class _SpyInteractionsResource:
    def __init__(self, response_text: str) -> None:
        self.response_text = response_text
        self.last_kwargs: dict[str, Any] = {}
        self.call_count: int = 0

    def create(self, **kwargs: Any) -> Any:
        self.call_count += 1
        self.last_kwargs = kwargs
        return SimpleNamespace(output_text=self.response_text)


class _SpyClient:
    def __init__(self, response_text: str) -> None:
        self.interactions = _SpyInteractionsResource(response_text)


def test_tckn_algorithm_masks_valid_tckn_and_preserves_money_and_random_numbers() -> None:
    assert is_valid_tckn("10000000146") is True
    assert is_valid_tckn("23456789060") is True
    assert is_valid_tckn("12345678901") is False
    assert is_valid_tckn("01234567890") is False
    assert is_valid_tckn("11111111111") is False

    text = (
        "Kiracı TCKN: 10000000146, Kefil TCKN: 23456789060. "
        "Aylık kira bedeli 125.000,00 TL, cezai şart %50, dosya numarası 12345678901, "
        "tarih 15.05.2026."
    )
    res = mask_contract_text(text)

    assert res.was_sanitized is True
    assert res.breakdown.get("TCKN") == 2
    assert "10000000146" not in res.masked_text
    assert "23456789060" not in res.masked_text
    assert res.masked_text.count("[TCKN_GIZLENDI]") == 2
    # Hukuki rakamlar ve geçersiz 11 haneli sayılar kesinlikle korunmalı
    assert "125.000,00 TL" in res.masked_text
    assert "%50" in res.masked_text
    assert "12345678901" in res.masked_text
    assert "15.05.2026" in res.masked_text


def test_iban_spaced_and_contiguous_both_masked() -> None:
    text = (
        "Hesap 1: TR33 0006 1005 1978 6457 8413 26 ve "
        "Hesap 2: TR330006100519786457841326."
    )
    res = mask_contract_text(text)

    assert res.breakdown.get("IBAN") == 2
    assert "TR33" not in res.masked_text
    assert res.masked_text.count("[IBAN_GIZLENDI]") == 2


def test_turkish_mobile_and_landline_phones_and_emails_masked() -> None:
    text = (
        "İletişim: +90 532 123 45 67, 0555 987 65 43, 0 (542) 111 22 33, "
        "(0212) 444 55 66, 0344 212 34 56. E-posta: info.hukuk@ornek-sirket.com.tr"
    )
    res = mask_contract_text(text)

    assert res.breakdown.get("Telefon") == 5
    assert res.breakdown.get("E-posta") == 1
    assert "532 123" not in res.masked_text
    assert "444 55 66" not in res.masked_text
    assert "0344" not in res.masked_text
    assert "info.hukuk@ornek-sirket.com.tr" not in res.masked_text
    assert "[EPOSTA_GIZLENDI]" in res.masked_text


def test_context_aware_vkn_and_mersis_only_masked_with_context() -> None:
    text = (
        "VKN: 1234567890, Vergi Kimlik No: 9876543210, MERSİS No: 0123456789012345. "
        "Sıradan 10 haneli sözleşme kodu: 5555555555."
    )
    res = mask_contract_text(text)

    assert res.breakdown.get("VKN/MERSİS") == 3
    assert "1234567890" not in res.masked_text
    assert "9876543210" not in res.masked_text
    assert "0123456789012345" not in res.masked_text
    # Bağlamı olmayan sıradan 10 haneli sayı korunmalı
    assert "5555555555" in res.masked_text


def test_luhn_verified_credit_card_masked_and_invalid_16_digits_preserved() -> None:
    assert is_valid_luhn("4532 0151 1283 0366") is True
    assert is_valid_luhn("4532 0151 1283 0367") is False

    text = "Kart: 4532 0151 1283 0366, Geçersiz Kod: 4532 0151 1283 0367."
    res = mask_contract_text(text)

    assert res.breakdown.get("Kart No") == 1
    assert "4532 0151 1283 0366" not in res.masked_text
    assert "[KART_NO_GIZLENDI]" in res.masked_text
    assert "4532 0151 1283 0367" in res.masked_text


def test_open_addresses_masked_without_touching_legal_clauses() -> None:
    text = (
        "Adres: Atatürk Mah. Cumhuriyet Cad. No:14 Daire:5 Çankaya/Ankara. "
        "Madde 6: Daire içindeki olağan kullanım aşınmaları Kiracı'ya aittir."
    )
    res = mask_contract_text(text)

    assert res.breakdown.get("Açık Adres") == 1
    assert "Cumhuriyet Cad." not in res.masked_text
    assert "[ADRES_GIZLENDI]" in res.masked_text
    assert "Daire içindeki olağan kullanım aşınmaları" in res.masked_text


def test_custom_party_names_with_turkish_characters_case_insensitive() -> None:
    text = (
        "Kiracı ŞÜKRÜ ÖZÇELİK ile İSTANBUL GAYRİMENKUL A.Ş. arasında imzalanmıştır. "
        "Şükrü Özçelik kira bedelini zamanında öder."
    )
    res = mask_contract_text(
        text,
        custom_names="şükrü özçelik, istanbul gayrimenkul a.ş.",
    )

    assert res.breakdown.get("Taraf Adı") == 3
    assert "ÖZÇELİK" not in res.masked_text
    assert "Özçelik" not in res.masked_text
    assert "GAYRİMENKUL" not in res.masked_text
    assert res.masked_text.count("[TARAF_ADI_GIZLENDI]") == 3
    assert "3 Taraf Adı" in format_masking_breakdown(res.breakdown)


def test_critical_no_pii_leakage_in_gemini_api_payload_for_text_pdf() -> None:
    """KRİTİK SIZINTI TESTİ: API çağrısına giden veride gerçek TCKN/IBAN/telefon/isim bulunamaz."""
    secret_tckn = "10000000146"
    secret_iban = "TR33 0006 1005 1978 6457 8413 26"
    secret_phone = "+90 532 888 77 66"
    secret_email = "gizli.kiraci@ornek.com.tr"
    secret_name = "Şükrü Çelik"
    legal_rent = "125.000,00 TL"

    contract_text = (
        f"KONUT KİRA SÖZLEŞMESİ\n"
        f"Madde 1 — Kiracı: {secret_name} (T.C. Kimlik No: {secret_tckn}), "
        f"Telefon: {secret_phone}, E-posta: {secret_email}.\n"
        f"Adres: Caferağa Mahallesi Moda Caddesi No:22 Daire:8 Kadıköy/İstanbul.\n"
        f"Madde 2 — Aylık kira bedeli {legal_rent} olup {secret_iban} hesabına yatırılır.\n"
        f"Madde 3 — Yıllık kira artışı %100 uygulanacaktır."
    )
    pdf_bytes = _make_unicode_pdf_with_text(contract_text)
    spy_client = _SpyClient(response_text=build_rental_demo_result().model_dump_json())

    result, metadata = analyze_contract(
        file_bytes=pdf_bytes,
        mime_type="application/pdf",
        role=UserRole.TENANT,
        filename="gizli_kira.pdf",
        model="gemini-3.5-flash-lite",
        client=spy_client,
        custom_names=["şükrü çelik"],
    )

    assert result.safety_score == 22
    assert spy_client.interactions.call_count == 1
    assert metadata.masking_mode == "local_text_masked"
    assert metadata.was_sanitized is True
    assert metadata.total_masked >= 6
    assert metadata.sanitized_text_preview is not None

    # API'ye giden tüm argümanları serileştirip kesin sızıntı kontrolü yap
    serialized_payload = json.dumps(spy_client.interactions.last_kwargs, ensure_ascii=False)
    assert secret_tckn not in serialized_payload
    assert secret_iban not in serialized_payload
    assert secret_iban.replace(" ", "") not in serialized_payload
    assert secret_phone not in serialized_payload
    assert "532 888 77 66" not in serialized_payload
    assert secret_email not in serialized_payload
    assert secret_name not in serialized_payload
    # Ham PDF kesinlikle gönderilmemeli
    assert all(block.get("type") == "text" for block in spy_client.interactions.last_kwargs["input"])

    # Sansür etiketleri ve hukuki kira tutarı API'ye gitmiş olmalı
    assert "[TCKN_GIZLENDI]" in serialized_payload
    assert "[IBAN_GIZLENDI]" in serialized_payload
    assert "[TELEFON_GIZLENDI]" in serialized_payload
    assert "[EPOSTA_GIZLENDI]" in serialized_payload
    assert "[TARAF_ADI_GIZLENDI]" in serialized_payload
    assert legal_rent in serialized_payload


def test_scanned_image_only_pdf_falls_back_safely_to_multimodal_vision() -> None:
    scanned_pdf = _make_blank_scanned_like_pdf()
    spy_client = _SpyClient(response_text=build_rental_demo_result().model_dump_json())

    _, metadata = analyze_contract(
        file_bytes=scanned_pdf,
        mime_type="application/pdf",
        role=UserRole.TENANT,
        filename="taranmis_belge.pdf",
        model="gemini-3.5-flash-lite",
        client=spy_client,
    )

    assert metadata.masking_mode == "image_fallback"
    assert metadata.was_sanitized is False
    assert spy_client.interactions.last_kwargs["input"][0]["type"] == "document"
    assert spy_client.interactions.last_kwargs["input"][0]["mime_type"] == "application/pdf"


def test_sha256_cache_key_includes_custom_names() -> None:
    sample = b"%PDF-1.4 sample"
    k_no_names = compute_analysis_cache_key(sample, UserRole.TENANT, "gemini-3.5-flash-lite")
    k_name_a = compute_analysis_cache_key(
        sample, UserRole.TENANT, "gemini-3.5-flash-lite", custom_names="Ahmet Yılmaz"
    )
    k_name_a_case = compute_analysis_cache_key(
        sample, UserRole.TENANT, "gemini-3.5-flash-lite", custom_names=["  Ahmet   Yılmaz  "]
    )
    k_name_b = compute_analysis_cache_key(
        sample, UserRole.TENANT, "gemini-3.5-flash-lite", custom_names="ABC İnşaat Ltd."
    )

    assert k_no_names != k_name_a
    assert k_name_a == k_name_a_case
    assert k_name_a != k_name_b


def test_uppercase_turkish_names_and_decomposed_i_dot_normalized_and_masked() -> None:
    """Tamamı büyük harf Türkçe isimler ve gizli U+0307 karakterleri eksiksiz sansürlenmeli."""
    assert normalize_turkish("DENİZ ŞAHİN") == "deniz şahin"
    assert normalize_turkish("DENI\u0307Z ŞAHI\u0307N") == "deniz şahin"
    assert normalize_turkish("ZİRVE MEDYA VE MENAJERLİK A.Ş.") == "zirve medya ve menajerlik a.ş."
    assert normalize_turkish("IĞDIR") == "ığdır"

    text = (
        "TARAFLAR: DENİZ ŞAHİN (ayrışık form: DENI\u0307Z ŞAHI\u0307N, küçük form: deniz şahin) "
        "ile ZİRVE MEDYA VE MENAJERLİK A.Ş. arasında %40 komisyonla anlaşma yapılmıştır."
    )
    res = mask_contract_text(
        text,
        custom_names="Deniz Şahin, Zirve Medya ve Menajerlik A.Ş.",
    )

    assert res.breakdown.get("Taraf Adı") == 4
    assert "DENİZ" not in res.masked_text
    assert "ŞAHİN" not in res.masked_text
    assert "deniz şahin" not in res.masked_text
    assert "ZİRVE MEDYA" not in res.masked_text
    assert "MENAJERLİK" not in res.masked_text
    assert "%40 komisyon" in res.masked_text


def test_table_cell_line_breaks_in_names_iban_phone_and_address_masked() -> None:
    """Dar tablo hücrelerinde \\n ile alt satıra bölünmüş isim, IBAN, telefon ve adres sansürlenmeli."""
    table_text = (
        "AJANS YETKİLİSİ:\n"
        "Kerem\nArslan\n"
        "FİRMA UNVANI:\n"
        "Zirve Medya ve\nMenajerlik A.Ş.\n"
        "IBAN:\n"
        "TR33 0006 1005 1978\n6457 8413 26\n"
        "TELEFON:\n"
        "+90 212\n555 44 33\n"
        "ADRES:\n"
        "Atatürk Mah.\nCumhuriyet Cad.\nNo:14 Daire:5\n"
        "Aylık ücret 85.000,00 TL olarak belirlenmiştir."
    )
    res = mask_contract_text(
        table_text,
        custom_names=["Kerem Arslan", "Zirve Medya ve Menajerlik A.Ş."],
    )

    assert "Kerem" not in res.masked_text
    assert "Arslan" not in res.masked_text
    assert "Zirve Medya" not in res.masked_text
    assert "Menajerlik A.Ş." not in res.masked_text
    assert "TR33" not in res.masked_text
    assert "555 44 33" not in res.masked_text
    assert "Cumhuriyet Cad." not in res.masked_text
    assert "[TARAF_ADI_GIZLENDI]" in res.masked_text
    assert "[IBAN_GIZLENDI]" in res.masked_text
    assert "[TELEFON_GIZLENDI]" in res.masked_text
    assert "[ADRES_GIZLENDI]" in res.masked_text
    assert "85.000,00 TL" in res.masked_text


def test_side_by_side_signature_table_pdf_masks_both_agency_and_artist_with_zero_leak() -> None:
    """İki sütunlu yan yana imza tablosundaki hem ajans hem sanatçı verileri sızmadan sansürlenmeli."""
    pdf = FPDF()
    reg_font, bold_font = resolve_unicode_fonts()
    pdf.add_font("DV", style="", fname=str(reg_font))
    pdf.add_font("DV", style="B", fname=str(bold_font or reg_font))
    pdf.add_page()

    pdf.set_font("DV", "B", 11)
    pdf.cell(0, 7, "MENAJERLİK VE TEMSİL SÖZLEŞMESİ — İMZA TABLOSU", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DV", "", 9.5)
    pdf.multi_cell(
        0,
        5.5,
        "Madde 1 — Sözleşme süresi süresiz münhasırlık ve %35 komisyon esasına dayanır.\n",
    )
    pdf.ln(3)

    table_y = pdf.get_y()
    # Sol sütun: Ajans / Menajer
    pdf.set_xy(15, table_y)
    pdf.multi_cell(
        85,
        5.5,
        "AJANS / MENAJER\n"
        "Zirve Medya ve\nMenajerlik A.Ş.\n"
        "Yetkili: Kerem\nArslan\n"
        "VKN: 1234567890\n"
        "Tel: +90 212\n555 44 33\n"
        "E-posta: kerem@zirvemedya.com.tr",
        border=1,
    )

    # Sağ sütun: Sanatçı
    pdf.set_xy(105, table_y)
    pdf.multi_cell(
        85,
        5.5,
        "SANATÇI / TARAF\n"
        "DENİZ ŞAHİN\n"
        "TCKN: 10000000146\n"
        "Tel: 0532 777 66 55\n"
        "IBAN: TR33 0006 1005\n1978 6457 8413 26\n"
        "E-posta: deniz.sahin@ornek.com",
        border=1,
    )

    pdf_bytes = bytes(pdf.output())
    spy_client = _SpyClient(response_text=build_rental_demo_result().model_dump_json())

    _, metadata = analyze_contract(
        file_bytes=pdf_bytes,
        mime_type="application/pdf",
        role="Menajerlik & Medya — Sanatçı / İçerik Üreticisi / Sporcu",
        filename="imza_tablosu.pdf",
        model="gemini-3.5-flash-lite",
        client=spy_client,
        custom_names="Deniz Şahin, Zirve Medya ve Menajerlik A.Ş., Kerem Arslan",
    )

    assert metadata.masking_mode == "local_text_masked"
    assert metadata.was_sanitized is True
    assert metadata.total_masked >= 8

    payload = json.dumps(spy_client.interactions.last_kwargs, ensure_ascii=False)
    for forbidden in (
        "Zirve Medya",
        "Menajerlik A.Ş.",
        "Kerem",
        "Arslan",
        "DENİZ",
        "ŞAHİN",
        "1234567890",
        "10000000146",
        "555 44 33",
        "777 66 55",
        "TR33",
        "kerem@zirvemedya.com.tr",
        "deniz.sahin@ornek.com",
    ):
        assert forbidden not in payload, f"'{forbidden}' API isteğine sızdı!"

    assert "%35 komisyon" in payload
    assert "\u0307" not in clean_extracted_text("DENI\u0307Z   ŞAHI\u0307N")


def test_real_interleaved_and_glued_two_column_signature_table() -> None:
    """Yatay karışmış ve bitişik hücreli gerçek imza tablolarında tam sansür + etiket koruması."""
    interleaved = (
        "AJANS YETKİLİSİ SANATÇI\n"
        "Ad Soyad / Unvan: Kerem Arslan — Zirve Medya Ad Soyad: Deniz Şahin\n"
        "ve Menajerlik A.Ş.\n"
        "İmza: İmza:"
    )
    glued = (
        "Ad Soyad: Deniz Şahinİmza:\n"
        "Unvan: Zirve Medya ve Menajerlik A.Ş.İmza:"
    )
    custom_names = "Kerem Arslan, Zirve Medya ve Menajerlik A.Ş., Deniz Şahin"

    res_interleaved = mask_contract_text(interleaved, custom_names=custom_names)
    res_glued = mask_contract_text(glued, custom_names=custom_names)

    for label, masked_out in (("interleaved", res_interleaved.masked_text), ("glued", res_glued.masked_text)):
        for forbidden in ("Kerem", "Arslan", "Zirve", "Menajerlik", "Deniz", "Şahin"):
            assert forbidden not in masked_out, f"'{forbidden}' {label} çıktısında sızdı: {masked_out}"
        assert "İmza:" in masked_out, f"'İmza:' etiketi {label} çıktısında kayboldu: {masked_out}"
        assert "Ad Soyad:" in masked_out, f"'Ad Soyad:' etiketi {label} çıktısında kayboldu: {masked_out}"
        assert "[TARAF_ADI_GIZLENDI]" in masked_out

    assert MASKER_VERSION == "v3_signature_table_fix"


def test_real_menajerlik_pdf_with_custom_names_zero_leak_and_preserves_financials() -> None:
    """Test A: Gerçek menajerlik PDF'inde custom_names doluyken sıfır sızıntı + tutar/oran koruması."""
    pdf_path = Path(__file__).resolve().parent / "fixtures" / "ornek_menajerlik_sozlesmesi.pdf"
    if not pdf_path.exists():
        pytest.skip("İsteğe bağlı yerel test PDF'i (.gitignore ile hariç tutulur) mevcut değil.")

    extracted = extract_pdf_text(pdf_path.read_bytes())
    res = mask_contract_text(
        extracted,
        custom_names="Kerem Arslan, Deniz Şahin, Zirve Medya ve Menajerlik A.Ş.",
    )

    for forbidden in (
        "Kerem",
        "Arslan",
        "Deniz",
        "Şahin",
        "Zirve",
        "12345678950",
        "24681357994",
        "4820193847",
        "0482019384700018",
        "TR33",
        "info@zirvemedya.com.tr",
        "deniz.sahin@ornekposta.com",
        "345 67 89",
        "489 71 20",
    ):
        assert forbidden not in res.masked_text, f"'{forbidden}' sızdı!\n{res.masked_text}"

    # Hukuki rakamlar, oranlar ve süreler kesinlikle korunmalı
    compact_out = " ".join(res.masked_text.split())
    assert "250.000,00 TL" in compact_out
    assert "%45" in compact_out
    assert "%30" in compact_out
    assert "5 (beş) yıl" in compact_out
    assert "İmza:" in res.masked_text


def test_real_menajerlik_pdf_without_custom_names_auto_masks_signature_table_and_company() -> None:
    """Test B: custom_names=None (boş) iken bile imza tablosu ve A.Ş. şirket unvanı otomatik sansürlenmeli."""
    pdf_path = Path(__file__).resolve().parent / "fixtures" / "ornek_menajerlik_sozlesmesi.pdf"
    if not pdf_path.exists():
        pytest.skip("İsteğe bağlı yerel test PDF'i (.gitignore ile hariç tutulur) mevcut değil.")

    extracted = extract_pdf_text(pdf_path.read_bytes())
    res = mask_contract_text(extracted, custom_names=None)

    for forbidden in (
        "Kerem",
        "Arslan",
        "Deniz",
        "Şahin",
        "Zirve",
        "12345678950",
        "24681357994",
        "4820193847",
        "TR33",
        "info@zirvemedya.com.tr",
        "deniz.sahin@ornekposta.com",
    ):
        assert forbidden not in res.masked_text, f"custom_names=None iken '{forbidden}' sızdı!\n{res.masked_text}"

    assert "[TARAF_ADI_GIZLENDI]" in res.masked_text
    assert "[SIRKET_UNVANI_GIZLENDI]" in res.masked_text
    assert "250.000,00 TL" in res.masked_text
    assert "%45" in res.masked_text
    assert "İmza:" in res.masked_text



