"""Yerel KVKK / Kişisel Veri (PII) Sansürleme Motoru (v3_signature_table_fix).

© 2026 Ahmet Enes Kıral — Kırmızı Bayrak AI Sözleşme & Evrak Risk Tarayıcısı

Sözleşmelerdeki kişisel verileri yapay zekaya (Gemini API) gönderilmeden önce
yalnızca yerel cihazda sansürler:
- NFC normalizasyonu ve tek geçişli Türkçe karakter sınıfı regex'i (sıfır indeks kayması)
- Etiket tabanlı otomatik imza/yetkili yakalayıcı (`Ad Soyad / Unvan:`, `Ad Soyad:`, `Yetkili:`, vb.)
- Otomatik şirket unvanı yakalayıcı (`A.Ş.`, `Ltd. Şti.`, `Tic. Ltd. Şti.`, `San. ve Tic. A.Ş.`)
- Resmi algoritmalı TCKN, Luhn kart no, TR IBAN, telefon, e-posta, bağlam duyarlı VKN/MERSİS ve adres
- Kira bedeli (`250.000,00 TL`), oran (`%45`), süre (`5 yıl`) ve hukuki maddeler korunur.
"""

from __future__ import annotations

import io
import re
import unicodedata
from typing import Iterable, Optional

from pydantic import BaseModel, Field
from pypdf import PdfReader

try:
    import fitz  # type: ignore[import-not-found]
except ImportError:
    fitz = None  # type: ignore[assignment]

try:
    import pdfplumber  # type: ignore[import-not-found]
except ImportError:
    pdfplumber = None  # type: ignore[assignment]

# Önbellek sürüm kilidi (yeni sansür kurallarında eski önbellekleri otomatik geçersiz kılar)
MASKER_VERSION: str = "v3_signature_table_fix"

# Seçilebilir metin içeren PDF ile taranmış (görsel) PDF ayrım eşiği
MIN_EXTRACTABLE_TEXT_CHARS: int = 20

# Türkçe karakter sınıfları (indeks kayması olmadan doğrudan orijinal NFC metinde çalışır)
_TR_CHAR_CLASS: dict[str, str] = {
    "i": "[iİIı]",
    "İ": "[iİIı]",
    "I": "[iİIı]",
    "ı": "[iİIı]",
    "s": "[sSşŞ]",
    "S": "[sSşŞ]",
    "ş": "[sSşŞ]",
    "Ş": "[sSşŞ]",
    "c": "[cCçÇ]",
    "C": "[cCçÇ]",
    "ç": "[cCçÇ]",
    "Ç": "[cCçÇ]",
    "g": "[gGğĞ]",
    "G": "[gGğĞ]",
    "ğ": "[gGğĞ]",
    "Ğ": "[gGğĞ]",
    "o": "[oOöÖ]",
    "O": "[oOöÖ]",
    "ö": "[oOöÖ]",
    "Ö": "[oOöÖ]",
    "u": "[uUüÜ]",
    "U": "[uUüÜ]",
    "ü": "[uUüÜ]",
    "Ü": "[uUüÜ]",
}

_STOP_WORDS_TR: frozenset[str] = frozenset({"ve", "ile", "ya", "da", "de", "için", "veya"})


class MaskingResult(BaseModel):
    """Yerel sansürleme işleminin yapılandırılmış çıktısı."""

    masked_text: str = Field(..., description="Yapay zekaya gönderilmeye hazır sansürlenmiş metin.")
    total_masked: int = Field(default=0, ge=0, description="Toplam gizlenen kişisel veri adedi.")
    breakdown: dict[str, int] = Field(
        default_factory=dict,
        description="Kategori bazlı gizlenen veri sayıları (ör. {'TCKN': 1, 'IBAN': 1}).",
    )
    was_sanitized: bool = Field(
        default=False,
        description="Metin üzerinde yerel KVKK maskeleme hattının çalıştırılıp çalıştırılmadığı.",
    )


# ---------------------------------------------------------------------------
# Unicode NFC Normalizasyonu ve Türkçe Metin Temizleme
# ---------------------------------------------------------------------------


