"""Kırmızı Bayrak — AI Sözleşme & Evrak Risk Tarayıcısı (Streamlit Arayüzü).

© 2026 Ahmet Enes Kıral — Kırmızı Bayrak AI Sözleşme & Evrak Risk Tarayıcısı

Sıfır maliyet (Google AI Studio Free Tier) korumalı, editoryal LegalTech
tasarım sistemine sahip yan yana (%45/%55) belge önizleme ve risk analiz panosu.
"""

from __future__ import annotations

import html
import io
import os
import re
from pathlib import Path
from typing import Any, Optional

import pypdfium2 as pdfium
import streamlit as st
from dotenv import load_dotenv
from PIL import Image

from analyzer import (
    ContractAnalysisError,
    DEFAULT_MODEL,
    FREE_TIER_MODELS,
    MAX_PDF_PAGES,
    MissingApiKeyError,
    QuotaExceededError,
    analyze_contract_with_cache,
    compute_analysis_cache_key,
    normalize_mime_type,
    resolve_default_model,
    sanitize_error_message,
)
from pdf_exporter import DISCLAIMER_TEXT, generate_analysis_pdf
from privacy_masker import format_masking_breakdown, parse_custom_names
from sample_generator import (
    SampleKey,
    generate_all_samples,
    load_demo_cache,
    load_sample_pdf_bytes,
)
from schemas import (
    AnalysisMetadata,
    CATEGORIZED_ROLES,
    CUSTOM_ROLE_OPTION,
    ContractAnalysisResult,
    RISK_METADATA,
    RiskClause,
    RiskLevel,
    UserRole,
    map_role_to_display_option,
)

# .env ortam değişkenlerini yükle (mevcut ortam değişkenlerini ezmeden)
load_dotenv(override=False)

# ---------------------------------------------------------------------------
# Sayfa Yapılandırması (Dosyanın en üstünde bir kez çağrılır)
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Kırmızı Bayrak — AI Sözleşme & Evrak Risk Tarayıcısı",
    page_icon="🚩",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Örnek PDF ve çevrimdışı demo önbelleklerinin hazır olduğundan emin ol
generate_all_samples(force=False)


# ---------------------------------------------------------------------------
# Editoryal LegalTech Tasarım Sistemi (design-taste-frontend ilkeleriyle)
# ---------------------------------------------------------------------------

CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

    :root {
        --kb-bg: #0B0D11;
        --kb-surface: #13161D;
        --kb-surface-elevated: #181C25;
        --kb-surface-subtle: rgba(255, 255, 255, 0.025);
        --kb-border: rgba(255, 255, 255, 0.09);
        --kb-border-strong: rgba(255, 255, 255, 0.17);
        --kb-text: #F3F4F6;
        --kb-text-secondary: #B4BCC8;
        --kb-text-muted: #7D8696;
        --kb-red: #DC2626;
        --kb-red-soft: rgba(220, 38, 38, 0.08);
        --kb-red-border: rgba(220, 38, 38, 0.34);
        --kb-red-text: #F87171;
        --kb-amber: #D97706;
        --kb-amber-soft: rgba(217, 119, 6, 0.08);
        --kb-amber-border: rgba(217, 119, 6, 0.34);
        --kb-amber-text: #FBBF24;
        --kb-green: #10B981;
        --kb-green-soft: rgba(16, 185, 129, 0.08);
        --kb-green-border: rgba(16, 185, 129, 0.34);
        --kb-green-text: #34D399;
        --kb-radius: 6px;
        --kb-radius-lg: 8px;
        --kb-font-sans: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        --kb-font-mono: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace;
    }

    html, body, [class*="css"], .stApp {
        font-family: var(--kb-font-sans) !important;
        color: var(--kb-text);
    }

    .stApp {
        background-color: var(--kb-bg);
    }

    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        padding-left: 2.2rem;
        padding-right: 2.2rem;
        max-width: 1540px;
    }

    /* Kenar Çubuğu (Sidebar) Mimari Düzeni */
    section[data-testid="stSidebar"] {
        background-color: #0E1117;
        border-right: 1px solid var(--kb-border);
    }
    section[data-testid="stSidebar"] .block-container {
        padding-top: 1.25rem;
        padding-left: 1.15rem;
        padding-right: 1.15rem;
    }
    .kb-sidebar-brand {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding-bottom: 0.85rem;
        margin-bottom: 1rem;
        border-bottom: 1px solid var(--kb-border);
    }
    .kb-sidebar-brand-title {
        font-family: var(--kb-font-sans);
        font-size: 0.95rem;
        font-weight: 700;
        letter-spacing: -0.02em;
        color: var(--kb-text);
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }
    .kb-sidebar-brand-mark {
        width: 8px;
        height: 8px;
        border-radius: 2px;
        background: var(--kb-red);
        display: inline-block;
    }
    .kb-sidebar-version {
        font-family: var(--kb-font-mono);
        font-size: 0.68rem;
        letter-spacing: 0.04em;
        color: var(--kb-text-muted);
        border: 1px solid var(--kb-border);
        padding: 0.12rem 0.42rem;
        border-radius: 4px;
    }
    .kb-sidebar-section-label {
        font-family: var(--kb-font-mono);
        font-size: 0.7rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.09em;
        color: var(--kb-text-muted);
        margin: 0.9rem 0 0.45rem 0;
    }

    /* Streamlit Doğal Kontrollerine Keskin Micro-Interaction Cila */
    .stButton > button {
        font-family: var(--kb-font-sans) !important;
        font-weight: 600 !important;
        font-size: 0.86rem !important;
        border-radius: var(--kb-radius) !important;
        min-height: 40px !important;
        transition: transform 140ms ease, border-color 140ms ease, background-color 140ms ease, box-shadow 140ms ease !important;
    }
    .stButton > button:hover:not(:disabled) {
        transform: translateY(-1px);
    }
    .stButton > button:active:not(:disabled) {
        transform: translateY(0px);
    }
    .stButton > button[kind="secondary"] {
        background-color: var(--kb-surface) !important;
        border: 1px solid var(--kb-border-strong) !important;
        color: var(--kb-text) !important;
    }
    .stButton > button[kind="secondary"]:hover:not(:disabled) {
        background-color: var(--kb-surface-elevated) !important;
        border-color: rgba(255, 255, 255, 0.3) !important;
    }
    .stButton > button[kind="primary"],
    .stDownloadButton > button[kind="primary"] {
        background-color: var(--kb-red) !important;
        border: 1px solid #EF4444 !important;
        color: #FFFFFF !important;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.35);
    }
    .stButton > button[kind="primary"]:hover:not(:disabled),
    .stDownloadButton > button[kind="primary"]:hover:not(:disabled) {
        background-color: #B91C1C !important;
        border-color: #F87171 !important;
    }
    .stDownloadButton > button {
        font-family: var(--kb-font-sans) !important;
        font-weight: 600 !important;
        border-radius: var(--kb-radius) !important;
        min-height: 44px !important;
        transition: transform 140ms ease, background-color 140ms ease !important;
    }
    .stDownloadButton > button:hover {
        transform: translateY(-1px);
    }

    /* Üst Editoryal Başlık Bandı (Masthead) */
    .kb-masthead {
        background: var(--kb-surface);
        border: 1px solid var(--kb-border);
        border-top: 2px solid var(--kb-red);
        border-radius: var(--kb-radius-lg);
        padding: 1.35rem 1.6rem 1.15rem 1.6rem;
        margin-bottom: 1.35rem;
    }
    .kb-masthead-top {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        justify-content: space-between;
        gap: 0.75rem;
    }
    .kb-kicker {
        font-family: var(--kb-font-mono);
        font-size: 0.71rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.11em;
        color: var(--kb-red-text);
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
        margin-bottom: 0.4rem;
    }
    .kb-kicker-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: var(--kb-red);
        display: inline-block;
    }
    .kb-hero-title {
        font-family: var(--kb-font-sans) !important;
        font-size: 1.9rem !important;
        font-weight: 800 !important;
        line-height: 1.18 !important;
        letter-spacing: -0.03em !important;
        margin: 0.15rem 0 0 0 !important;
        padding: 0 !important;
        color: var(--kb-text) !important;
    }
    .kb-hero-title span {
        font-weight: 500 !important;
        color: var(--kb-text-secondary) !important;
        font-size: 1.2rem !important;
        letter-spacing: -0.015em !important;
    }
    .kb-hero-sub {
        font-size: 0.94rem;
        line-height: 1.55;
        margin: 0.45rem 0 0 0;
        color: var(--kb-text-secondary);
        max-width: 78ch;
    }
    .kb-meta-strip {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.55rem;
        margin-top: 1rem;
        padding-top: 0.85rem;
        border-top: 1px solid var(--kb-border);
    }
    .kb-meta-tag {
        font-family: var(--kb-font-mono);
        font-size: 0.74rem;
        font-weight: 500;
        padding: 0.24rem 0.62rem;
        border-radius: 4px;
        border: 1px solid var(--kb-border);
        background: var(--kb-surface-subtle);
        color: var(--kb-text-secondary);
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
    }
    .kb-meta-tag strong {
        color: var(--kb-text);
        font-weight: 600;
    }
    .kb-meta-tag-cache {
        border-color: var(--kb-green-border);
        background: var(--kb-green-soft);
        color: var(--kb-green-text);
    }
    .kb-meta-tag-demo {
        border-color: rgba(148, 163, 184, 0.36);
        background: rgba(148, 163, 184, 0.09);
        color: #E2E8F0;
    }

    /* Güvenlik Skoru Bento Paneli */
    .kb-bento-card {
        background: var(--kb-surface);
        border: 1px solid var(--kb-border);
        border-radius: var(--kb-radius-lg);
        padding: 1.2rem 1.3rem;
        margin-bottom: 1.25rem;
    }
    .kb-bento-grid {
        display: grid;
        grid-template-columns: 1.55fr 1fr 1fr 1fr;
        gap: 0.7rem;
        margin-bottom: 1rem;
    }
    @media (max-width: 960px) {
        .kb-bento-grid {
            grid-template-columns: 1fr 1fr;
        }
    }
    .kb-score-hero {
        background: var(--kb-surface-elevated);
        border: 1px solid var(--kb-border-strong);
        border-radius: var(--kb-radius);
        padding: 0.9rem 1rem;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .kb-kpi-cell {
        background: var(--kb-surface-subtle);
        border: 1px solid var(--kb-border);
        border-radius: var(--kb-radius);
        padding: 0.85rem 0.9rem;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .kb-kpi-head {
        font-family: var(--kb-font-mono);
        font-size: 0.68rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.07em;
        color: var(--kb-text-muted);
        display: flex;
        align-items: center;
        gap: 0.4rem;
    }
    .kb-dot {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        display: inline-block;
        flex-shrink: 0;
    }
    .kb-dot-red { background: var(--kb-red); }
    .kb-dot-amber { background: var(--kb-amber); }
    .kb-dot-green { background: var(--kb-green); }

    .kb-score-number {
        font-family: var(--kb-font-mono);
        font-size: 2.05rem;
        font-weight: 600;
        line-height: 1.05;
        font-variant-numeric: tabular-nums;
        margin: 0.35rem 0 0.35rem 0;
    }
    .kb-score-denom {
        font-size: 0.92rem;
        color: var(--kb-text-muted);
        font-weight: 400;
        margin-left: 2px;
    }
    .kb-kpi-count {
        font-family: var(--kb-font-mono);
        font-size: 1.75rem;
        font-weight: 600;
        line-height: 1.1;
        font-variant-numeric: tabular-nums;
        margin: 0.35rem 0 0.2rem 0;
    }
    .kb-kpi-foot {
        font-size: 0.74rem;
        font-weight: 500;
        color: var(--kb-text-muted);
    }
    .kb-meter-track {
        width: 100%;
        height: 5px;
        border-radius: 2px;
        background: rgba(255, 255, 255, 0.08);
        overflow: hidden;
        margin: 0.25rem 0 0.4rem 0;
    }
    .kb-meter-fill {
        height: 100%;
        border-radius: 2px;
    }
    .kb-verdict-line {
        font-size: 0.74rem;
        font-weight: 600;
        line-height: 1.3;
    }
    .kb-exec-brief {
        padding: 0.9rem 1.05rem;
        border-radius: var(--kb-radius);
        background: rgba(255, 255, 255, 0.025);
        border: 1px solid var(--kb-border);
        border-left: 2px solid var(--kb-red);
    }
    .kb-exec-label {
        font-family: var(--kb-font-mono);
        font-size: 0.68rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.09em;
        color: var(--kb-text-muted);
        margin-bottom: 0.35rem;
    }
    .kb-exec-text {
        font-size: 0.92rem;
        line-height: 1.62;
        color: var(--kb-text);
    }

    /* Bölüm Başlıkları (Editoryal Numaralı) */
    .kb-section-head {
        display: flex;
        align-items: baseline;
        justify-content: space-between;
        gap: 0.75rem;
        margin: 1.3rem 0 0.65rem 0;
        padding-bottom: 0.45rem;
        border-bottom: 1px solid var(--kb-border);
    }
    .kb-section-title {
        font-family: var(--kb-font-sans) !important;
        font-size: 1.08rem !important;
        font-weight: 700 !important;
        line-height: 1.3 !important;
        letter-spacing: -0.02em !important;
        color: var(--kb-text) !important;
        margin: 0 !important;
        padding: 0 !important;
    }
    .kb-section-index {
        font-family: var(--kb-font-mono);
        font-size: 0.72rem;
        color: var(--kb-red-text);
        margin-right: 0.45rem;
        font-weight: 600;
    }
    .kb-section-note {
        font-size: 0.78rem;
        color: var(--kb-text-muted);
    }

    /* Expander & Risk Kartı Redline Diff Tasarımı */
    div[data-testid="stExpander"] {
        background: var(--kb-surface) !important;
        border: 1px solid var(--kb-border) !important;
        border-radius: var(--kb-radius-lg) !important;
        margin-bottom: 0.6rem !important;
        transition: border-color 160ms ease !important;
    }
    div[data-testid="stExpander"]:hover {
        border-color: var(--kb-border-strong) !important;
    }
    div[data-testid="stExpander"] summary {
        font-family: var(--kb-font-sans) !important;
        font-weight: 600 !important;
        font-size: 0.9rem !important;
        color: var(--kb-text) !important;
    }

    .kb-clause-frame {
        border-left: 3px solid var(--kb-border-strong);
        padding-left: 0.95rem;
    }
    .kb-clause-meta {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 0.5rem;
        margin-bottom: 0.7rem;
    }
    .kb-severity-tag {
        font-family: var(--kb-font-mono);
        font-size: 0.7rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.07em;
        padding: 0.2rem 0.55rem;
        border-radius: 4px;
        display: inline-flex;
        align-items: center;
        gap: 0.38rem;
    }
    .kb-loc-mono {
        font-family: var(--kb-font-mono);
        font-size: 0.73rem;
        color: var(--kb-text-muted);
    }
    .kb-impact-box {
        font-size: 0.91rem;
        line-height: 1.6;
        margin-bottom: 0.9rem;
        padding: 0.75rem 0.9rem;
        border-radius: var(--kb-radius);
        background: var(--kb-surface-subtle);
        border: 1px solid var(--kb-border);
        color: var(--kb-text);
    }
    .kb-impact-label {
        font-family: var(--kb-font-mono);
        font-size: 0.67rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: var(--kb-text-muted);
        margin-bottom: 0.3rem;
    }

    /* Yan Yana Önce / Sonra Redline Diff Kutuları */
    .kb-diff-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 0.75rem;
    }
    @media (max-width: 1080px) {
        .kb-diff-grid {
            grid-template-columns: 1fr;
        }
    }
    .kb-diff-before {
        border-radius: var(--kb-radius);
        padding: 0.85rem 0.95rem;
        border: 1px solid var(--kb-red-border);
        border-left: 3px solid var(--kb-red);
        background: var(--kb-red-soft);
    }
    .kb-diff-before-medium {
        border-radius: var(--kb-radius);
        padding: 0.85rem 0.95rem;
        border: 1px solid var(--kb-amber-border);
        border-left: 3px solid var(--kb-amber);
        background: var(--kb-amber-soft);
    }
    .kb-diff-before-low {
        border-radius: var(--kb-radius);
        padding: 0.85rem 0.95rem;
        border: 1px solid var(--kb-border-strong);
        border-left: 3px solid #64748B;
        background: rgba(148, 163, 184, 0.05);
    }
    .kb-diff-after {
        border-radius: var(--kb-radius);
        padding: 0.85rem 0.95rem;
        border: 1px solid var(--kb-green-border);
        border-left: 3px solid var(--kb-green);
        background: var(--kb-green-soft);
    }
    .kb-diff-label {
        font-family: var(--kb-font-mono);
        font-size: 0.68rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-bottom: 0.45rem;
    }
    .kb-quote-body {
        font-family: var(--kb-font-mono);
        font-size: 0.81rem;
        line-height: 1.58;
        color: #E5E7EB;
    }
    .kb-revise-body {
        font-family: var(--kb-font-sans);
        font-size: 0.88rem;
        line-height: 1.58;
        color: var(--kb-text);
    }

    /* Sol Sütun — Zarif Orijinal Belge Önizleme Şeridi */
    .kb-preview-notice {
        display: flex;
        align-items: flex-start;
        gap: 0.55rem;
        padding: 8px 12px;
        margin-bottom: 0.55rem;
        border-radius: var(--kb-radius);
        background: rgba(16, 185, 129, 0.055);
        border: 1px solid rgba(16, 185, 129, 0.22);
        border-left: 3px solid var(--kb-green);
    }
    .kb-preview-notice-icon {
        flex-shrink: 0;
        width: 15px;
        height: 15px;
        margin-top: 2px;
        color: var(--kb-green-text);
    }
    .kb-preview-notice-text {
        min-width: 0;
        line-height: 1.38;
    }
    .kb-preview-notice-main {
        font-size: 0.81rem;
        font-weight: 400;
        color: var(--kb-text-secondary);
    }
    .kb-preview-notice-main strong {
        font-weight: 600;
        color: var(--kb-text);
    }
    .kb-preview-notice-sub {
        font-size: 11.5px;
        line-height: 1.4;
        color: var(--kb-text-muted);
        margin-top: 2px;
    }

    /* Sol Sütun — Arşiv Belge Önizleme Çerçevesi */
    .kb-doc-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.5rem;
        flex-wrap: wrap;
        padding: 0.65rem 0.9rem;
        border-radius: var(--kb-radius);
        border: 1px solid var(--kb-border);
        background: var(--kb-surface);
        margin-bottom: 0.7rem;
        font-size: 0.84rem;
    }
    .kb-doc-title {
        font-weight: 600;
        color: var(--kb-text);
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
    }
    .kb-doc-size {
        font-family: var(--kb-font-mono);
        font-size: 0.74rem;
        color: var(--kb-text-muted);
    }
    div[data-testid="stImage"] img {
        border-radius: 4px;
        border: 1px solid var(--kb-border-strong);
        box-shadow: 0 12px 28px rgba(0, 0, 0, 0.42);
    }

    /* Geniş ekranlarda sol belge sütununu sabit (sticky) tut */
    @media (min-width: 1025px) {
        div[data-testid="stHorizontalBlock"]:has(.kb-doc-header) {
            align-items: flex-start;
        }
        div[data-testid="stHorizontalBlock"]:has(.kb-doc-header) > div[data-testid="stColumn"]:first-child {
            position: sticky;
            top: 1.25rem;
            align-self: flex-start;
        }
    }

    /* Dar ekranlarda (tablet / küçük pencere) iki sütunu temizce alt alta diz */
    @media (max-width: 1024px) {
        div[data-testid="stHorizontalBlock"]:has(.kb-doc-header) {
            flex-direction: column !important;
        }
        div[data-testid="stHorizontalBlock"]:has(.kb-doc-header) > div[data-testid="stColumn"] {
            width: 100% !important;
            flex: 1 1 100% !important;
        }
    }

    /* Risk filtresi radyo butonları */
    div[data-testid="stRadio"] > div[role="radiogroup"] {
        gap: 0.75rem;
        flex-wrap: wrap;
        padding: 0.35rem 0 0.55rem 0;
    }
    div[data-testid="stRadio"] label {
        font-size: 0.84rem !important;
        font-weight: 500 !important;
    }

    /* Hazır revize metni kod bloğunda yatay kaydırmayı önle */
    div[data-testid="stCode"] {
        border: 1px solid var(--kb-border) !important;
        border-radius: var(--kb-radius) !important;
    }
    div[data-testid="stCode"] pre,
    div[data-testid="stCode"] code {
        font-family: var(--kb-font-mono) !important;
        font-size: 0.82rem !important;
        line-height: 1.6 !important;
        white-space: pre-wrap !important;
        word-break: break-word !important;
    }

    /* Karşılama (Landing) Editoryal Özellik Kartları */
    .kb-step-card {
        background: var(--kb-surface);
        border: 1px solid var(--kb-border);
        border-top: 2px solid var(--kb-border-strong);
        border-radius: var(--kb-radius-lg);
        padding: 1.25rem 1.3rem;
        height: 100%;
        transition: transform 160ms ease, border-color 160ms ease;
    }
    .kb-step-card:hover {
        transform: translateY(-2px);
        border-color: var(--kb-border-strong);
        border-top-color: var(--kb-red);
    }
    .kb-step-num {
        font-family: var(--kb-font-mono);
        font-size: 0.74rem;
        font-weight: 600;
        color: var(--kb-red-text);
        letter-spacing: 0.08em;
        margin-bottom: 0.55rem;
    }
    .kb-step-title {
        font-size: 1rem;
        font-weight: 700;
        letter-spacing: -0.015em;
        color: var(--kb-text);
        margin: 0 0 0.45rem 0;
    }
    .kb-step-desc {
        font-size: 0.88rem;
        line-height: 1.58;
        color: var(--kb-text-secondary);
        margin: 0;
    }

    .kb-demo-showcase {
        background: var(--kb-surface);
        border: 1px solid var(--kb-border);
        border-radius: var(--kb-radius-lg);
        padding: 1.15rem 1.3rem;
        margin-top: 1.25rem;
        margin-bottom: 0.85rem;
    }
    .kb-demo-card-meta {
        font-family: var(--kb-font-mono);
        font-size: 0.72rem;
        color: var(--kb-text-muted);
        margin-top: 0.35rem;
    }

    /* Gizlilik, API Rehberi ve Yasal Uyarı Bantları */
    .kb-privacy-note {
        font-size: 0.78rem;
        line-height: 1.5;
        padding: 0.7rem 0.8rem;
        border-radius: var(--kb-radius);
        border: 1px solid var(--kb-amber-border);
        border-left: 2px solid var(--kb-amber);
        background: var(--kb-amber-soft);
        margin-top: 0.5rem;
        color: var(--kb-text-secondary);
    }
    .kb-privacy-note strong {
        color: var(--kb-amber-text);
    }
    .kb-key-guide {
        font-size: 0.78rem;
        line-height: 1.5;
        padding: 0.65rem 0.8rem;
        border-radius: var(--kb-radius);
        border: 1px solid var(--kb-border);
        background: var(--kb-surface-subtle);
        margin-top: 0.45rem;
        color: var(--kb-text-secondary);
    }
    .kb-key-guide a {
        color: #F87171;
        font-weight: 600;
        text-decoration: none;
    }
    .kb-key-guide a:hover {
        text-decoration: underline;
    }
    .kb-key-trust-note {
        font-size: 11.5px;
        line-height: 1.48;
        color: var(--kb-text-muted);
        margin-top: 0.35rem;
        margin-bottom: 0.45rem;
    }
    .kb-disclaimer {
        margin-top: 2.2rem;
        padding: 0.9rem 1.2rem;
        border-radius: var(--kb-radius);
        border: 1px solid var(--kb-border);
        background: var(--kb-surface);
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 0.55rem;
        text-align: center;
        font-size: 0.82rem;
        color: var(--kb-text-secondary);
    }
    .kb-disclaimer-tag {
        font-family: var(--kb-font-mono);
        font-size: 0.68rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        padding: 0.14rem 0.45rem;
        border-radius: 3px;
        border: 1px solid var(--kb-border-strong);
        color: var(--kb-text);
    }
    .kb-author-footer {
        margin-top: 0.85rem;
        padding-top: 0.7rem;
        border-top: 1px solid var(--kb-border);
        text-align: center;
        font-size: 12px;
        line-height: 1.5;
        color: var(--kb-text-muted);
        letter-spacing: 0.01em;
    }

    /* Yerel KVKK Kalkanı Durum Kartı */
    .kb-shield-card {
        background: var(--kb-green-soft);
        border: 1px solid var(--kb-green-border);
        border-left: 3px solid var(--kb-green);
        border-radius: var(--kb-radius);
        padding: 0.78rem 0.95rem;
        margin-bottom: 0.65rem;
    }
    .kb-shield-card-warn {
        background: var(--kb-amber-soft);
        border: 1px solid var(--kb-amber-border);
        border-left: 3px solid var(--kb-amber);
        border-radius: var(--kb-radius);
        padding: 0.78rem 0.95rem;
        margin-bottom: 0.65rem;
    }
    .kb-shield-head {
        font-family: var(--kb-font-mono);
        font-size: 0.7rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        display: flex;
        align-items: center;
        gap: 0.42rem;
        margin-bottom: 0.28rem;
    }
    .kb-shield-body {
        font-size: 0.85rem;
        line-height: 1.5;
        color: var(--kb-text);
    }
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Oturum Durumu ve Yardımcı Fonksiyonlar
# ---------------------------------------------------------------------------


