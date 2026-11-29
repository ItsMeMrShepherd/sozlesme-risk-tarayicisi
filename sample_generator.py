"""Tek tıkla demo için gerçekçi tuzak maddeler içeren örnek PDF'ler ve
sıfır maliyetli çevrimdışı analiz önbellek JSON dosyaları üreticisi.

Üretilen dosyalar (`assets/`):
- `ornek_kira_sozlesmesi.pdf`
- `ornek_freelance_sozlesmesi.pdf`
- `demo_kira_cache.json`
- `demo_freelance_cache.json`
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fpdf import FPDF

from pdf_exporter import resolve_unicode_fonts
from schemas import ContractAnalysisResult, RiskClause, RiskLevel, UserRole

PROJECT_ROOT: Path = Path(__file__).resolve().parent
ASSETS_DIR: Path = PROJECT_ROOT / "assets"

RENTAL_PDF_PATH: Path = ASSETS_DIR / "ornek_kira_sozlesmesi.pdf"
FREELANCE_PDF_PATH: Path = ASSETS_DIR / "ornek_freelance_sozlesmesi.pdf"
RENTAL_CACHE_PATH: Path = ASSETS_DIR / "demo_kira_cache.json"
FREELANCE_CACHE_PATH: Path = ASSETS_DIR / "demo_freelance_cache.json"

SampleKey = Literal["kira", "freelance"]


# ---------------------------------------------------------------------------
# Örnek Sözleşme Metinleri (Gerçekçi Kırmızı / Sarı / Yeşil Maddeler)
# ---------------------------------------------------------------------------

RENTAL_TITLE = "KONUT KİRA SÖZLEŞMESİ (ÖRNEK DEMO BELGESİ)"
RENTAL_SUBTITLE = "İstanbul / Kadıköy — 12 Aylık Mesken Kiralama Sözleşmesi (Kişisel Veriler Anonimleştirilmiştir)"
RENTAL_SECTIONS: list[tuple[str, str]] = [
    (
        "MADDE 1 — TARAFLAR VE KİRALANAN TAŞINMAZ",
        "Kiraya Veren: [Örnek Mülk Sahibi A.Ş.] ile Kiracı: [Örnek Kiracı] arasında, İstanbul İli "
        "Kadıköy İlçesi Caferağa Mahallesi Örnek Sokak No:10 Daire:4 adresindeki konutun mesken "
        "olarak kiralanması hususunda aşağıdaki şartlarla anlaşmaya varılmıştır.",
    ),
    (
        "MADDE 2 — KİRA BEDELİ VE ÖDEME ŞEKLİ",
        "Aylık kira bedeli 28.000 TL olup her ayın en geç 5. iş günü akşamına kadar Kiraya Veren'in "
        "sözleşmede yazılı banka IBAN hesabına açıklamalı EFT/Havale yoluyla ödenecektir.",
    ),
    (
        "MADDE 3 — KİRA ARTIŞ ORANI",
        "Sözleşmenin yenilenmesi halinde yeni kira dönemindeki aylık kira bedeli, resmi TÜFE "
        "oranından bağımsız olarak her yıl en az %100 oranında veya Kiraya Veren'in tek taraflı "
        "belirleyeceği piyasa rayicine göre artırılacaktır. Kiracı bu artış oranına itiraz edemez.",
    ),
    (
        "MADDE 4 — DEPOZİTO (GÜVENCE BEDELİ)",
        "Kiracı, sözleşme imzasında 5 (beş) aylık kira bedeli tutarında (140.000 TL) depozitoyu "
        "Kiraya Veren'in şahsi hesabına elden/nakit olarak ödeyecektir. Kiracı sözleşmeyi hangi "
        "sebeple olursa olsun 3 yıldan önce sonlandırırsa depozito hiçbir koşulda iade edilmez ve "
        "Kiraya Veren depozito üzerinde tek taraflı mahsup hakkına sahiptir.",
    ),
    (
        "MADDE 5 — TEK TARAFLI TAHLİYE VE FESİH HAKKI",
        "Kiraya Veren, herhangi bir haklı neden göstermeksizin ve mahkeme kararına gerek kalmaksızın "
        "7 (yedi) gün önceden SMS veya telefonla bildirimde bulunarak sözleşmeyi tek taraflı feshedebilir "
        "ve Kiracı'nın konutu derhal boşaltmasını isteyebilir. Kiracı tahliye geciktiği her gün için "
        "10.000 TL cezai şart öder.",
    ),
    (
        "MADDE 6 — DEMİRBAŞ, ANA TESİSAT VE BİNA ONARIMLARI",
        "Daire içindeki olağan kullanım aşınmaları, kombi değişimi, bina çatı akıntısı, dış cephe "
        "mantolama, asansör yenileme ve ana su/elektrik kolon tesisatından kaynaklanan tüm büyük "
        "tadilat ve demirbaş giderleri istisnasız olarak Kiracı tarafından karşılanacaktır.",
    ),
    (
        "MADDE 7 — KONUTA GİRİŞ VE DENETİM YETKİSİ",
        "Kiraya Veren, kiralanan konutun yedek anahtarını elinde bulunduracak olup Kiracı'ya önceden "
        "haber vermeksizin dilediği gün ve saatte konuta girerek denetim yapma ve yeni kiracı/alıcı "
        "adaylarına evi gezdirme hakkına sahiptir.",
    ),
    (
        "MADDE 8 — OTOMATİK YENİLEME VE İHBAR SÜRESİ",
        "Kiracı sözleşmeyi dönem sonunda yenilemek istemiyorsa bitiş tarihinden en az 90 (doksan) "
        "gün önce noter kanalıyla yazılı ihtarname göndermek zorundadır; aksi halde sözleşme aynı ağır "
        "şartlarla 2 yıl daha otomatik olarak uzar.",
    ),
    (
        "MADDE 9 — ABONELİKLER VE AİDAT",
        "Elektrik, su, doğalgaz ve internet abonelikleri teslim tarihinden itibaren 10 gün içinde "
        "Kiracı adına devralınacak; daireye ait olağan aylık apartman kullanım aidatları Kiracı "
        "tarafından düzenli olarak ödenecektir.",
    ),
]

FREELANCE_TITLE = "FREELANCE YAZILIM VE UI/UX HİZMET SÖZLEŞMESİ (ÖRNEK DEMO)"
FREELANCE_SUBTITLE = "Bağımsız Hizmet Sağlayıcı — E-Ticaret Web Uygulaması Geliştirme Sözleşmesi"
FREELANCE_SECTIONS: list[tuple[str, str]] = [
    (
        "MADDE 1 — PROJE KAPSAMI VE TESLİMATLAR",
        "Hizmet Veren (Freelancer), Hizmet Alan (Müşteri) için modern, mobil uyumlu bir e-ticaret "
        "arayüzü (UI/UX tasarımı) ve yönetim paneli ön yüz geliştirmesini ekteki teknik dokümana "
        "uygun olarak 6 hafta içinde teslim etmeyi kabul eder.",
    ),
    (
        "MADDE 2 — ÜCRET VE ÖDEME VADESİ",
        "Toplam proje bedeli 120.000 TL + KDV olup, herhangi bir ön ödeme (kapora) yapılmayacaktır. "
        "Ödeme, tüm projenin Müşteri tarafından tamamen beğenilip yayına alınmasından itibaren "
        "90 (doksan) iş günü içinde Müşteri'nin uygun gördüğü taksitlerle yapılacaktır.",
    ),
    (
        "MADDE 3 — SINIRSIZ ÜCRETSİZ REVİZYON",
        "Müşteri, proje süresince ve teslimattan sonraki 6 ay boyunca tasarım, renk, yerleşim ve "
        "yeni özellik eklemeleri dahil olmak üzere sayı ve süre sınırı olmaksızın sınırsız ücretsiz "
        "revizyon talep edebilir. Hizmet Veren ek ücret talep etmeksizin tüm değişiklikleri 48 saatte yapar.",
    ),
    (
        "MADDE 4 — FİKRİ MÜLKİYET HAKLARININ DEVRİ",
        "Hizmet Veren tarafından proje kapsamında üretilen tüm kaynak kodlar, tasarımlar, taslaklar "
        "ve önceden geliştirilmiş kütüphane bileşenleri, hizmet bedeli henüz ödenmemiş olsa dahi "
        "oluşturulduğu anda kayıtsız şartsız Müşteri'nin mülkiyetine geçer.",
    ),
    (
        "MADDE 5 — TEK TARAFLI İPTAL VE ÖDEMESİZ FESİH",
        "Müşteri, projenin herhangi bir aşamasında hiçbir gerekçe göstermeksizin sözleşmeyi tek "
        "taraflı feshedebilir. Bu durumda Hizmet Veren o güne kadar tamamladığı işler ve harcadığı "
        "emek için hiçbir ücret, tazminat veya iptal bedeli (kill fee) talep edemez.",
    ),
    (
        "MADDE 6 — CEZAİ ŞART VE SINIRSIZ TAZMİNAT",
        "Teslim tarihinin 2 (iki) günden fazla gecikmesi veya herhangi bir maddede aksaklık yaşanması "
        "halinde Hizmet Veren, toplam sözleşme bedelinin 5 (beş) katı olan 600.000 TL tutarında nakdi "
        "cezai şartı ve Müşteri'nin dolaylı kâr kayıplarını üst sınır olmaksızın ödemeyi kabul eder.",
    ),
    (
        "MADDE 7 — REKABET VE SEKTÖR ÇALIŞMA YASAĞI",
        "Hizmet Veren, bu sözleşmenin sona ermesinden itibaren 3 (üç) yıl boyunca Türkiye ve dünya "
        "genelinde perakende, e-ticaret, yazılım veya dijital pazarlama alanında faaliyet gösteren "
        "hiçbir firmaya freelance ya da bordrolu hizmet veremez.",
    ),
    (
        "MADDE 8 — TESLİM SONRASI BAKIM BEKLENTİSİ",
        "Proje canlıya alındıktan sonra 12 ay boyunca üçüncü parti sunucu güncellemeleri, tarayıcı "
        "değişiklikleri ve içerik güncellemeleri Hizmet Veren tarafından ücretsiz destek kapsamında "
        "yapılmaya devam edecektir.",
    ),
    (
        "MADDE 9 — KARŞILIKLI GİZLİLİK (NDA)",
        "Her iki taraf, proje süresince paylaştıkları ticari sırları, müşteri verilerini ve erişim "
        "bilgilerini üçüncü kişilerle paylaşmamayı ve yalnızca proje amacıyla kullanmayı karşılıklı "
        "olarak taahhüt eder.",
    ),
]


# ---------------------------------------------------------------------------
# PDF Üretim Yardımcıları
# ---------------------------------------------------------------------------


def _build_contract_pdf_bytes(
    title: str,
    subtitle: str,
    sections: list[tuple[str, str]],
) -> bytes:
    """Türkçe karakter destekli, 2 sayfalık temiz örnek sözleşme PDF'i üretir."""
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    reg_font, bold_font = resolve_unicode_fonts()
    pdf.add_font("DejaVuSample", style="", fname=str(reg_font))
    pdf.add_font("DejaVuSample", style="B", fname=str(bold_font if bold_font else reg_font))

    pdf.set_margins(left=18, top=18, right=18)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    # Üst kurumsal şerit
    pdf.set_fill_color(30, 41, 59)
    pdf.rect(0, 0, pdf.w, 6, style="F")

    pdf.set_font("DejaVuSample", "B", 14)
    pdf.set_text_color(15, 23, 42)
    pdf.multi_cell(0, 7.5, title, align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("DejaVuSample", "", 9.2)
    pdf.set_text_color(100, 116, 139)
    pdf.multi_cell(0, 5.5, subtitle, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.set_draw_color(203, 213, 225)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(6)

    for idx, (heading, body) in enumerate(sections):
        # Örnek belgelerin gerçekçi biçimde 2 sayfaya dağılması için 5. maddeden sonra yeni sayfa
        if idx == 5:
            pdf.add_page()

        pdf.set_font("DejaVuSample", "B", 10.2)
        pdf.set_text_color(15, 23, 42)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, 6, heading, new_x="LMARGIN", new_y="NEXT")

        pdf.set_font("DejaVuSample", "", 9.6)
        pdf.set_text_color(51, 65, 85)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, 5.8, body, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4.5)

    # İmza bloğu
    pdf.ln(6)
    pdf.set_draw_color(203, 213, 225)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(6)
    pdf.set_font("DejaVuSample", "B", 9.5)
    pdf.set_text_color(15, 23, 42)
    half_w = pdf.epw / 2
    pdf.cell(half_w, 6, "TARAF 1 (İmza / Kaşe)", align="L")
    pdf.cell(half_w, 6, "TARAF 2 (İmza)", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVuSample", "", 8.5)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(half_w, 6, "Tarih: ____ / ____ / 2026", align="L")
    pdf.cell(half_w, 6, "Tarih: ____ / ____ / 2026", align="R", new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


# ---------------------------------------------------------------------------
# Anahtarsız Demo İçin Hazır, Pydantic Doğrulamalı Örnek Analiz Sonuçları
# ---------------------------------------------------------------------------


def build_rental_demo_result() -> ContractAnalysisResult:
    """Örnek Kira Sözleşmesi için önceden hazırlanmış gerçekçi analiz önbelleği."""
    return ContractAnalysisResult(
        document_type="Konut Kira Sözleşmesi",
        analyzed_role=UserRole.TENANT.value,
        safety_score=22,
        executive_summary=(
            "Bu kira sözleşmesi Kiracı aleyhine çok sayıda ağır ve Türk Borçlar Kanunu'nun emredici "
            "hükümleriyle çelişen kırmızı bayrak içermektedir. Özellikle 5 kira tutarındaki iadesiz "
            "depozito, %100 yıllık keyfi zam, 7 günde tek taraflı tahliye ve bina ana tadilatlarının "
            "kiracıya yüklenmesi ciddi maddi ve hukuki tehlike oluşturmaktadır. Sözleşme mevcut haliyle "
            "imzalanmamalı; aşağıdaki revize maddeleri yazılı olarak kabul edilmeden ödeme yapılmamalıdır."
        ),
        clauses=[
            RiskClause(
                clause_title="Madde 3 — Kira Artış Oranı (%100 Keyfi Zam)",
                page_or_section="Sayfa 1, Madde 3",
                risk_level=RiskLevel.HIGH,
                exact_quote=(
                    "Sözleşmenin yenilenmesi halinde yeni kira dönemindeki aylık kira bedeli, resmi "
                    "TÜFE oranından bağımsız olarak her yıl en az %100 oranında veya Kiraya Veren'in "
                    "tek taraflı belirleyeceği piyasa rayicine göre artırılacaktır."
                ),
                risk_explanation=(
                    "Türk Borçlar Kanunu madde 344 uyarınca konut kiralarında yıllık artış oranı "
                    "bir önceki kira yılının 12 aylık TÜFE ortalamasını aşamaz. Bu madde size öngörülemez "
                    "ve yasal sınırın çok üzerinde bir kira yükü dayatmaktadır."
                ),
                suggested_revision=(
                    "Yeni kira döneminde uygulanacak artış oranı, Türk Borçlar Kanunu madde 344 "
                    "uyarınca TÜİK tarafından açıklanan bir önceki kira yılının on iki aylık ortalama "
                    "TÜFE değişim oranını geçmeyecek şekilde belirlenir."
                ),
            ),
            RiskClause(
                clause_title="Madde 4 — 5 Aylık İadesiz Depozito ve Tek Taraflı Mahsup",
                page_or_section="Sayfa 1, Madde 4",
                risk_level=RiskLevel.HIGH,
                exact_quote=(
                    "Kiracı, sözleşme imzasında 5 (beş) aylık kira bedeli tutarında (140.000 TL) "
                    "depozitoyu Kiraya Veren'in şahsi hesabına elden/nakit olarak ödeyecektir. Kiracı "
                    "sözleşmeyi hangi sebeple olursa olsun 3 yıldan önce sonlandırırsa depozito hiçbir "
                    "koşulda iade edilmez."
                ),
                risk_explanation=(
                    "TBK madde 342 gereği konut kiralarında güvence bedeli en fazla 3 aylık kira bedeli "
                    "olabilir ve vadeli banka hesabında güvence altına alınmalıdır. 5 kira depozito ve "
                    "koşulsuz yanma şartı 140.000 TL'nizi kaybetme riski doğurur."
                ),
                suggested_revision=(
                    "Güvence bedeli en fazla 2 (iki) aylık kira bedeli tutarındadır ve TBK m.342 "
                    "uyarınca tarafların ortak onayı olmadan çekilemeyecek vadeli bir banka hesabına "
                    "yatırılır. Konut olağan kullanım haliyle teslim edildiğinde depozito eksiksiz iade edilir."
                ),
            ),
            RiskClause(
                clause_title="Madde 5 — 7 Günde Gerekçesiz Tahliye ve Günlük 10.000 TL Ceza",
                page_or_section="Sayfa 1, Madde 5",
                risk_level=RiskLevel.HIGH,
                exact_quote=(
                    "Kiraya Veren, herhangi bir haklı neden göstermeksizin ve mahkeme kararına gerek "
                    "kalmaksızın 7 (yedi) gün önceden SMS veya telefonla bildirimde bulunarak sözleşmeyi "
                    "tek taraflı feshedebilir... Kiracı tahliye geciktiği her gün için 10.000 TL cezai şart öder."
                ),
                risk_explanation=(
                    "Ev sahibi keyfi olarak sizi 1 hafta içinde evden çıkarmaya zorlayabilir ve "
                    "günlük 10.000 TL gibi fahiş bir ceza tehdidiyle baskı kurabilir. Konut kiralarında "
                    "tahliye yalnızca kanunda sayılan sınırlı sebeplerle ve yasal süreçle mümkündür."
                ),
                suggested_revision=(
                    "Sözleşmenin feshi ve kiralananın tahliyesi, yalnızca 6098 sayılı Türk Borçlar "
                    "Kanunu'nun konut ve çatılı işyeri kiralarına ilişkin emredici hükümleri çerçevesinde "
                    "gerçekleştirilir. Tek taraflı cezai şart uygulanmaz."
                ),
            ),
            RiskClause(
                clause_title="Madde 6 — Bina Ana Tesisat ve Büyük Tadilatların Kiracıya Yüklenmesi",
                page_or_section="Sayfa 2, Madde 6",
                risk_level=RiskLevel.HIGH,
                exact_quote=(
                    "kombi değişimi, bina çatı akıntısı, dış cephe mantolama, asansör yenileme ve ana "
                    "su/elektrik kolon tesisatından kaynaklanan tüm büyük tadilat ve demirbaş giderleri "
                    "istisnasız olarak Kiracı tarafından karşılanacaktır."
                ),
                risk_explanation=(
                    "Bina demirbaşları, çatı, mantolama, asansör yenileme ve ana tesisat arızaları mülk "
                    "sahibinin sorumluluğundadır. Bu madde mülkün değerini artıran yüz binlerce liralık "
                    "masrafı haksız şekilde sizin sırtınıza yükler."
                ),
                suggested_revision=(
                    "Kiralananın olağan kullanımından kaynaklanan küçük bakım giderleri Kiracı'ya; "
                    "bina ana tesisatı, çatı, dış cephe, asansör yenileme, kombi değişimi ve tüm "
                    "demirbaş/yapısal onarım giderleri ise Kiraya Veren'e aittir."
                ),
            ),
            RiskClause(
                clause_title="Madde 7 — Habersiz Anahtar ile Konuta Giriş Yetkisi",
                page_or_section="Sayfa 2, Madde 7",
                risk_level=RiskLevel.MEDIUM,
                exact_quote=(
                    "Kiraya Veren, kiralanan konutun yedek anahtarını elinde bulunduracak olup Kiracı'ya "
                    "önceden haber vermeksizin dilediği gün ve saatte konuta girerek denetim yapma... "
                    "hakkına sahiptir."
                ),
                risk_explanation=(
                    "Ev sahibinin izniniz olmadan eve girmesi konut dokunulmazlığının ihlali anlamına "
                    "gelir ve özel hayat güvenliğinizi ciddi biçimde zedeler."
                ),
                suggested_revision=(
                    "Kiraya Veren konutu yalnızca zorunlu bakım veya tahliye dönemindeki gösterim "
                    "amaçlarıyla, en az 48 saat önceden yazılı bildirim yaparak ve Kiracı'nın mutabık "
                    "kalacağı gün/saatte ziyaret edebilir."
                ),
            ),
            RiskClause(
                clause_title="Madde 8 — 90 Gün Önceden Noter İhtarı ve 2 Yıl Otomatik Uzama",
                page_or_section="Sayfa 2, Madde 8",
                risk_level=RiskLevel.MEDIUM,
                exact_quote=(
                    "Kiracı sözleşmeyi dönem sonunda yenilemek istemiyorsa bitiş tarihinden en az 90 "
                    "(doksan) gün önce noter kanalıyla yazılı ihtarname göndermek zorundadır; aksi halde "
                    "sözleşme aynı ağır şartlarla 2 yıl daha otomatik olarak uzar."
                ),
                risk_explanation=(
                    "TBK m.347 uyarınca kiracının sözleşmeyi bitirmek için süre bitiminden en az 15 gün "
                    "önce yazılı bildirim yapması yeterlidir ve uzama 1'er yıllık dönemler halinde olur. "
                    "90 gün + noter + 2 yıl bağlayıcılık gereksiz kısıtlama getirir."
                ),
                suggested_revision=(
                    "Kiracı, sözleşme süresinin bitiminden en az 15 (on beş) gün önce yazılı bildirimde "
                    "bulunarak sözleşmeyi sonlandırabilir. Bildirim yapılmazsa sözleşme yasal koşullarla "
                    "1 (bir) yıl süreyle uzar."
                ),
            ),
            RiskClause(
                clause_title="Madde 2 — Kira Ödeme Günü ve IBAN Şeffaflığı",
                page_or_section="Sayfa 1, Madde 2",
                risk_level=RiskLevel.LOW,
                exact_quote=(
                    "Aylık kira bedeli 28.000 TL olup her ayın en geç 5. iş günü akşamına kadar "
                    "Kiraya Veren'in sözleşmede yazılı banka IBAN hesabına açıklamalı EFT/Havale yoluyla ödenecektir."
                ),
                risk_explanation=(
                    "Kiranın banka hesabına açıklamalı EFT/Havale ile ödenmesi her iki taraf için de "
                    "resmi ödeme ispatı sağlar ve vergi mevzuatına uygundur."
                ),
                suggested_revision=(
                    "Madde dengeli ve yasal teamüllere uygundur; yalnızca Kiraya Veren'in tam IBAN "
                    "ve hesap sahibi bilgisi sözleşmeye açıkça yazılmalıdır."
                ),
            ),
            RiskClause(
                clause_title="Madde 9 — Abonelikler ve Olağan Kullanım Aidatı",
                page_or_section="Sayfa 2, Madde 9",
                risk_level=RiskLevel.LOW,
                exact_quote=(
                    "Elektrik, su, doğalgaz ve internet abonelikleri teslim tarihinden itibaren 10 gün "
                    "içinde Kiracı adına devralınacak; daireye ait olağan aylık apartman kullanım "
                    "aidatları Kiracı tarafından düzenli olarak ödenecektir."
                ),
                risk_explanation=(
                    "Kullanıma bağlı aboneliklerin ve olağan apartman giderlerinin kiracı tarafından "
                    "üstlenilmesi standart ve dengeli bir uygulamadır."
                ),
                suggested_revision=(
                    "Madde standarttır; demirbaş/yatırım niteliğindeki ek apartman ödemelerinin Kiraya "
                    "Veren'e ait olduğu netleştirilerek korunabilir."
                ),
            ),
        ],
        revision_email_text=(
            "Sayın Mülk Sahibi,\n\n"
            "Paylaştığınız konut kira sözleşmesi taslağını inceledim. Süreci her iki taraf için de "
            "şeffaf, güvenli ve Türk Borçlar Kanunu'na tam uyumlu şekilde ilerletebilmek adına "
            "aşağıdaki maddelerde küçük düzenlemeler yapılmasını rica ediyorum:\n\n"
            "1. Madde 3 (Kira Artışı): Yıllık artış oranının TBK m.344 uyarınca 12 aylık TÜFE "
            "ortalaması ile sınırlandırılması,\n"
            "2. Madde 4 (Depozito): Güvence bedelinin yasal sınır içinde (en fazla 2 kira bedeli) "
            "tutulması ve olağan teslimde iade garantisinin eklenmesi,\n"
            "3. Madde 5 (Fesih/Tahliye): 7 günlük tek taraflı tahliye ve günlük 10.000 TL cezai "
            "şartın kaldırılarak yasal TBK tahliye hükümlerine atıf yapılması,\n"
            "4. Madde 6 (Demirbaşlar): Bina ana tesisatı, çatı, mantolama ve kombi değişimi gibi "
            "yapısal giderlerin mülk sahibi sorumluluğunda bırakılması,\n"
            "5. Madde 7 & 8 (Ziyaret ve Yenileme): Konut ziyaretlerinin en az 48 saat önce karşılıklı "
            "randevu ile yapılması ve ihbar süresinin yasal 15 gün / 1 yıllık yenileme olarak düzenlenmesi.\n\n"
            "Bu düzenlemelerle güncellenmiş taslağı paylaşmanız halinde sözleşmeyi memnuniyetle "
            "imzalayabilirim.\n\n"
            "Saygılarımla,"
        ),
        revision_whatsapp_text=(
            "Merhaba, kira sözleşmesi taslağını inceledim. Her iki taraf için de yasal ve net olması "
            "adına birkaç maddeyi revize edebilir miyiz?\n"
            "- Madde 3: Yıllık zam oranını yasal 12 aylık TÜFE sınırına çekelim.\n"
            "- Madde 4: Depozitoyu 2 kira bedeli yapıp iade şartını netleştirelim.\n"
            "- Madde 5 & 6: 7 günde tek taraflı tahliye/ceza maddesini çıkaralım; çatı, ana tesisat "
            "ve demirbaş onarımları ev sahibine ait olsun.\n"
            "- Madde 7 & 8: Eve ziyaretler 48 saat önceden randevuyla olsun; çıkış ihbarı yasal 15 gün "
            "olarak güncellensin.\n"
            "Uygunsa güncel metin üzerinden hızlıca imzalayabiliriz, teşekkürler."
        ),
    )


def build_freelance_demo_result() -> ContractAnalysisResult:
    """Örnek Freelance Sözleşmesi için önceden hazırlanmış gerçekçi analiz önbelleği."""
    return ContractAnalysisResult(
        document_type="Freelance Yazılım ve UI/UX Hizmet Sözleşmesi",
        analyzed_role=UserRole.FREELANCER.value,
        safety_score=18,
        executive_summary=(
            "Bu freelance sözleşmesi hizmet veren açısından son derece dengesiz olup yüksek finansal "
            "ve mesleki riskler barındırmaktadır. Ön ödemesiz çalışma, sınırsız ücretsiz revizyon, "
            "ödeme yapılmadan fikri mülkiyet devri, 600.000 TL (5 kat) cezai şart ve 3 yıllık küresel "
            "sektör yasağı kabul edilemez kırmızı bayraklardır. Projeye başlamadan önce ödeme kilometre "
            "taşları, revizyon sınırı ve sorumluluk üst limiti mutlaka sözleşmeye eklenmelidir."
        ),
        clauses=[
            RiskClause(
                clause_title="Madde 3 — Sınırsız Ücretsiz Revizyon ve 48 Saat Zorunluluğu",
                page_or_section="Sayfa 1, Madde 3",
                risk_level=RiskLevel.HIGH,
                exact_quote=(
                    "Müşteri, proje süresince ve teslimattan sonraki 6 ay boyunca tasarım, renk, "
                    "yerleşim ve yeni özellik eklemeleri dahil olmak üzere sayı ve süre sınırı "
                    "olmaksızın sınırsız ücretsiz revizyon talep edebilir."
                ),
                risk_explanation=(
                    "Sınırsız revizyon ve 'yeni özellik ekleme' ifadesi, projenin hiç bitmemesine "
                    "(scope creep) ve saatlik emeğinizin sıfırlanmasına yol açar."
                ),
                suggested_revision=(
                    "Onaylanan teknik kapsam dahilinde en fazla 2 (iki) tur revizyon hizmet bedeline "
                    "dahildir. Ek revizyonlar ve kapsam dışı yeni özellik talepleri ayrı iş emri ve "
                    "saatlik/günlük ek ücret üzerinden fiyatlandırılır."
                ),
            ),
            RiskClause(
                clause_title="Madde 4 — Ödeme Yapılmadan Tüm Fikri Mülkiyetin Devri",
                page_or_section="Sayfa 1, Madde 4",
                risk_level=RiskLevel.HIGH,
                exact_quote=(
                    "tüm kaynak kodlar, tasarımlar, taslaklar ve önceden geliştirilmiş kütüphane "
                    "bileşenleri, hizmet bedeli henüz ödenmemiş olsa dahi oluşturulduğu anda kayıtsız "
                    "şartsız Müşteri'nin mülkiyetine geçer."
                ),
                risk_explanation=(
                    "Hem ödemeyi almadan tüm haklarınızı kaybedersiniz hem de daha önce başka projeler "
                    "için geliştirdiğiniz kendi araç ve kütüphanelerinizi kullanma hakkınız riske girer."
                ),
                suggested_revision=(
                    "Projeye özgü teslimatların fikri mülkiyet hakları, toplam sözleşme bedelinin "
                    "Hizmet Veren hesabına eksiksiz ödenmesiyle birlikte Müşteri'ye devredilir. "
                    "Hizmet Veren'in mevcut kütüphane ve genel bileşenleri kendi mülkiyetinde kalır."
                ),
            ),
            RiskClause(
                clause_title="Madde 5 — Gerekçesiz Fesih ve Emek Karşılığını Ödememe",
                page_or_section="Sayfa 1, Madde 5",
                risk_level=RiskLevel.HIGH,
                exact_quote=(
                    "Müşteri, projenin herhangi bir aşamasında hiçbir gerekçe göstermeksizin sözleşmeyi "
                    "tek taraflı feshedebilir. Bu durumda Hizmet Veren o güne kadar tamamladığı işler ve "
                    "harcadığı emek için hiçbir ücret, tazminat veya iptal bedeli (kill fee) talep edemez."
                ),
                risk_explanation=(
                    "Projenin %90'ını bitirdiğiniz gün müşteri sözleşmeyi iptal edip size 0 TL ödeyebilir. "
                    "Bu durum serbest çalışanlar için en tehlikeli tahsilat tuzağıdır."
                ),
                suggested_revision=(
                    "Müşteri projeyi haklı neden olmaksızın feshederse, fesih tarihine kadar tamamlanan "
                    "tüm kilometre taşları ve harcanan eforun bedeli ile kalan tutarın %20'si oranında "
                    "iptal bedeli (kill fee) 7 iş günü içinde ödenir."
                ),
            ),
            RiskClause(
                clause_title="Madde 6 — 5 Kat (600.000 TL) Cezai Şart ve Sınırsız Tazminat",
                page_or_section="Sayfa 2, Madde 6",
                risk_level=RiskLevel.HIGH,
                exact_quote=(
                    "Teslim tarihinin 2 (iki) günden fazla gecikmesi... halinde Hizmet Veren, toplam "
                    "sözleşme bedelinin 5 (beş) katı olan 600.000 TL tutarında nakdi cezai şartı ve "
                    "Müşteri'nin dolaylı kâr kayıplarını üst sınır olmaksızın ödemeyi kabul eder."
                ),
                risk_explanation=(
                    "120.000 TL'lik bir işte 3 günlük gecikme nedeniyle 600.000 TL ceza ve sınırsız "
                    "dolaylı zarar tazminatı ödemek iflasa yol açabilecek ölçüde orantısızdır."
                ),
                suggested_revision=(
                    "Hizmet Veren'in kusurundan kaynaklanan ve 10 iş gününü aşan gecikmelerde haftalık "
                    "en fazla %2, toplamda sözleşme bedelinin %10'unu geçmeyen kesinti uygulanabilir. "
                    "Hizmet Veren'in toplam sorumluluğu tahsil ettiği hizmet bedeli ile sınırlıdır ve "
                    "dolaylı kâr kayıpları kapsam dışıdır."
                ),
            ),
            RiskClause(
                clause_title="Madde 7 — 3 Yıllık Küresel Sektör ve Çalışma Yasağı",
                page_or_section="Sayfa 2, Madde 7",
                risk_level=RiskLevel.HIGH,
                exact_quote=(
                    "Hizmet Veren, bu sözleşmenin sona ermesinden itibaren 3 (üç) yıl boyunca Türkiye ve "
                    "dünya genelinde perakende, e-ticaret, yazılım veya dijital pazarlama alanında "
                    "faaliyet gösteren hiçbir firmaya freelance ya da bordrolu hizmet veremez."
                ),
                risk_explanation=(
                    "Bu madde fiilen mesleğinizi 3 yıl boyunca icra etmenizi engeller; tüm yazılım ve "
                    "e-ticaret sektöründen men edilmeniz ekonomik özgürlüğünüzle bağdaşmaz."
                ),
                suggested_revision=(
                    "Genel sektör çalışma yasağı kaldırılır; bunun yerine yalnızca Müşteri'nin gizli "
                    "ticari sırlarının korunması (NDA) ve proje süresince doğrudan aynı niş ürünün "
                    "kopyalanmaması taahhüdü düzenlenir."
                ),
            ),
            RiskClause(
                clause_title="Madde 2 — Ön Ödemesiz Çalışma ve 90 İş Günü Belirsiz Vade",
                page_or_section="Sayfa 1, Madde 2",
                risk_level=RiskLevel.MEDIUM,
                exact_quote=(
                    "herhangi bir ön ödeme (kapora) yapılmayacaktır. Ödeme, tüm projenin Müşteri "
                    "tarafından tamamen beğenilip yayına alınmasından itibaren 90 (doksan) iş günü "
                    "içinde Müşteri'nin uygun gördüğü taksitlerle yapılacaktır."
                ),
                risk_explanation=(
                    "'Tamamen beğenilme' öznel bir kriterdir ve 90 iş günü yaklaşık 4,5 aya denk gelir. "
                    "Nakit akışınızı ciddi biçimde bozar ve tahsilat riskini büyütür."
                ),
                suggested_revision=(
                    "Proje bedeli; sözleşme imzasında %40 ön ödeme, tasarım/ara teslim onayında %30 ve "
                    "final tesliminden itibaren en geç 7 iş günü içinde %30 olmak üzere 3 aşamada ödenir. "
                    "Onay süresi teslimden itibaren 5 iş günüdür."
                ),
            ),
            RiskClause(
                clause_title="Madde 8 — 12 Ay Ücretsiz Bakım ve İçerik Güncelleme Yükümlülüğü",
                page_or_section="Sayfa 2, Madde 8",
                risk_level=RiskLevel.MEDIUM,
                exact_quote=(
                    "Proje canlıya alındıktan sonra 12 ay boyunca üçüncü parti sunucu güncellemeleri, "
                    "tarayıcı değişiklikleri ve içerik güncellemeleri Hizmet Veren tarafından ücretsiz "
                    "destek kapsamında yapılmaya devam edecektir."
                ),
                risk_explanation=(
                    "1 yıl boyunca üçüncü parti değişiklikler ve içerik işleri için ücretsiz bakım "
                    "vermek gizli bir yıllık ücretsiz iş yüküdür."
                ),
                suggested_revision=(
                    "Final teslimden itibaren 30 gün boyunca yalnızca Hizmet Veren kodundan kaynaklanan "
                    "yazılım hataları ücretsiz giderilir. İçerik güncellemeleri ve 12 aylık bakım "
                    "talepleri ayrı bir aylık bakım paketi ile ücretlendirilir."
                ),
            ),
            RiskClause(
                clause_title="Madde 9 — Karşılıklı Gizlilik (NDA)",
                page_or_section="Sayfa 2, Madde 9",
                risk_level=RiskLevel.LOW,
                exact_quote=(
                    "Her iki taraf, proje süresince paylaştıkları ticari sırları, müşteri verilerini ve "
                    "erişim bilgilerini üçüncü kişilerle paylaşmamayı... karşılıklı olarak taahhüt eder."
                ),
                risk_explanation=(
                    "Gizlilik yükümlülüğünün her iki taraf için karşılıklı ve proje kapsamıyla sınırlı "
                    "olması sektör standartlarına uygundur."
                ),
                suggested_revision=(
                    "Madde dengelidir; gizlilik süresi (ör. 2 yıl) ve portfolyo gösterim izni eklenerek "
                    "daha da netleştirilebilir."
                ),
            ),
        ],
        revision_email_text=(
            "Merhaba,\n\n"
            "E-ticaret projesi için paylaştığınız hizmet sözleşmesini inceledim. Projeye hızlı ve "
            "verimli bir şekilde başlayabilmek adına, standart freelance çalışma teamüllerine uygun "
            "olarak aşağıdaki maddelerin revize edilmesini rica ediyorum:\n\n"
            "1. Madde 2 (Ödeme Takvimi): %40 başlangıç ön ödemesi, %30 ara teslim ve %30 final teslim "
            "sonrası 7 iş günü içinde ödeme olacak şekilde güncellenmesi,\n"
            "2. Madde 3 (Revizyonlar): Kapsam dahilinde 2 tur revizyon hakkı tanınması, kapsam dışı "
            "yeni özelliklerin ek iş olarak fiyatlandırılması,\n"
            "3. Madde 4 (Fikri Mülkiyet): Hak devrinin tüm hizmet bedelinin ödenmesiyle gerçekleşmesi "
            "ve mevcut genel kütüphanelerimin hariç tutulması,\n"
            "4. Madde 5 (Fesih): Tek taraflı iptalde o güne kadar yapılan işlerin bedeli + %20 iptal "
            "bedelinin ödenmesi,\n"
            "5. Madde 6 & 7 (Cezai Şart ve Rekabet): 5 kat cezai şart ve 3 yıllık sektör yasağının "
            "kaldırılarak toplam sorumluluğun proje bedeliyle sınırlandırılması,\n"
            "6. Madde 8 (Bakım): 30 günlük hata düzeltme garantisi dışındaki bakım işlerinin ayrı "
            "destek sözleşmesine bağlanması.\n\n"
            "Bu düzenlemelerle güncel sözleşmeyi ilettiğinizde çalışmaya hemen başlayabiliriz.\n\n"
            "İyi çalışmalar dilerim,"
        ),
        revision_whatsapp_text=(
            "Merhaba, freelance sözleşme taslağını inceledim. Başlamadan önce birkaç kritik maddeyi "
            "dengeli hale getirelim:\n"
            "- Ödeme: %40 ön ödeme + %30 ara teslim + %30 final (7 iş günü vade).\n"
            "- Revizyon: Kapsam içi 2 tur revizyon dahil, yeni özellikler ek ücretli.\n"
            "- Fikri Mülkiyet: Ödeme tamamlandığında devredilsin.\n"
            "- İptal/Ceza/Rekabet: Fesihte yapılan emeğin bedeli ödensin; 600 bin TL ceza ve 3 yıllık "
            "sektör yasağı çıkarılsın; ücretsiz destek 30 gün hata düzeltme ile sınırlansın.\n"
            "Güncel halini paylaşırsanız hemen başlayabiliriz, teşekkürler!"
        ),
    )


# ---------------------------------------------------------------------------
# Toplu Üretim ve Erişim API'si
# ---------------------------------------------------------------------------


def generate_all_samples(force: bool = False) -> dict[str, Path]:
    """İki örnek sözleşme PDF'ini ve anahtarsız demo JSON önbelleklerini üretir."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    if force or not RENTAL_PDF_PATH.exists():
        RENTAL_PDF_PATH.write_bytes(
            _build_contract_pdf_bytes(RENTAL_TITLE, RENTAL_SUBTITLE, RENTAL_SECTIONS)
        )

    if force or not FREELANCE_PDF_PATH.exists():
        FREELANCE_PDF_PATH.write_bytes(
            _build_contract_pdf_bytes(FREELANCE_TITLE, FREELANCE_SUBTITLE, FREELANCE_SECTIONS)
        )

    if force or not RENTAL_CACHE_PATH.exists():
        rental_result = build_rental_demo_result()
        RENTAL_CACHE_PATH.write_text(
            rental_result.model_dump_json(indent=2),
            encoding="utf-8",
        )

    if force or not FREELANCE_CACHE_PATH.exists():
        freelance_result = build_freelance_demo_result()
        FREELANCE_CACHE_PATH.write_text(
            freelance_result.model_dump_json(indent=2),
            encoding="utf-8",
        )

    return {
        "kira_pdf": RENTAL_PDF_PATH,
        "freelance_pdf": FREELANCE_PDF_PATH,
        "kira_cache": RENTAL_CACHE_PATH,
        "freelance_cache": FREELANCE_CACHE_PATH,
    }


def load_demo_cache(sample_key: SampleKey) -> ContractAnalysisResult:
    """Seçilen demo sözleşmesi için hazır JSON analiz önbelleğini yükler ve doğrular."""
    generate_all_samples(force=False)
    cache_path = RENTAL_CACHE_PATH if sample_key == "kira" else FREELANCE_CACHE_PATH
    return ContractAnalysisResult.model_validate_json(cache_path.read_text(encoding="utf-8"))


def load_sample_pdf_bytes(sample_key: SampleKey) -> tuple[bytes, str, UserRole]:
    """Seçilen demo sözleşmesinin PDF baytlarını, dosya adını ve varsayılan rolünü döndürür."""
    generate_all_samples(force=False)
    if sample_key == "kira":
        return RENTAL_PDF_PATH.read_bytes(), RENTAL_PDF_PATH.name, UserRole.TENANT
    return FREELANCE_PDF_PATH.read_bytes(), FREELANCE_PDF_PATH.name, UserRole.FREELANCER


if __name__ == "__main__":
    generated = generate_all_samples(force=True)
    for key, path in generated.items():
        print(f"Üretildi [{key}]: {path}")