def normalize_turkish(text: str) -> str:
    """Türkçe İ/I büyük-küçük harf dönüşümünü ve gizli U+0307 temizliğini yapar."""
    if not text:
        return ""
    nfc = unicodedata.normalize("NFC", text)
    mapped = (
        nfc.replace("İ", "i")
        .replace("I", "ı")
        .replace("Ş", "ş")
        .replace("Ğ", "ğ")
        .replace("Ü", "ü")
        .replace("Ö", "ö")
        .replace("Ç", "ç")
        .lower()
    )
    return mapped.replace("\u0307", "").replace("\u00ad", "").replace("\u200b", "")


def clean_extracted_text(text: str) -> str:
    """PDF metin çıkarımındaki ayrık Unicode karakterlerini (NFD/U+0307) ve boşlukları temizler."""
    if not text:
        return ""
    # NFC: 'S\u0327' -> 'Ş', 'I\u0307' -> 'İ', 'G\u0306' -> 'Ğ', 'C\u0327' -> 'Ç', vb.
    cleaned = unicodedata.normalize("NFC", text)
    cleaned = cleaned.replace("\u0307", "").replace("\u00ad", "").replace("\u200b", "")
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    cleaned_lines: list[str] = []
    for raw_line in cleaned.split("\n"):
        split_line = re.sub(r"(?:\t+|[ ]{3,})", "\n", raw_line)
        cleaned_lines.append("\n".join(part.strip() for part in split_line.split("\n")))
    joined = "\n".join(cleaned_lines)
    return re.sub(r"\n{3,}", "\n\n", joined).strip()


# ---------------------------------------------------------------------------
# Doğrulama Algoritmaları (Sıfır Yanlış Pozitif Koruması)
# ---------------------------------------------------------------------------


def is_valid_tckn(candidate: str) -> bool:
    """Resmi 11 haneli T.C. Kimlik Numarası matematiksel algoritma doğrulaması."""
    digits_only = re.sub(r"\D", "", candidate)
    if len(digits_only) != 11 or digits_only[0] == "0":
        return False
    if len(set(digits_only)) == 1:
        return False

    digits = [int(ch) for ch in digits_only]
    odd_sum = digits[0] + digits[2] + digits[4] + digits[6] + digits[8]
    even_sum = digits[1] + digits[3] + digits[5] + digits[7]
    d10 = ((odd_sum * 7) - even_sum) % 10
    if d10 != digits[9]:
        return False

    d11 = sum(digits[:10]) % 10
    return d11 == digits[10]


def is_valid_luhn(candidate: str) -> bool:
    """16 haneli kredi/banka kartı numaraları için Luhn doğrulama algoritması."""
    digits_only = re.sub(r"\D", "", candidate)
    if len(digits_only) != 16:
        return False
    if len(set(digits_only)) == 1:
        return False

    total = 0
    for idx, ch in enumerate(reversed(digits_only)):
        num = int(ch)
        if idx % 2 == 1:
            num *= 2
            if num > 9:
                num -= 9
        total += num
    return total % 10 == 0


def parse_custom_names(raw: Optional[str | Iterable[str]]) -> list[str]:
    """Virgül, noktalı virgül veya yeni satırla ayrılmış özel isim/unvan listesini temizler."""
    if raw is None:
        return []
    if isinstance(raw, str):
        parts = re.split(r"[,;\n]+", raw)
    else:
        parts = []
        for item in raw:
            if item:
                parts.extend(re.split(r"[,;\n]+", str(item)))

    seen: set[str] = set()
    cleaned_list: list[str] = []
    for part in parts:
        cleaned = " ".join(
            unicodedata.normalize("NFC", part)
            .replace("\u0307", "")
            .replace("\u00ad", "")
            .replace("\u200b", "")
            .strip()
            .split()
        )
        if len(cleaned) < 2:
            continue
        dedup_key = normalize_turkish(cleaned)
        if dedup_key not in seen:
            seen.add(dedup_key)
            cleaned_list.append(cleaned)

    cleaned_list.sort(key=len, reverse=True)
    return cleaned_list


def _expand_custom_name_candidates(names: list[str]) -> list[str]:
    """Tam ad/unvanların yanına 3+ kelimelik şirket unvanları için kısmi kök adayları ekler."""
    candidates: list[str] = []
    seen: set[str] = set()

    def _add(term: str) -> None:
        norm = normalize_turkish(term)
        if len(norm) >= 2 and norm not in seen:
            seen.add(norm)
            candidates.append(term)

    for name in names:
        _add(name)

    for name in names:
        words = name.split()
        if len(words) < 3:
            continue
        leading_two = " ".join(words[:2])
        if any(normalize_turkish(w) not in _STOP_WORDS_TR for w in words[:2]):
            _add(leading_two)
        if len(words) >= 4:
            _add(" ".join(words[-3:]))
        trailing_two = " ".join(words[-2:])
        if any(normalize_turkish(w) not in _STOP_WORDS_TR for w in words[-2:]):
            _add(trailing_two)

    candidates.sort(key=len, reverse=True)
    return candidates


