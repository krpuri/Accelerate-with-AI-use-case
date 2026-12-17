"""Brand palette and header banner for the Streamlit UI.

Split out of streamlit_app.py so the visual identity (colors, logo mark,
tagline) can be reviewed and adjusted independently of the pipeline logic.
"""

import streamlit as st

# Brand palette for the studio UI. Centralised here so the header, stepper and
# audit panel all pull from the same source instead of hard-coded hex values
# scattered across each block.
BRAND = {
    "green": "#86BC25",
    "green_bright": "#86EB22",
    "black": "#111827",
    "charcoal": "#F3F4F6",
    "surface": "#FFFFFF",
    "text": "#111827",
    "text_muted": "#4B5563",
    "danger": "#DA291C",
    "warning": "#E8A317",
    "info": "#00A3E0",
}


def render_brand_header() -> None:
    # Lightweight wordmark + tagline banner so the studio reads as a
    # Deloitte-branded surface rather than a generic Streamlit template.
    st.markdown(
        f"""
        <style>
        .dgs-brandbar {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            width: min(100%, 980px);
            max-width: calc(100% - 2rem);
            box-sizing: border-box;
            padding: 0.6rem 1rem;
            margin: 0 auto 0.6rem auto;
            border-radius: 12px;
            background: {BRAND["surface"]};
            border: 1px solid rgba(134, 188, 37, 0.24);
            border-bottom: 4px solid {BRAND["green"]};
            box-shadow: 0 6px 18px rgba(17, 24, 39, 0.04);
            overflow: visible;
            white-space: normal;
            flex-wrap: wrap;
            gap: 0.45rem;
        }}
        .dgs-brandbar-mark {{
            display: flex;
            align-items: center;
            gap: 0.6rem;
        }}
        .dgs-brandbar-word {{
            font-size: 1.1rem;
            font-weight: 700;
            color: {BRAND["text"]};
            letter-spacing: 0.01em;
            white-space: normal;
            overflow: visible;
        }}
        .dgs-brandbar-dot {{
            color: {BRAND["green_bright"]};
        }}
        .dgs-brandbar-tagline {{
            font-style: italic;
            font-size: 0.76rem;
            color: {BRAND["green_bright"]};
            font-weight: 600;
        }}
        </style>
        <div class="dgs-brandbar">
            <div class="dgs-brandbar-mark">
                <svg width="30" height="30" viewBox="0 0 30 30" xmlns="http://www.w3.org/2000/svg">
                    <circle cx="15" cy="15" r="13" fill="none" stroke="{BRAND['green']}" stroke-width="1.4" opacity="0.55"/>
                    <circle cx="15" cy="15" r="8" fill="none" stroke="{BRAND['green_bright']}" stroke-width="1.4" opacity="0.75"/>
                    <circle cx="15" cy="15" r="3" fill="{BRAND['green_bright']}"/>
                </svg>
                <span class="dgs-brandbar-word">Deloitte<span class="dgs-brandbar-dot">.</span></span>
            </div>
            <span class="dgs-brandbar-tagline">Together makes progress</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