def _init_session_state() -> None:
    defaults: dict[str, object] = {
        "analysis_cache": {},  # sha256_key -> (ContractAnalysisResult, AnalysisMetadata)
        "active_file_bytes": None,
        "active_filename": "",
        "active_mime_type": "",
        "active_sample_key": None,  # "kira" | "freelance" | None
        "active_result": None,
        "active_metadata": None,
        "selected_role": CATEGORIZED_ROLES[0],
        "selected_role_option": CATEGORIZED_ROLES[0],
        "custom_role_text": "",
        "custom_mask_names": "",
        "selected_model": resolve_default_model(),
        "sidebar_api_key": "",
        "sidebar_api_key_input": "",
        "sidebar_api_key_cleared": False,
        "pdf_page_index": 0,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _clear_sidebar_api_key() -> None:
    """Kullanıcının girdiği API anahtarını tarayıcı oturumu belleğinden anında siler."""
    st.session_state["sidebar_api_key"] = ""
    st.session_state["sidebar_api_key_input"] = ""
    st.session_state["sidebar_api_key_cleared"] = True


_PLACEHOLDER_API_KEYS: frozenset[str] = frozenset(
    {
        "your_free_google_ai_studio_api_key_here",
        "BURAYA_KENDI_API_ANAHTARINIZI_YAZIN",
    }
)


def _get_configured_api_key() -> tuple[str, str]:
    """API anahtarını önce sidebar girişinden, sonra ortam değişkeni ve st.secrets'tan okur."""
    manual_key = str(st.session_state.get("sidebar_api_key", "")).strip()
    if manual_key and manual_key not in _PLACEHOLDER_API_KEYS:
        return manual_key, "Sol Menü"

    env_key = os.getenv("GEMINI_API_KEY", "").strip()
    if env_key and env_key not in _PLACEHOLDER_API_KEYS:
        return env_key, ".env"

    try:
        secret_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
        if secret_key and secret_key not in _PLACEHOLDER_API_KEYS:
            return secret_key, "Streamlit Secrets"
    except Exception:
        pass

    return "", ""


@st.cache_data(show_spinner=False, max_entries=16)
def render_pdf_pages_to_png(pdf_bytes: bytes, max_preview_pages: int = 25) -> tuple[list[bytes], int]:
    """PDF sayfalarını tarayıcı bağımsız yüksek netlikte PNG baytlarına çevirir."""
    document = pdfium.PdfDocument(pdf_bytes)
    total_pages = len(document)
    limit = min(total_pages, max_preview_pages)
    rendered_pages: list[bytes] = []

    for index in range(limit):
        page = document[index]
        bitmap = page.render(scale=1.65)
        pil_image = bitmap.to_pil()
        buffer = io.BytesIO()
        pil_image.save(buffer, format="PNG")
        rendered_pages.append(buffer.getvalue())
        page.close()

    document.close()
    return rendered_pages, total_pages


def escape_ui_text(value: Any) -> str:
    """Dinamik AI ve kullanıcı metinlerini HTML/XSS enjeksiyonuna karşı güvenli hale getirir."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def format_safe_ui_error(exc: Exception, api_key: Optional[str] = None) -> str:
    """Arayüzde gösterilecek hata mesajlarından API anahtarı ve hassas bilgileri temizler."""
    return sanitize_error_message(exc, user_api_key=api_key)


def _safe_filename_stem(filename: str) -> str:
    stem = Path(filename or "sozlesme").stem
    cleaned = re.sub(r"[^a-zA-Z0-9_\-ğĞüÜşŞıİöÖçÇ]+", "_", stem).strip("_")
    return cleaned or "sozlesme"


def _run_analysis_pipeline(
    file_bytes: bytes,
    mime_type: str,
    filename: str,
    role: str,
    model: str,
    *,
    sample_key: Optional[SampleKey] = None,
    custom_names: Optional[str] = None,
) -> None:
    """Önbellek, anahtarsız demo önbelleği ve canlı Gemini API akışını yönetir."""
    st.session_state["active_file_bytes"] = file_bytes
    st.session_state["active_filename"] = filename
    st.session_state["active_mime_type"] = mime_type
    st.session_state["active_sample_key"] = sample_key
    st.session_state["pdf_page_index"] = 0

    api_key, _ = _get_configured_api_key()
    raw_names = (
        custom_names
        if custom_names is not None
        else str(
            st.session_state.get(
                "custom_mask_names_input",
                st.session_state.get("custom_mask_names", ""),
            )
        )
    )
    parsed_names = parse_custom_names(raw_names)
    cache_key = compute_analysis_cache_key(
        file_bytes,
        role,
        model,
        custom_names=parsed_names,
    )
    session_cache: dict[str, tuple[ContractAnalysisResult, AnalysisMetadata]] = st.session_state[
        "analysis_cache"
    ]

    # 1) SHA-256 oturum önbelleği kontrolü (0 API kotası)
    if cache_key in session_cache:
        result, metadata = analyze_contract_with_cache(
            file_bytes=file_bytes,
            mime_type=mime_type,
            role=role,
            cache=session_cache,
            filename=filename,
            api_key=api_key,
            model=model,
            custom_names=parsed_names,
        )
        st.session_state["active_result"] = result
        st.session_state["active_metadata"] = metadata
        return

    # 2) Anahtarsız demo önbelleği veya canlı ücretsiz Gemini API (3 adımlı st.status)
    is_keyless_demo = not api_key and sample_key is not None
    status_title = (
        "Örnek sözleşme analiz önbelleği yükleniyor..."
        if is_keyless_demo
        else "Sözleşme Gemini AI ile analiz ediliyor..."
    )
    demo_loader = (lambda: load_demo_cache(sample_key)) if sample_key is not None else None

    with st.status(status_title, expanded=True) as status:
        step_log: set[int] = set()

        def on_progress(step_no: int, message: str) -> None:
            if step_no not in step_log:
                step_log.add(step_no)
                st.write(message)

        try:
            result, metadata = analyze_contract_with_cache(
                file_bytes=file_bytes,
                mime_type=mime_type,
                role=role,
                cache=session_cache,
                filename=filename,
                api_key=api_key,
                model=model,
                custom_names=parsed_names,
                demo_cache_loader=demo_loader,
                progress_callback=on_progress,
            )
        except MissingApiKeyError as exc:
            status.update(label="API anahtarı gerekli", state="error", expanded=True)
            st.warning(sanitize_error_message(exc, user_api_key=api_key))
            return
        except QuotaExceededError as exc:
            status.update(label="Ücretsiz API kotasına ulaşıldı", state="error", expanded=True)
            st.error(sanitize_error_message(exc, user_api_key=api_key))
            return
        except ContractAnalysisError as exc:
            status.update(label="Analiz tamamlanamadı", state="error", expanded=True)
            st.error(sanitize_error_message(exc, user_api_key=api_key))
            return
        except Exception as exc:
            status.update(label="Beklenmeyen hata oluştu", state="error", expanded=True)
            st.error(sanitize_error_message(exc, user_api_key=api_key))
            return

        st.session_state["active_result"] = result
        st.session_state["active_metadata"] = metadata
        done_label = (
            "Örnek analiz hazır (API anahtarı gerekmeden gösterildi)"
            if metadata.from_demo_cache
            else "Analiz başarıyla tamamlandı!"
        )
        status.update(label=done_label, state="complete", expanded=False)


# ---------------------------------------------------------------------------
# Editoryal Görsel Bileşenler (XSS Korumalı)
# ---------------------------------------------------------------------------


def _render_hero_header(
    result: Optional[ContractAnalysisResult],
    metadata: Optional[AnalysisMetadata],
) -> None:
    tags: list[str] = [
        '<span class="kb-meta-tag">KATMAN: <strong>Free-Tier Only</strong></span>',
        f'<span class="kb-meta-tag">TARAF ROLÜ: <strong>{escape_ui_text(st.session_state["selected_role"])}</strong></span>',
    ]

    if metadata:
        tags.append(
            f'<span class="kb-meta-tag">MODEL: <strong>{escape_ui_text(metadata.model_used)}</strong></span>'
        )
        if metadata.from_demo_cache:
            tags.append(
                '<span class="kb-meta-tag kb-meta-tag-demo">'
                "HAZIR DEMO ÖNBELLEĞİ · 0 API KOTASI"
                "</span>"
            )
        elif metadata.from_cache:
            tags.append(
                '<span class="kb-meta-tag kb-meta-tag-cache">'
                "Önbellekten getirildi (API kotası kullanılmadı)"
                "</span>"
            )

    if result:
        tags.append(
            f'<span class="kb-meta-tag">BELGE: <strong>{escape_ui_text(result.document_type)}</strong></span>'
        )

    st.markdown(
        f"""
        <div class="kb-masthead">
            <div class="kb-kicker">
                <span class="kb-kicker-dot"></span>
                HUKUKİ ÖN İNCELEME &amp; SÖZLEŞME DENETİM MOTORU
            </div>
            <div class="kb-hero-title" role="heading" aria-level="1">
                Kırmızı Bayrak <span>— AI Sözleşme &amp; Evrak Risk Tarayıcısı</span>
            </div>
            <p class="kb-hero-sub">
                Kira kontratları, freelance hizmet sözleşmeleri ve abonelik koşullarındaki gizli tuzakları,
                tek taraflı fesih şartlarını ve yüksek cezai yaptırımları saniyeler içinde tespit edin.
            </p>
            <div class="kb-meta-strip">{''.join(tags)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_document_preview(
    file_bytes: bytes,
    mime_type: str,
    filename: str,
    metadata: Optional[AnalysisMetadata] = None,
) -> None:
    show_sanitized_hint = bool(
        metadata is not None
        and metadata.masking_mode == "local_text_masked"
        and metadata.was_sanitized
    )
    subline_html = (
        '<div class="kb-preview-notice-sub">'
        "Yapay zekaya gönderilen sansürlü metni sağ panelden doğrulayabilirsiniz."
        "</div>"
        if show_sanitized_hint
        else ""
    )

    st.markdown(
        f"""
        <div class="kb-preview-notice">
            <svg class="kb-preview-notice-icon" viewBox="0 0 24 24" fill="none"
                 stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                 stroke-linejoin="round" aria-hidden="true">
                <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z"/>
                <circle cx="12" cy="12" r="3"/>
            </svg>
            <div class="kb-preview-notice-text">
                <div class="kb-preview-notice-main">
                    <strong>Orijinal Belge Önizlemesi</strong> — Yalnızca ekranınızda görüntülenir
                </div>
                {subline_html}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    safe_name = escape_ui_text(filename or "Yüklenen Belge")
    safe_size = escape_ui_text(f"{len(file_bytes) / 1024:.0f} KB")
    st.markdown(
        f"""
        <div class="kb-doc-header">
            <span class="kb-doc-title">
                <span class="kb-kicker-dot"></span>
                Belge Önizleme · {safe_name}
            </span>
            <span class="kb-doc-size">{safe_size}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if mime_type == "application/pdf":
        try:
            page_images, total_pages = render_pdf_pages_to_png(file_bytes)
        except Exception:
            st.error("PDF sayfaları önizleme için oluşturulamadı. Dosya hasarlı olabilir.")
            return

        if not page_images:
            st.warning("PDF içinde görüntülenecek sayfa bulunamadı.")
            return

        view_mode = st.radio(
            "Önizleme Modu",
            options=["Sayfa Sayfa Gez", "Tüm Sayfaları Kaydır"],
            horizontal=True,
            label_visibility="collapsed",
        )

        if view_mode == "Sayfa Sayfa Gez":
            page_count = len(page_images)
            current_idx = min(int(st.session_state.get("pdf_page_index", 0)), page_count - 1)

            nav_c1, nav_c2, nav_c3 = st.columns([1, 2, 1])
            with nav_c1:
                if st.button("Önceki", disabled=current_idx <= 0, use_container_width=True):
                    current_idx = max(0, current_idx - 1)
                    st.session_state["pdf_page_index"] = current_idx
                    st.rerun()
            with nav_c2:
                selected_page = st.selectbox(
                    "Sayfa Seçin",
                    options=list(range(1, page_count + 1)),
                    index=current_idx,
                    format_func=lambda p: f"Sayfa {p} / {total_pages}",
                    label_visibility="collapsed",
                )
                if selected_page - 1 != current_idx:
                    st.session_state["pdf_page_index"] = selected_page - 1
                    current_idx = selected_page - 1
            with nav_c3:
                if st.button("Sonraki", disabled=current_idx >= page_count - 1, use_container_width=True):
                    current_idx = min(page_count - 1, current_idx + 1)
                    st.session_state["pdf_page_index"] = current_idx
                    st.rerun()

            st.image(
                page_images[current_idx],
                use_container_width=True,
            )
        else:
            scroll_box = st.container(height=760, border=True)
            with scroll_box:
                for img_bytes in page_images:
                    st.image(
                        img_bytes,
                        use_container_width=True,
                    )
            if total_pages > len(page_images):
                st.caption(
                    f"Performans için ilk {len(page_images)} sayfa önizlendi (Toplam {total_pages} sayfa)."
                )
    else:
        try:
            image = Image.open(io.BytesIO(file_bytes))
            st.image(image, use_container_width=True)
        except Exception:
            st.error("Görsel dosyası önizlenemedi.")


def _render_summary_card(
    result: ContractAnalysisResult,
    metadata: Optional[AnalysisMetadata],
) -> None:
    if metadata and metadata.was_truncated and metadata.original_page_count:
        st.warning(
            f"Bu PDF belgesi toplam **{metadata.original_page_count} sayfa**. "
            f"Ücretsiz API katmanı token limitini (TPM) korumak için yalnızca **ilk {MAX_PDF_PAGES} sayfa** "
            "analiz edildi."
        )

    score_color = escape_ui_text(result.score_color_hex)
    safe_grade = escape_ui_text(result.risk_grade_label)
    safe_summary = escape_ui_text(result.executive_summary)
    safe_score = escape_ui_text(result.safety_score)
    safe_high = escape_ui_text(result.high_risk_count)
    safe_medium = escape_ui_text(result.medium_risk_count)
    safe_low = escape_ui_text(result.low_risk_count)

    st.markdown(
        f"""
        <div class="kb-bento-card">
            <div class="kb-bento-grid">
                <div class="kb-score-hero" style="border-top: 2px solid {score_color};">
                    <div class="kb-kpi-head">GÜVENLİK SKORU</div>
                    <div class="kb-score-number" style="color: {score_color};">
                        {safe_score}<span class="kb-score-denom">/100</span>
                    </div>
                    <div class="kb-meter-track">
                        <div class="kb-meter-fill" style="width: {safe_score}%; background: {score_color};"></div>
                    </div>
                    <div class="kb-verdict-line" style="color: {score_color};">{safe_grade}</div>
                </div>
                <div class="kb-kpi-cell" style="border-top: 2px solid #DC2626;">
                    <div class="kb-kpi-head"><span class="kb-dot kb-dot-red"></span>YÜKSEK RİSK</div>
                    <div class="kb-kpi-count" style="color: #F87171;">{safe_high}</div>
                    <div class="kb-kpi-foot">Acil Revize</div>
                </div>
                <div class="kb-kpi-cell" style="border-top: 2px solid #D97706;">
                    <div class="kb-kpi-head"><span class="kb-dot kb-dot-amber"></span>DİKKAT</div>
                    <div class="kb-kpi-count" style="color: #FBBF24;">{safe_medium}</div>
                    <div class="kb-kpi-foot">Netleştirilmeli</div>
                </div>
                <div class="kb-kpi-cell" style="border-top: 2px solid #10B981;">
                    <div class="kb-kpi-head"><span class="kb-dot kb-dot-green"></span>STANDART</div>
                    <div class="kb-kpi-count" style="color: #34D399;">{safe_low}</div>
                    <div class="kb-kpi-foot">Dengeli Madde</div>
                </div>
            </div>
            <div class="kb-exec-brief">
                <div class="kb-exec-label">YÖNETİCİ ÖZETİ</div>
                <div class="kb-exec-text">{safe_summary}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_risk_clause_card(clause: RiskClause, index: int, expanded_default: bool) -> None:
    meta = RISK_METADATA[clause.risk_level]
    emoji = meta["emoji"]
    label_tr = meta["label_tr"]

    palette = {
        RiskLevel.HIGH: ("#DC2626", "#F87171", "rgba(220, 38, 38, 0.12)", "kb-dot-red", "kb-diff-before"),
        RiskLevel.MEDIUM: ("#D97706", "#FBBF24", "rgba(217, 119, 6, 0.12)", "kb-dot-amber", "kb-diff-before-medium"),
        RiskLevel.LOW: ("#10B981", "#34D399", "rgba(16, 185, 129, 0.12)", "kb-dot-green", "kb-diff-before-low"),
    }[clause.risk_level]
    border_hex, text_hex, bg_rgba, dot_cls, before_cls = palette

    header_label = f"{emoji}  {clause.clause_title}"
    if clause.page_or_section:
        header_label += f"  —  {clause.page_or_section}"

    before_title = (
        "− MEVCUT RİSKLİ İFADE (BELGEDEN ALINTI)"
        if clause.risk_level != RiskLevel.LOW
        else "· MEVCUT SÖZLEŞME İFADESİ (BELGEDEN ALINTI)"
    )

    safe_label = escape_ui_text(label_tr)
    safe_before_title = escape_ui_text(before_title)
    safe_loc = escape_ui_text(clause.page_or_section or f"Madde #{index}")
    safe_explanation = escape_ui_text(clause.risk_explanation)
    safe_quote = escape_ui_text(clause.exact_quote)
    safe_revision = escape_ui_text(clause.suggested_revision)

    with st.expander(header_label, expanded=expanded_default):
        st.markdown(
            f"""
            <div class="kb-clause-frame" style="border-left-color: {border_hex};">
                <div class="kb-clause-meta">
                    <span class="kb-severity-tag" style="color: {text_hex}; background: {bg_rgba}; border: 1px solid {border_hex};">
                        <span class="kb-dot {dot_cls}"></span>
                        {safe_label}
                    </span>
                    <span class="kb-loc-mono">{safe_loc}</span>
                </div>
                <div class="kb-impact-box">
                    <div class="kb-impact-label">SADE DİLLE RİSK DEĞERLENDİRMESİ</div>
                    {safe_explanation}
                </div>
                <div class="kb-diff-grid">
                    <div class="{before_cls}">
                        <div class="kb-diff-label" style="color: {text_hex};">{safe_before_title}</div>
                        <div class="kb-quote-body">“{safe_quote}”</div>
                    </div>
                    <div class="kb-diff-after">
                        <div class="kb-diff-label" style="color: #34D399;">+ ÖNERİLEN GÜVENLİ REVİZE</div>
                        <div class="kb-revise-body">{safe_revision}</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_privacy_shield(metadata: Optional[AnalysisMetadata]) -> None:
    """Yerel KVKK sansürleme durum kartını ve sansürlü metin doğrulama kutusunu çizer."""
    if metadata is None:
        return

    if metadata.masking_mode == "local_text_masked":
        if metadata.total_masked > 0:
            breakdown_str = format_masking_breakdown(metadata.masking_breakdown)
            safe_detail = escape_ui_text(breakdown_str)
            safe_total = escape_ui_text(metadata.total_masked)
            body_html = (
                f"<strong>Yerel KVKK Kalkanı Aktif:</strong> {safe_total} adet kişisel veri "
                f"({safe_detail}) yapay zekaya gönderilmeden önce cihazınızda sansürlendi."
            )
        else:
            body_html = (
                "<strong>Yerel KVKK Kalkanı Aktif:</strong> Belgede TCKN, IBAN veya telefon verisi "
                "tespit edilmedi."
            )

        st.markdown(
            f"""
            <div class="kb-shield-card">
                <div class="kb-shield-head" style="color: #34D399;">
                    <span class="kb-dot kb-dot-green"></span>
                    YEREL KVKK GİZLİLİK KALKANI · CİHAZ İÇİ SANSÜRLEME
                </div>
                <div class="kb-shield-body">{body_html}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if metadata.sanitized_text_preview:
            with st.expander("Yapay Zekaya Gönderilen Sansürlü Metni Doğrula", expanded=False):
                st.caption(
                    "Aşağıdaki metin yerel KVKK motorundan geçirildikten sonra Gemini API'ye "
                    "gönderilen birebir içeriktir; sol sütundaki kendi önizlemeniz orijinal haliyle korunur."
                )
                st.code(metadata.sanitized_text_preview, language="text", wrap_lines=True)
    else:
        st.markdown(
            """
            <div class="kb-shield-card-warn">
                <div class="kb-shield-head" style="color: #FBBF24;">
                    <span class="kb-dot kb-dot-amber"></span>
                    GÖRSEL BELGE MODU · YALNIZCA GEÇİCİ OTURUM BELLEĞİ
                </div>
                <div class="kb-shield-body">
                    <strong>Görsel Belge Modu:</strong> Resim veya taranmış PDF belgelerinde yerel metin
                    sansürü uygulanamaz. Bu analiz diske önbelleklenmeden yalnızca mevcut oturumunuzda işlendi.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_analysis_panel(
    result: ContractAnalysisResult,
    metadata: Optional[AnalysisMetadata],
) -> None:
    _render_summary_card(result, metadata)
    _render_privacy_shield(metadata)

    # --- 01 / Filtrelenebilir Risk Kartları ---
    st.markdown(
        f"""
        <div class="kb-section-head">
            <div class="kb-section-title" role="heading" aria-level="2">
                <span class="kb-section-index">01</span>Madde Bazlı Risk İncelemesi (Önce / Sonra)
            </div>
            <span class="kb-section-note">{escape_ui_text(result.total_clause_count)} madde tespit edildi</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    filter_options = [
        f"Tümü ({result.total_clause_count})",
        f"🔴 Yüksek ({result.high_risk_count})",
        f"🟡 Dikkat ({result.medium_risk_count})",
        f"🟢 Standart ({result.low_risk_count})",
    ]
    selected_filter = st.radio(
        "Risk Filtresi",
        options=filter_options,
        horizontal=True,
        label_visibility="collapsed",
    )

    if selected_filter.startswith("🔴"):
        filtered_clauses = [c for c in result.clauses if c.risk_level == RiskLevel.HIGH]
    elif selected_filter.startswith("🟡"):
        filtered_clauses = [c for c in result.clauses if c.risk_level == RiskLevel.MEDIUM]
    elif selected_filter.startswith("🟢"):
        filtered_clauses = [c for c in result.clauses if c.risk_level == RiskLevel.LOW]
    else:
        filtered_clauses = list(result.clauses)

    if not filtered_clauses:
        st.info("Seçilen risk kategorisinde madde bulunamadı.")
    else:
        for idx, clause in enumerate(filtered_clauses, start=1):
            expand_by_default = idx <= 2 and clause.risk_level == RiskLevel.HIGH
            _render_risk_clause_card(clause, idx, expanded_default=expand_by_default)

    # --- 02 / Karşı Tarafa Gönderilecek Hazır Revize Metni ---
    st.markdown(
        """
        <div class="kb-section-head">
            <div class="kb-section-title" role="heading" aria-level="2">
                <span class="kb-section-index">02</span>Karşı Tarafa Hazır Revize Talebi
            </div>
            <span class="kb-section-note">Sağ üstten tek tıkla kopyalayın</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_email, tab_whatsapp = st.tabs(["E-posta Taslağı", "WhatsApp / Kısa Mesaj"])
    with tab_email:
        st.code(result.revision_email_text, language="text", wrap_lines=True)
    with tab_whatsapp:
        st.code(result.revision_whatsapp_text, language="text", wrap_lines=True)

    # --- 03 / Türkçe PDF Rapor İndirme ---
    st.markdown(
        """
        <div class="kb-section-head">
            <div class="kb-section-title" role="heading" aria-level="2">
                <span class="kb-section-index">03</span>Türkçe PDF Risk Raporu
            </div>
            <span class="kb-section-note">DejaVuSans Unicode · Yazdırılabilir A4</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    doc_name = metadata.filename if metadata and metadata.filename else result.document_type
    pdf_bytes = generate_analysis_pdf(
        result,
        document_name=doc_name,
        model_used=metadata.model_used if metadata else None,
        was_truncated=metadata.was_truncated if metadata else False,
        original_page_count=metadata.original_page_count if metadata else None,
    )
    report_filename = f"kirmizi_bayrak_rapor_{_safe_filename_stem(doc_name)}.pdf"

    st.download_button(
        label="Türkçe PDF Raporunu İndir",
        data=pdf_bytes,
        file_name=report_filename,
        mime="application/pdf",
        type="primary",
        use_container_width=True,
    )


def _render_landing_canvas() -> None:
    """Belge yüklenmeden önce görünen editoryal karşılama ve tek tıkla demo alanı."""
    col1, col2, col3 = st.columns(3, gap="medium")
    with col1:
        st.markdown(
            """
            <div class="kb-step-card">
                <div class="kb-step-num">ADIM 01</div>
                <div class="kb-step-title" role="heading" aria-level="3">Belgeyi Yükle veya Demo Seç</div>
                <p class="kb-step-desc">
                    PDF ya da sözleşme fotoğrafını (PNG, JPG, WEBP) doğrudan yükleyin.
                    Kendi dosyanız olmadan da gerçek tuzak maddeler içeren örnek sözleşmelerle hemen test edin.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            """
            <div class="kb-step-card">
                <div class="kb-step-num">ADIM 02</div>
                <div class="kb-step-title" role="heading" aria-level="3">Taraf Rolüne Özel Denetim</div>
                <p class="kb-step-desc">
                    Kiracı, Ev Sahibi, Freelancer, Hizmet Alan veya Genel Tüketici rolünü belirleyin.
                    Gemini çok modlu analiz motoru her maddeyi sizin hukuki menfaatiniz açısından tarar.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col3:
        st.markdown(
            """
            <div class="kb-step-card">
                <div class="kb-step-num">ADIM 03</div>
                <div class="kb-step-title" role="heading" aria-level="3">Önce / Sonra Revize &amp; PDF Rapor</div>
                <p class="kb-step-desc">
                    Riskli ifadeleri güvenli alternatifleriyle yan yana karşılaştırın, karşı tarafa hazır
                    e-posta/WhatsApp metnini kopyalayın ve yazdırılabilir Türkçe PDF raporu indirin.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        """
        <div class="kb-demo-showcase">
            <div class="kb-kicker" style="margin-bottom:0.25rem;">
                <span class="kb-kicker-dot"></span>TEK TIKLA CANLI &amp; ÇEVRİMDIŞI DEMO
            </div>
            <div style="font-size:1.05rem;font-weight:700;letter-spacing:-0.015em;color:#F3F4F6;">
                Gerçekçi Tuzak Maddeler İçeren Örnek Sözleşmeleri Şimdi İnceleyin
            </div>
            <div class="kb-demo-card-meta">
                Her iki örnek belge de yasal teamüllere aykırı kırmızı bayraklar, belirsiz sarı maddeler ve dengeli yeşil maddeler içerir.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    demo_c1, demo_c2 = st.columns(2, gap="medium")
    with demo_c1:
        if st.button(
            "Örnek Kira Sözleşmesini Test Et",
            key="landing_demo_kira",
            type="primary",
            use_container_width=True,
        ):
            pdf_bytes, fname, default_role = load_sample_pdf_bytes("kira")
            demo_role = map_role_to_display_option(default_role)
            st.session_state["selected_role_option"] = demo_role
            st.session_state["selected_role"] = demo_role
            _run_analysis_pipeline(
                pdf_bytes,
                "application/pdf",
                fname,
                demo_role,
                st.session_state["selected_model"],
                sample_key="kira",
            )
            st.rerun()
        st.caption("Konut Kira Sözleşmesi · 2 Sayfa · Varsayılan Rol: Kiracı")
    with demo_c2:
        if st.button(
            "Örnek Freelance Hizmet Sözleşmesini Test Et",
            key="landing_demo_freelance",
            type="primary",
            use_container_width=True,
        ):
            pdf_bytes, fname, default_role = load_sample_pdf_bytes("freelance")
            demo_role = map_role_to_display_option(default_role)
            st.session_state["selected_role_option"] = demo_role
            st.session_state["selected_role"] = demo_role
            _run_analysis_pipeline(
                pdf_bytes,
                "application/pdf",
                fname,
                demo_role,
                st.session_state["selected_model"],
                sample_key="freelance",
            )
            st.rerun()
        st.caption("Yazılım & UI/UX Hizmet Sözleşmesi · 2 Sayfa · Varsayılan Rol: Freelancer")


# ---------------------------------------------------------------------------
# Ana Uygulama Akışı
# ---------------------------------------------------------------------------


def main() -> None:
    _init_session_state()

    # --- SOL KENAR ÇUBUĞU (Kontrol Merkezi) ---
    with st.sidebar:
        st.markdown(
            """
            <div class="kb-sidebar-brand">
                <span class="kb-sidebar-brand-title">
                    <span class="kb-sidebar-brand-mark"></span>
                    Kırmızı Bayrak
                </span>
                <span class="kb-sidebar-version">FREE-TIER</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # 1) Kullanıcı Rolü ve Model Seçimi
        st.markdown('<div class="kb-sidebar-section-label">01 / Analiz Profili</div>', unsafe_allow_html=True)
        role_options = list(CATEGORIZED_ROLES)
        current_option = map_role_to_display_option(
            st.session_state.get("selected_role_option", CATEGORIZED_ROLES[0])
        )
        role_index = role_options.index(current_option) if current_option in role_options else 0
        chosen_option = st.selectbox(
            "Sözleşmedeki Rolünüz",
            options=role_options,
            index=role_index,
            help="Analiz, seçtiğiniz tarafın haklarını ve uzmanlık risklerini koruyacak şekilde yapılır.",
        )
        st.session_state["selected_role_option"] = chosen_option

        if chosen_option == CUSTOM_ROLE_OPTION:
            custom_role_val = st.text_input(
                "Özel Rolünüz",
                value=str(st.session_state.get("custom_role_text", "")),
                placeholder="Örn: Yazılım Lisans Alan, Araç Kiralayan, Eser Sahibi...",
                label_visibility="collapsed",
                key="custom_role_input",
            )
            cleaned_custom = custom_role_val.strip()
            st.session_state["custom_role_text"] = cleaned_custom
            chosen_role = cleaned_custom if cleaned_custom else "Özel Rol"
        else:
            chosen_role = chosen_option

        st.session_state["selected_role"] = chosen_role

        # 2) Sıfır Maliyet Ücretsiz Katman Model Seçici (Whitelist)
        model_ids = list(FREE_TIER_MODELS.keys())
        current_model = st.session_state.get("selected_model", DEFAULT_MODEL)
        model_index = model_ids.index(current_model) if current_model in model_ids else 0
        chosen_model = st.selectbox(
            "Ücretsiz Katman AI Modeli",
            options=model_ids,
            index=model_index,
            format_func=lambda m: FREE_TIER_MODELS[m]["label"],
            help="Sıfır maliyet koruması gereği yalnızca Google AI Studio Free Tier modelleri listelenir.",
        )
        st.session_state["selected_model"] = chosen_model
        st.caption(FREE_TIER_MODELS[chosen_model]["quota_note"])

        # 3) Dosya Yükleme + Gizlilik Notu
        st.markdown('<div class="kb-sidebar-section-label">02 / Belge Yükleme</div>', unsafe_allow_html=True)
        uploaded_file = st.file_uploader(
            "Sözleşme PDF veya Fotoğrafı",
            type=["pdf", "png", "jpg", "jpeg", "webp"],
            help="PDF (≤ 20 MB, ilk 15 sayfa analiz edilir) veya PNG/JPG/WEBP (≤ 15 MB).",
        )
        custom_names_input = st.text_input(
            "İsteğe Bağlı: Sansürlenecek İsim / Şirket Unvanı",
            value=str(st.session_state.get("custom_mask_names", "")),
            placeholder="Örn: Ahmet Yılmaz, ABC İnşaat Ltd.",
            help="Virgülle ayırarak yazdığınız ad/soyad ve şirket unvanları yapay zekaya gitmeden yerel olarak gizlenir.",
            key="custom_mask_names_input",
        )
        st.session_state["custom_mask_names"] = custom_names_input.strip()
        st.markdown(
            """
            <div class="kb-privacy-note">
                <strong>Gizlilik Notu:</strong> Ücretsiz API katmanı kullanılırken T.C. kimlik,
                telefon veya açık adres içeren gerçek belgeler yerine kişisel bilgileri gizlenmiş
                evrakları veya örnek sözleşmeleri kullanın.
            </div>
            """,
            unsafe_allow_html=True,
        )

        if uploaded_file is not None:
            if st.button("Yüklenen Belgeyi Analiz Et", type="primary", use_container_width=True):
                raw_bytes = uploaded_file.getvalue()
                mime = normalize_mime_type(uploaded_file.type, uploaded_file.name)
                _run_analysis_pipeline(
                    raw_bytes,
                    mime,
                    uploaded_file.name,
                    chosen_role,
                    chosen_model,
                    sample_key=None,
                    custom_names=custom_names_input,
                )
                st.rerun()

        # 4) Tek Tıkla Demo Butonları (Anahtarsız da Çalışır)
        st.markdown('<div class="kb-sidebar-section-label">03 / Tek Tıkla Demo</div>', unsafe_allow_html=True)
        if st.button(
            "Örnek Kira Sözleşmesini Test Et",
            key="sidebar_demo_kira",
            use_container_width=True,
        ):
            pdf_bytes, fname, default_role = load_sample_pdf_bytes("kira")
            demo_role = map_role_to_display_option(default_role)
            st.session_state["selected_role_option"] = demo_role
            st.session_state["selected_role"] = demo_role
            _run_analysis_pipeline(
                pdf_bytes,
                "application/pdf",
                fname,
                demo_role,
                chosen_model,
                sample_key="kira",
            )
            st.rerun()

        if st.button(
            "Örnek Freelance Hizmet Sözleşmesini Test Et",
            key="sidebar_demo_freelance",
            use_container_width=True,
        ):
            pdf_bytes, fname, default_role = load_sample_pdf_bytes("freelance")
            demo_role = map_role_to_display_option(default_role)
            st.session_state["selected_role_option"] = demo_role
            st.session_state["selected_role"] = demo_role
            _run_analysis_pipeline(
                pdf_bytes,
                "application/pdf",
                fname,
                demo_role,
                chosen_model,
                sample_key="freelance",
            )
            st.rerun()

        # 5) Ücretsiz API Anahtarı Bölümü + Rehber
        st.markdown('<div class="kb-sidebar-section-label">04 / Google AI Studio API</div>', unsafe_allow_html=True)
        st.session_state["sidebar_api_key"] = str(
            st.session_state.get("sidebar_api_key_input", st.session_state.get("sidebar_api_key", ""))
        ).strip()

        active_key, key_source = _get_configured_api_key()
        if active_key:
            if key_source == ".env":
                st.success("API anahtarı .env dosyasından aktif edildi")
            else:
                st.success(f"Canlı API aktif ({key_source})")
        else:
            st.info("Anahtar girilmedi — Demo butonları hazır önbellekle 0 maliyetle çalışır.")

        entered_key = st.text_input(
            "GEMINI_API_KEY (İsteğe Bağlı)",
            key="sidebar_api_key_input",
            type="password",
            placeholder="AIza...",
            help="Kendi belgelerinizi canlı analiz etmek için ücretsiz Google AI Studio anahtarınızı girin.",
        )
        st.session_state["sidebar_api_key"] = entered_key.strip()

        st.markdown(
            """
            <div class="kb-key-trust-note">
                Anahtarınız sunucuya veya diske kaydedilmez; yalnızca mevcut tarayıcı oturumunuzda
                tutulur ve sayfayı kapattığınızda otomatik silinir.
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.session_state.get("sidebar_api_key"):
            st.button(
                "Anahtarı Oturumdan Sil",
                key="clear_sidebar_api_key_btn",
                on_click=_clear_sidebar_api_key,
                use_container_width=True,
            )
        elif st.session_state.get("sidebar_api_key_cleared"):
            st.caption("✓ API anahtarı tarayıcı oturumundan temizlendi.")
            st.session_state["sidebar_api_key_cleared"] = False

        st.markdown(
            """
            <div class="kb-key-guide">
                <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener noreferrer">
                    Google AI Studio API Anahtarı Al →
                </a><br/>
                Kredi kartı gerekmeden 30 saniyede ücretsiz anahtar alabilirsiniz.
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Aktif belgeyi farklı rol veya modelle yeniden analiz etme kolaylığı
        if st.session_state.get("active_file_bytes") is not None:
            st.markdown('<div class="kb-sidebar-section-label">Yeniden Değerlendir</div>', unsafe_allow_html=True)
            if st.button("Seçili Rol / Modelle Yeniden Tara", use_container_width=True):
                _run_analysis_pipeline(
                    st.session_state["active_file_bytes"],
                    st.session_state["active_mime_type"],
                    st.session_state["active_filename"],
                    chosen_role,
                    chosen_model,
                    sample_key=st.session_state.get("active_sample_key"),
                    custom_names=custom_names_input,
                )
                st.rerun()

    # --- ANA İÇERİK ALANI ---
    active_result: Optional[ContractAnalysisResult] = st.session_state.get("active_result")
    active_metadata: Optional[AnalysisMetadata] = st.session_state.get("active_metadata")
    active_bytes: Optional[bytes] = st.session_state.get("active_file_bytes")

    _render_hero_header(active_result, active_metadata)

    if active_bytes is not None and active_result is not None:
        left_col, right_col = st.columns([0.45, 0.55], gap="large")
        with left_col:
            _render_document_preview(
                active_bytes,
                st.session_state["active_mime_type"],
                st.session_state["active_filename"],
                metadata=active_metadata,
            )
        with right_col:
            _render_analysis_panel(active_result, active_metadata)
    else:
        _render_landing_canvas()

    # --- ZORUNLU YASAL UYARI BANDI VE GELİŞTİRİCİ İMZASI ---
    st.markdown(
        f"""
        <div class="kb-disclaimer">
            <span class="kb-disclaimer-tag">Yasal Uyarı</span>
            <span>{escape_ui_text(DISCLAIMER_TEXT)}</span>
        </div>
        <footer class="kb-author-footer">
            Tasarım ve Geliştirme: Ahmet Enes Kıral &bull; &copy; 2026 Tüm Hakları Saklıdır
        </footer>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