def _build_turkish_safe_regex(term: str) -> re.Pattern[str]:
    """İki-stringli indeksleme kullanmadan, sıfır indeks kaymalı Türkçe regex üretir.

    - Türkçe harf eşleşmeleri: `i/İ/I/ı -> [iİIı]`, `s/S/ş/Ş -> [sSşŞ]`, vb.
    - Kelimeler arası boşluk/satır sonu/tire: `[\\s\\u00a0\\u200b—–\\-]+`
    - `\\b` kullanmaz; sol sınır `(?<![A-Za-zÇĞİÖŞÜçğıöşü])`, sağ sınır ise
      `(?![a-zçğıöşü])` (bitişik `Deniz Şahinİmza:` ve noktalı `A.Ş.İmza:` uyumlu).
    """
    nfc_term = (
        unicodedata.normalize("NFC", term)
        .replace("\u0307", "")
        .replace("\u00ad", "")
        .replace("\u200b", "")
        .strip()
    )
    words = [w for w in re.split(r"[\s\u00a0—–\-]+", nfc_term) if w]
    word_patterns: list[str] = []

    for word in words:
        tokens: list[str] = []
        for ch in word:
            if ch in _TR_CHAR_CLASS:
                tokens.append(_TR_CHAR_CLASS[ch])
            elif ch.isalpha():
                tokens.append(f"[{re.escape(ch.lower())}{re.escape(ch.upper())}]")
            else:
                tokens.append(re.escape(ch))
        word_patterns.append("".join(tokens))

    core = r"[\s\u00a0\u200b—–\-]+".join(word_patterns)
    starts_alpha = bool(nfc_term and nfc_term[0].isalpha())
    ends_alpha = bool(nfc_term and nfc_term[-1].isalpha())
    prefix = r"(?<![A-Za-zÇĞİÖŞÜçğıöşü])" if starts_alpha else ""
    suffix = r"(?![a-zçğıöşü])" if ends_alpha else ""
    return re.compile(f"{prefix}{core}{suffix}")


# ---------------------------------------------------------------------------
# Otomatik İmza Tablosu & Şirket Unvanı Yakalayıcıları (custom_names Boşken Bile)
# ---------------------------------------------------------------------------

# Şirket unvanı son ekleri
_CORP_SUFFIX_PATTERN = (
    r"(?:"
    r"San\.?\s+ve\s+Tic\.?\s+A\.?\s*Ş\.?|"
    r"San\.?\s+ve\s+Tic\.?\s+Ltd\.?\s+Şti\.?|"
    r"Tic\.?\s+Ltd\.?\s+Şti\.?|"
    r"Ltd\.?\s+Şti\.?|"
    r"A\.?\s*Ş\.?"
    r")"
)

# Büyük harfle başlayan şirket unvanı sözcükleri (arada 've'/'&' veya tek \n kırılması olabilir)
_CORP_WORD = r"(?:[A-ZÇĞİÖŞÜ][A-Za-zÇĞİÖŞÜçğıöşü0-9.&'-]{1,}|ve|&)"
_CORP_GAP = r"(?:[ \t]+|[ \t]*\n[ \t]*)"
_COMPANY_TITLE_RE = re.compile(
    r"(?<![A-Za-zÇĞİÖŞÜçğıöşü])"
    r"(?:ve[ \t]+)?"
    r"(?:" + _CORP_WORD + _CORP_GAP + r"){1,6}"
    + _CORP_SUFFIX_PATTERN
    + r"(?![a-zçğıöşü])"
)

# Etiket tabanlı kişi / yetkili / imza tablosu yakalayıcı
_PERSON_LABEL_PREFIX = (
    r"(?:Ad\s+Soyad\s*/\s*Unvan|Adı\s+Soyadı\s*/\s*Unvanı|Ad\s+Soyad|Adı\s+Soyadı|"
    r"Şirket\s+Yetkilisi|Yetkili\s+Kişi|Yetkili|Temsilci|Unvanı?)\s*:\s*"
)

