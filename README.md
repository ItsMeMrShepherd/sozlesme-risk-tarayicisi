# 🚩 Kırmızı Bayrak — AI Sözleşme & Evrak Risk Tarayıcısı

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Split--Screen%20UI-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![Google Gemini API](https://img.shields.io/badge/Google%20Gemini%20API-Free%20Tier-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white)
![KVKK Gizlilik Kalkanı](https://img.shields.io/badge/KVKK-Yerel%20Gizlilik%20Kalkan%C4%B1-10B981?style=for-the-badge&logo=shield&logoColor=white)

### 🚀 Canlı Demo

[![Canlı Uygulamayı Aç](https://img.shields.io/badge/CANLI%20DEMO-Uygulamay%C4%B1%20%C5%9Eimdi%20Dene-DC2626?style=for-the-badge&logo=streamlit&logoColor=white)](https://sozlesme-risk-tarayicisi-u2lcad7driaj3c4gi8wgfb.streamlit.app/)

👉 **[Kırmızı Bayrak — Canlı Uygulamayı Aç](https://sozlesme-risk-tarayicisi-u2lcad7driaj3c4gi8wgfb.streamlit.app/)** *(Kurulum veya API anahtarı gerekmeden tek tıkla demo sözleşmeleri hemen test edebilirsiniz)*

> **İmza atmadan önce sözleşmelerdeki gizli tuzakları taraf rolünüze göre saniyeler içinde yakalayın.**  
> Kira kontratları, freelance hizmet sözleşmeleri, iş/menajerlik anlaşmaları ve abonelik koşullarındaki riskli maddeleri **yerel KVKK kişisel veri maskelemesi** ve **Google AI Studio Free Tier (0 TL maliyet)** mimarisiyle analiz eden yapay zeka destekli hukuki ön inceleme uygulaması.

![Kırmızı Bayrak Arayüz Önizlemesi](assets/ekran_goruntusu.png)

---

## 🎯 Projenin Amacı

Bireyler, çalışanlar ve serbest meslek sahipleri çoğu zaman hukuki jargonla yazılmış uzun sözleşmeleri detaylı inceleyemeden imzalamak zorunda kalır. **Kırmızı Bayrak**, yüklenen PDF veya sözleşme fotoğrafını doğrudan seçtiğiniz **taraf rolünün menfaatine göre** tarar; tek taraflı fesih, fahiş cezai şart, yasal sınıra aykırı artış, ödeme öncesi fikri mülkiyet devri ve belirsiz yükümlülük gibi tuzakları tespit edip sade Türkçe açıklamalar, **Önce / Sonra revize önerileri** ve karşı tarafa gönderilebilecek hazır müzakere metinleri üretir.

---

## ✨ Öne Çıkan Özellikler

- **🎭 Taraf Rolüne Özel Risk Analizi:** Gayrimenkul, İş Hukuku, Ticaret & Hizmet, Finans & Borç ve Menajerlik & Medya kategorilerinde **17 uzman rol** ve sınırsız **Özel Rol** girişi; sistem talimatları seçili rolün hukuki önceliklerine göre dinamik uyarlanır.
- **🛡️ Yerel KVKK / Kişisel Veri (PII) Maskeleme Motoru:** Metin tabanlı PDF'lerdeki TCKN (algoritmik doğrulamalı), TR IBAN, telefon, e-posta, VKN/MERSİS, kredi kartı (Luhn), açık adres, imza tablosu isimleri ve şirket unvanları yapay zekaya gönderilmeden **yalnızca yerel cihazda** maskelenir; kullanıcı sağ panelden Gemini'ye gönderilen sansürlü metni birebir doğrulayabilir.
- **📊 Risk Derecelendirmesi & Önce / Sonra Karşılaştırma:** 0–100 Güvenlik Skoru, **Yüksek (Kırmızı) / Dikkat (Sarı) / Standart (Yeşil)** madde sınıflandırması, filtrelenebilir risk kartları, tek tıkla kopyalanabilir **E-posta / WhatsApp** revize taslakları ve yazdırılabilir **Türkçe Unicode PDF raporu** (`DejaVuSans.ttf`).
- **⚡ Hazır Demo Modu & Sıfır Maliyet (Free-Tier Only):**
  - API anahtarı girmeden **Örnek Kira** ve **Örnek Freelance** sözleşmelerini `assets/demo_*_cache.json` üzerinden anında test edebilirsiniz.
  - Yalnızca ücretsiz katman modelleri (`gemini-3.5-flash-lite` / `gemini-3.8-flash`) whitelist ile çalışır; SHA-256 oturum önbelleği ve 15 sayfa TPM kırpma korumasıyla kota korunur.
- **🔒 Uygulama Güvenliği:** Arayüzde merkezi HTML/XSS kaçışı, sözleşme içi Prompt Injection sınır kalkanı (`<SOZLESME_METNI_BASLANGIC>` / `<SOZLESME_METNI_BITIS>`), hata mesajlarında `AIza...` anahtar gizleme ve taranmış görsel (`image_fallback`) modunda diske önbellek yazmama koruması.

---

## 🏗️ Mimari Özet

```text
Kırmızı Bayrak/
├── app.py                             # Streamlit yan yana (%45/%55) arayüz ve oturum önbelleği
├── analyzer.py                        # google-genai Interactions API, whitelist, Prompt Injection & hata koruması
├── privacy_masker.py                  # Yerel KVKK / PII sansürleme motoru
├── schemas.py                         # Pydantic v2 veri sözleşmeleri ve rol profilleri
├── pdf_exporter.py                    # DejaVuSans Unicode Türkçe PDF analiz raporu üreticisi
├── sample_generator.py                # Örnek sözleşme PDF'leri ve hazır demo JSON üreticisi
├── .streamlit/config.toml             # Kurumsal koyu tema yapılandırması
├── assets/
│   ├── ekran_goruntusu.png            # Uygulama arayüz vitrin ekran görüntüsü
│   ├── fonts/DejaVuSans.ttf           # Bulut uyumlu gömülü Türkçe Unicode fontu
│   ├── ornek_kira_sozlesmesi.pdf      # Tek tıkla demo — Konut Kira Sözleşmesi
│   ├── ornek_freelance_sozlesmesi.pdf # Tek tıkla demo — Freelance Hizmet Sözleşmesi
│   ├── demo_kira_cache.json           # Anahtarsız demo analiz önbelleği (Kira)
│   └── demo_freelance_cache.json      # Anahtarsız demo analiz önbelleği (Freelance)
├── tests/                             # Çevrimdışı pytest birim ve güvenlik test paketi (0 API maliyeti)
├── .env.example                       # API anahtarı ortam değişkeni şablonu
├── .gitignore                         # Gizli anahtar, sanal ortam ve geçici dosya dışlamaları
├── requirements.txt                   # Python bağımlılıkları
└── LICENSE                            # MIT Lisansı
```

---

## 🚀 Yerel Kurulum ve Çalıştırma

### 1. Depoyu Klonlayın
```bash
git clone https://github.com/<kullanici-adiniz>/kirmizi-bayrak.git
cd kirmizi-bayrak
```

### 2. Sanal Ortam (`venv`) Oluşturun ve Etkinleştirin
```bash
python -m venv venv

# Windows (PowerShell):
venv\Scripts\Activate.ps1

# Windows (CMD):
venv\Scripts\activate.bat

# macOS / Linux:
source venv/bin/activate
```

### 3. Bağımlılıkları Yükleyin
```bash
pip install -r requirements.txt
```

### 4. Ortam Değişkenlerini (`.env`) Ayarlayın *(İsteğe Bağlı)*
Kendi belgelerinizi canlı taramak için [Google AI Studio](https://aistudio.google.com/apikey) üzerinden ücretsiz bir API anahtarı alın ve `.env.example` dosyasını `.env` olarak kopyalayıp anahtarınızı ekleyin:

```bash
# macOS / Linux / Git Bash:
cp .env.example .env

# Windows (PowerShell):
Copy-Item .env.example .env
```

`.env` içeriğini güncelleyin:
```env
GEMINI_API_KEY=BURAYA_KENDI_API_ANAHTARINIZI_YAZIN
```
> **Anahtarsız Deneme:** `.env` dosyası oluşturmadan da uygulamayı başlatabilir, **Tek Tıkla Demo** butonlarıyla tüm analiz arayüzünü ve Türkçe PDF rapor çıktısını anında deneyebilirsiniz.

### 5. Uygulamayı Başlatın ve Testleri Çalıştırın
```bash
# Streamlit uygulamasını başlat:
streamlit run app.py

# Çevrimdışı birim ve güvenlik testlerini çalıştır (0 API maliyeti):
pytest -v
```

Uygulama varsayılan olarak `http://localhost:8501` adresinde açılır.

---

## ☁️ Streamlit Community Cloud ile Ücretsiz Yayınlama

1. Projeyi GitHub'a yükleyin (`.env` ve `.streamlit/secrets.toml` `.gitignore` ile otomatik korunur).
2. [share.streamlit.io](https://share.streamlit.io) üzerinden deponuzu ve giriş dosyası olarak `app.py` dosyasını seçin.
3. Canlı analiz için **Advanced settings → Secrets** bölümüne `GEMINI_API_KEY = "AIza..."` ekleyin (eklemezseniz anahtarsız demo modu çalışır).

---

## ⚖️ Yasal Sorumluluk Reddi

*Bu uygulama yapay zeka destekli ön bilgilendirme sağlar; resmi hukuki danışmanlık yerine geçmez.*

---

## 👨‍💻 Geliştirici ve Telif Hakkı (Author & License)

- **Tasarım ve Geliştirme:** Ahmet Enes Kıral
- **Telif Hakkı:** © 2026 Ahmet Enes Kıral — Tüm Hakları Saklıdır.
- **Lisans:** Bu proje [MIT Lisansı](./LICENSE) altında lisanslanmıştır.
