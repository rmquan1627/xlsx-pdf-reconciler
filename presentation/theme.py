from __future__ import annotations

import streamlit as st


def inject_clean_theme() -> None:
    """Apply the clean neutral/green visual system."""
    st.markdown("""
    <style>
      :root { --mt-ink:#202522; --mt-muted:#68716b; --mt-line:#e6e9e5; --mt-green:#245b46; --mt-soft:#f4f7f4; }
      html, body, [class*="css"] { font-family:'Aptos','Segoe UI',Arial,sans-serif; }
      .stApp { background:#fbfcfa; color:var(--mt-ink); }
      [data-testid="stHeader"] { background:rgba(251,252,250,.92); }
      [data-testid="stMainBlockContainer"] { max-width:1180px; padding-top:2.2rem; padding-bottom:4rem; }
      h1 { letter-spacing:-.045em; font-weight:700; color:#202a24; }
      h2,h3 { letter-spacing:-.025em; color:#26342c; }
      [data-testid="stMetric"] { background:white; border:1px solid var(--mt-line); padding:16px 18px; border-radius:14px; }
      [data-testid="stFileUploader"] section { background:white; border:1px dashed #bdc9bf; border-radius:14px; }
      [data-testid="stDataFrame"] { border:1px solid var(--mt-line); border-radius:12px; overflow:hidden; }
      .stButton > button, .stDownloadButton > button { border-radius:10px; min-height:2.8rem; font-weight:600; }
      .stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] { background:#245b46; border-color:#245b46; }
      div[data-testid="stExpander"] { border:1px solid var(--mt-line); border-radius:12px; background:white; }
      div[data-testid="stAlert"] { border-radius:12px; }
      .mt-eyebrow { color:#47735c; font-size:.76rem; font-weight:700; letter-spacing:.12em; text-transform:uppercase; }
      .mt-lead { color:#657169; font-size:1.02rem; line-height:1.7; max-width:780px; }
      .mt-card { background:white; border:1px solid #e6eae5; border-radius:16px; padding:22px 24px; margin:.5rem 0 1rem; }
      .mt-step { display:inline-block; color:#245b46; background:#eaf2ec; border-radius:999px; padding:5px 11px; font-size:.78rem; font-weight:700; }
      .mt-small { color:#68716b; font-size:.9rem; line-height:1.65; }
      @media (max-width: 700px) { [data-testid="stMainBlockContainer"] { padding:1.1rem 1rem 3rem; } }
    </style>
    """, unsafe_allow_html=True)