# Etiket değerinin duracağı bitiş sınırları (yapışık "Şahinİmza:" veya alt satır "İmza:" dahil)
_LABEL_STOP_LOOKAHEAD = (
    r"(?="
    r"(?:[ \t]*\n[ \t]*\n)|"
    r"(?:[\s,;|]*(?:İmza|Tarih|Kaşe|T\.C\.|TCKN|VKN|MERSİS|Telefon|Tel|E-posta|Adres|"
    r"Ad\s+Soyad|Adı\s+Soyadı|Yetkili|Unvan|SANATÇI|AJANS|KİRALAYAN|KİRACI|MÜŞTERİ|HİZMET|TARAF)\b)|"
    r"(?:İmza\s*:)|"
    r"[,;)\]]|"
    r"$)"
)

_LABELED_PERSON_RE = re.compile(
    r"(?P<label>" + _PERSON_LABEL_PREFIX + r")"
    r"(?P<value>[^\n,;\[\]()]+?(?:\n[ \t]*(?:ve[ \t]+)?[A-ZÇĞİÖŞÜ][^\n,;\[\]()]*?(?:A\.?\s*Ş\.?|Ltd\.?(?:\s+Şti\.?)?))?)"
    + _LABEL_STOP_LOOKAHEAD,
    flags=re.IGNORECASE,
)

# İmza / yetkili etiketinden otomatik öğrenilen kişi adının geçerlilik filtresi
_CLEAN_PERSON_NAME_RE = re.compile(
    r"^[A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ]+(?:[ \t]+[A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ]+){1,3}$"
)
_NON_PERSON_KEYWORDS: frozenset[str] = frozenset(
    {
        "ajans",
        "sanatçı",
        "kiracı",
        "kiralayan",
        "müşteri",
        "hizmet",
        "sözleşme",
        "imza",
        "tarih",
        "madde",
        "taraflar",
        "yetkili",
        "ad",
        "soyad",
        "unvan",
    }
)


def _extract_person_names_from_label_value(value: str) -> list[str]:
    """'Kerem Arslan — Zirve Medya' veya 'Deniz Şahin' gibi etiket değerlerinden kişi adını çıkarır."""
    harvested: list[str] = []
    # Tire veya '/' ile ayrılmış parçaları incele (ör. "Kerem Arslan — [SIRKET_UNVANI_GIZLENDI]")
    for segment in re.split(r"[—–\-/]+|\[\w+\]", value):
        candidate = " ".join(segment.strip().split())
        if not candidate or len(candidate) < 4:
            continue
        if not _CLEAN_PERSON_NAME_RE.match(candidate):
            continue
        words_norm = [normalize_turkish(w) for w in candidate.split()]
        if any(w in _NON_PERSON_KEYWORDS for w in words_norm):
            continue
        harvested.append(candidate)
    return harvested


# ---------------------------------------------------------------------------
# Derlenmiş Regex Kalıpları (E-posta, IBAN, VKN/MERSİS, Kart, TCKN, Tel, Adres)
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![A-Za-z0-9_%+-])(?![.][A-Za-z0-9])"
)

_IBAN_SEP = r"(?:[ \t\-]{0,3}|[ \t]*\n[ \t]*)"
_IBAN_RE = re.compile(
    r"(?<![A-Za-z0-9])TR"
    + _IBAN_SEP
    + r"\d{2}(?:"
    + _IBAN_SEP
    + r"\d{4}){5}"
    + _IBAN_SEP
    + r"\d{2}(?!\d)",
    flags=re.IGNORECASE,
)

_VKN_MERSIS_RE = re.compile(
    r"(?P<prefix>"
    r"(?:V\.?K\.?N\.?|Vergi\s+(?:Kimlik\s+)?(?:No|Numaras[ıi])|Vergi\s+Kimlik|MERS[İI]S(?:\s+(?:No|Numaras[ıi]))?)"
    r"[\s.:;\-]{0,8})"
    r"(?P<number>(?:\d(?:[ \t\-]{0,2}|[ \t]*\n[ \t]*)){15}\d|\d{10})(?!\d)",
    flags=re.IGNORECASE,
)

_CARD_SEP = r"(?:[ \t\-]{0,3}|[ \t]*\n[ \t]*)"
_CARD_CANDIDATE_RE = re.compile(
    r"(?<!\d)(?:\d{4}" + _CARD_SEP + r"){3}\d{4}(?!\d)"
)

_TCKN_CANDIDATE_RE = re.compile(r"(?<!\d)\d{11}(?!\d)")

_PHONE_SEP = r"(?:[ \t.\-]{0,3}|[ \t]*\n[ \t]*)"
_PHONE_RE = re.compile(
    r"(?<![\d])(?<!\d[.,])"
    r"(?:"
    r"(?:\+|00)?90" + _PHONE_SEP + r"\(?[2-58]\d{2}\)?" + _PHONE_SEP + r"\d{3}" + _PHONE_SEP + r"\d{2}" + _PHONE_SEP + r"\d{2}"
    r"|"
    r"\(?0" + _PHONE_SEP + r"\(?[2-58]\d{2}\)?" + _PHONE_SEP + r"\d{3}" + _PHONE_SEP + r"\d{2}" + _PHONE_SEP + r"\d{2}"
    r"|"
    r"0[2-58]\d{9}"
    r")"
    r"(?!\d)(?![.,]\d)"
)

_STREET_MARKER = (
    r"(?i:Mah\.?|Mahallesi|Sok\.?|Soka[ğg][ıi]|Sokak|Sk\.?|Cad\.?|Caddesi|Cadde|Cd\.?|"
    r"Bulvar[ıi]|Blv\.?|Meydan[ıi])"
)
_UNIT_MARKER = (
    r"(?i:No\s*[:.]?\s*\d+(?:\s*/\s*\d+)?|"
    r"Daire\s*[:.]?\s*\d+|"
    r"D\s*[:.]\s*\d+|"
    r"Kat\s*[:.]?\s*\d+|"
    r"Blok\s*[:.]?\s*[A-Za-z0-9]+|"
    r"Apt\.?|Apartman[ıi]|Sitesi)"
)
_ADDR_SAME_LINE_GAP = r"[,/\- \t]+"
_ADDR_LINE_BREAK_GAP = r"[,\- \t]*\n[ \t]*"
_ADDR_PROPER_TOKEN = r"(?:[A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ'/-]+|\d{5}(?!\d))"
_ADDR_CONT_SAME_LINE = (
    _ADDR_SAME_LINE_GAP
    + r"(?:"
    + _UNIT_MARKER
    + r"|"
    + _STREET_MARKER
    + r"|"
    + _ADDR_PROPER_TOKEN
    + r")"
)
_ADDR_CONT_NEXT_LINE = (
    _ADDR_LINE_BREAK_GAP
    + r"(?:"
    + _UNIT_MARKER
    + r"|"
    + _STREET_MARKER
    + r"|(?:[A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ'-]+\s+" + _STREET_MARKER + r")"
    + r"|(?:[A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ'-]+/[A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ'-]+)"
    + r")"
)

_ADDRESS_CORE_RE = re.compile(
    r"(?:"
    r"(?:" + _ADDR_PROPER_TOKEN + r"[ \t]+){0,6}"
    + _STREET_MARKER
    + r"(?:" + _ADDR_CONT_SAME_LINE + r"|" + _ADDR_CONT_NEXT_LINE + r"){1,12}"
    r")"
)

_ADDRESS_STRONG_UNIT_RE = re.compile(_UNIT_MARKER, flags=re.IGNORECASE)
_ADDRESS_STREET_COUNT_RE = re.compile(_STREET_MARKER, flags=re.IGNORECASE)


def _is_true_address_match(segment: str) -> bool:
    """Sıradan hukuki cümleleri değil, gerçek açık adres ifadelerini doğrular."""
    has_unit = bool(_ADDRESS_STRONG_UNIT_RE.search(segment))
    street_hits = len(_ADDRESS_STREET_COUNT_RE.findall(segment))
    return has_unit or street_hits >= 2


# ---------------------------------------------------------------------------
# Ana Sansürleme Fonksiyonu
# ---------------------------------------------------------------------------


def mask_contract_text(
    text: str,
    custom_names: Optional[str | Iterable[str]] = None,
) -> MaskingResult:
    """Metindeki kişisel verileri yerel olarak sansürler ve özet istatistikleri döndürür."""
    if not text:
        return MaskingResult(
            masked_text="",
            total_masked=0,
            breakdown={},
            was_sanitized=True,
        )

    # 0) En başta NFC normalizasyonu + gizli Unicode karakter temizliği (sıfır indeks kayması)
    masked = (
        unicodedata.normalize("NFC", text)
        .replace("\u0307", "")
        .replace("\u00ad", "")
        .replace("\u200b", "")
        .replace("\u00a0", " ")
    )
    counts: dict[str, int] = {}

    def _record(category: str, n: int = 1) -> None:
        if n > 0:
            counts[category] = counts.get(category, 0) + n

    # 1) Kullanıcı tanımlı taraf isimleri / şirket unvanları (sıfır indeks kaymalı Türkçe regex)
    user_names = parse_custom_names(custom_names)
    for candidate in _expand_custom_name_candidates(user_names):
        pattern = _build_turkish_safe_regex(candidate)
        masked, replaced = pattern.subn("[TARAF_ADI_GIZLENDI]", masked)
        _record("Taraf Adı", replaced)

    # 2) Etiket tabanlı otomatik imza / yetkili / kişi adı sansürü (custom_names boşken bile)
    auto_discovered_names: list[str] = []

    def _replace_labeled_person(match: re.Match[str]) -> str:
        label_part = match.group("label")
        value_part = match.group("value").strip()
        if not value_part or re.fullmatch(r"(?:\[\w+\][\s—–\-/]*)+", value_part):
            return match.group(0)
        # Rakam ağırlıklı hukuki alanları (ör. tutar/oran) yanlışlıkla maskeleme
        if re.search(r"\b(?:TL|USD|EUR|%|yıl|ay|gün)\b", value_part, flags=re.IGNORECASE):
            return match.group(0)

        auto_discovered_names.extend(_extract_person_names_from_label_value(value_part))
        _record("Taraf Adı", 1)
        return f"{label_part}[TARAF_ADI_GIZLENDI]"

    masked = _LABELED_PERSON_RE.sub(_replace_labeled_person, masked)

    # 3) Otomatik şirket unvanı yakalayıcı (A.Ş., Ltd. Şti., Tic. Ltd. Şti., San. ve Tic. A.Ş.)
    def _replace_company(match: re.Match[str]) -> str:
        seg = match.group(0).strip()
        if "[TARAF_ADI_GIZLENDI]" in seg or "[SIRKET_UNVANI_GIZLENDI]" in seg:
            return match.group(0)
        _record("Şirket Unvanı", 1)
        return "[SIRKET_UNVANI_GIZLENDI]"

    masked = _COMPANY_TITLE_RE.sub(_replace_company, masked)

    # 4) İmza/yetkili etiketinden otomatik keşfedilen kişi adlarını belgenin geri kalanında da gizle
    for discovered in parse_custom_names(auto_discovered_names):
        pattern = _build_turkish_safe_regex(discovered)
        masked, replaced = pattern.subn("[TARAF_ADI_GIZLENDI]", masked)
        _record("Taraf Adı", replaced)

    # 5) E-posta adresleri
    masked, email_n = _EMAIL_RE.subn("[EPOSTA_GIZLENDI]", masked)
    _record("E-posta", email_n)

    # 6) TR IBAN numaraları (satır kırılmaları dahil)
    def _replace_iban(match: re.Match[str]) -> str:
        compact = re.sub(r"[\s\-]", "", match.group(0))
        if len(compact) == 26 and compact[:2].upper() == "TR" and compact[2:].isdigit():
            _record("IBAN", 1)
            return "[IBAN_GIZLENDI]"
        return match.group(0)

    masked = _IBAN_RE.sub(_replace_iban, masked)

    # 7) Bağlam duyarlı VKN (10 hane) ve MERSİS No (16 hane)
    def _replace_vkn_mersis(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group("number"))
        if len(digits) in (10, 16):
            _record("VKN/MERSİS", 1)
            return f"{match.group('prefix')}[VKN_MERSIS_GIZLENDI]"
        return match.group(0)

    masked = _VKN_MERSIS_RE.sub(_replace_vkn_mersis, masked)

    # 8) Luhn doğrulamalı 16 haneli Kredi / Banka Kartı Numaraları
    def _replace_card(match: re.Match[str]) -> str:
        token = match.group(0)
        if is_valid_luhn(token):
            _record("Kart No", 1)
            return "[KART_NO_GIZLENDI]"
        return token

    masked = _CARD_CANDIDATE_RE.sub(_replace_card, masked)

    # 9) Matematiksel doğrulamalı 11 haneli T.C. Kimlik Numaraları
    def _replace_tckn(match: re.Match[str]) -> str:
        token = match.group(0)
        if is_valid_tckn(token):
            _record("TCKN", 1)
            return "[TCKN_GIZLENDI]"
        return token

    masked = _TCKN_CANDIDATE_RE.sub(_replace_tckn, masked)

    # 10) Türkiye cep ve sabit hat telefon numaraları (satır kırılmaları dahil)
    def _replace_phone(match: re.Match[str]) -> str:
        token = match.group(0)
        digits = re.sub(r"\D", "", token)
        if len(digits) in (11, 12, 14):
            _record("Telefon", 1)
            return "[TELEFON_GIZLENDI]"
        return token

    masked = _PHONE_RE.sub(_replace_phone, masked)

    # 11) Açık adres satırları / ifadeleri (satır kırılmaları dahil)
    def _replace_address(match: re.Match[str]) -> str:
        segment = match.group(0).strip()
        if _is_true_address_match(segment):
            _record("Açık Adres", 1)
            return "[ADRES_GIZLENDI]"
        return match.group(0)

    masked = _ADDRESS_CORE_RE.sub(_replace_address, masked)

    total = sum(counts.values())
    return MaskingResult(
        masked_text=masked,
        total_masked=total,
        breakdown=counts,
        was_sanitized=True,
    )


# ---------------------------------------------------------------------------
# Blok / Hücre Bazlı Yerel PDF Metin Çıkarıcı (Sütun Karışmasını Önler)
# ---------------------------------------------------------------------------


def extract_pdf_text(pdf_bytes: bytes) -> str:
    """PDF metnini blok/hücre bazlı çıkarır; iki sütunlu tabloların yatay karışmasını önler.

    Öncelik sırası:
    1. `pymupdf` (`fitz`): `page.get_text("blocks", sort=True)` ile metin bloklarını ayırır.
    2. `pdfplumber`: tablo hücrelerini ayrı satırlara böler.
    3. `pypdf`: standart blok akışını (`layout` modu olmadan) kullanır.
    """
    if fitz is not None:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        try:
            page_blocks: list[str] = []
            for idx, page in enumerate(doc, start=1):
                blocks = page.get_text("blocks", sort=True)
                text_chunks: list[str] = []
                for blk in blocks:
                    if len(blk) >= 7 and blk[6] == 0:
                        chunk = clean_extracted_text(str(blk[4]))
                        if chunk:
                            text_chunks.append(chunk)
                if text_chunks:
                    page_blocks.append(f"--- SAYFA {idx} ---\n" + "\n\n".join(text_chunks))
            return "\n\n".join(page_blocks).strip()
        finally:
            doc.close()

    if pdfplumber is not None:
        page_blocks = []
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                chunks: list[str] = []
                raw_text = clean_extracted_text(page.extract_text() or "")
                if raw_text:
                    chunks.append(raw_text)
                for table in page.extract_tables() or []:
                    for row in table or []:
                        for cell in row or []:
                            cell_text = clean_extracted_text(str(cell or ""))
                            if cell_text and cell_text not in raw_text:
                                chunks.append(cell_text)
                if chunks:
                    page_blocks.append(f"--- SAYFA {idx} ---\n" + "\n".join(chunks))
        return "\n\n".join(page_blocks).strip()

    reader = PdfReader(io.BytesIO(pdf_bytes))
    page_blocks = []
    for idx, page in enumerate(reader.pages, start=1):
        raw_page_text = page.extract_text() or ""
        cleaned_page = clean_extracted_text(raw_page_text)
        if cleaned_page:
            page_blocks.append(f"--- SAYFA {idx} ---\n{cleaned_page}")
    return "\n\n".join(page_blocks).strip()


def has_selectable_pdf_text(extracted_text: str) -> bool:
    """PDF'ten metin tabanlı analiz için yeterli seçilebilir metin çıkıp çıkmadığını kontrol eder."""
    compact = re.sub(r"---\s*SAYFA\s+\d+\s*---", "", extracted_text)
    compact = re.sub(r"\s+", "", compact)
    return len(compact) >= MIN_EXTRACTABLE_TEXT_CHARS


def format_masking_breakdown(breakdown: dict[str, int]) -> str:
    """Özet rozeti için kategori dağılımını okunaklı Türkçe metne çevirir."""
    if not breakdown:
        return ""
    return ", ".join(f"{count} {label}" for label, count in breakdown.items())
