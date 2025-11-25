import streamlit as st
import numpy as np
import pandas as pd

# -----------------------------
# Basic helpers
# -----------------------------

def init_session_state():
    if "requested_modules" not in st.session_state:
        st.session_state.requested_modules = set()
    if "vote" not in st.session_state:
        st.session_state.vote = None
    if "reasoning" not in st.session_state:
        st.session_state.reasoning = ""
    if "assumed_wti" not in st.session_state:
        st.session_state.assumed_wti = 80


def compute_cash_flows(
    wti_price: float,
    discount_rate: float = 0.10,
    decline_rate: float = 0.08,
    base_ebitdax_80: float = 1.30,
    fcf_conversion: float = 0.80,
    include_synergies: bool = True,
    synergy_per_year: float = 0.05,
    years: int = 10,
    initial_investment: float = 5.0,
):
    """
    Returns dict with yearly FCFs, PVs, cumulative PV, NPV and a simple IRR approximation.
    All values in $ billions.
    """
    beta = 0.85
    scale = (wti_price / 80.0) ** beta
    ebitdax_year1 = base_ebitdax_80 * scale

    fcf_year1 = ebitdax_year1 * fcf_conversion
    if include_synergies:
        fcf_year1 += synergy_per_year  # add synergy as extra FCF

    years_list = list(range(1, years + 1))
    fcfs = [fcf_year1 * ((1 - decline_rate) ** (t - 1)) for t in years_list]
    pvs = [fcfs[t - 1] / ((1 + discount_rate) ** t) for t in years_list]
    cum_pvs = np.cumsum(pvs)
    npv = sum(pvs) - initial_investment

    # Simple IRR via bisection
    def npv_at_rate(rate):
        return sum(cf / ((1 + rate) ** t) for t, cf in zip(years_list, fcfs)) - initial_investment

    low, high = 0.0, 0.5  # 0–50% IRR search range
    for _ in range(60):
        mid = 0.5 * (low + high)
        val = npv_at_rate(mid)
        if val > 0:
            low = mid
        else:
            high = mid
    irr_est = mid

    df = pd.DataFrame(
        {
            "Year": years_list,
            "Free Cash Flow ($B)": fcfs,
            "Present Value ($B)": pvs,
            "Cumulative PV ($B)": cum_pvs,
        }
    )

    return {
        "table": df,
        "NPV": npv,
        "IRR": irr_est,
        "ebitdax_year1": ebitdax_year1,
        "fcf_year1": fcf_year1,
    }


# -----------------------------
# UI sections
# -----------------------------

def sidebar_navigation():
    st.sidebar.title("Devon–Grayson Mill Exercise")
    st.sidebar.markdown("**Choose Phase**")
    return st.sidebar.radio(
        "Phase",
        [
            "1️⃣ Briefing & Data Requests",
            "2️⃣ Valuation Lab",
            "3️⃣ Strategic Rating",
            "4️⃣ Vote & Debrief",
        ],
    )


def section_briefing():
    st.title("Phase 1 – Initial Briefing & Data Requests")

    st.subheader("Deal Overview (Limited Information)")
    st.markdown(
        """
**Devon Energy** is considering the acquisition of **Grayson Mill’s Williston Basin assets**.

**Headline terms:**
- Purchase price: **$5.0 B** (≈ 65% cash, 35% stock)
- Production: **~100,000 boe/d** (~55% oil)
- Acreage: **~307,000 net acres**
- Devon guidance: **<4× EBITDAX** and **~15% FCF yield at $80 WTI**
- Includes **owned midstream** infrastructure

You are sitting on Devon’s **Capital Committee**.  
Your task is to decide whether to **recommend approving** this acquisition.
        """
    )

    st.markdown("---")
    st.subheader("Request Additional Data (choose up to 3 modules)")

    modules = {
        "financials": "Financial Valuation Data",
        "peers": "Peer Comparable Transactions",
        "market": "WTI History & Market Context",
        "strategic": "Strategic Fit & Synergies",
        "capital": "Capital Structure Impact",
        "ops": "Operational Details & Risks",
    }

    # Show current count
    st.info(
        f"You have opened **{len(st.session_state.requested_modules)} / 3** data modules."
    )

    cols = st.columns(3)
    for i, (key, label) in enumerate(modules.items()):
        with cols[i % 3]:
            if st.button(label, key=f"btn_{key}"):
                if key not in st.session_state.requested_modules:
                    if len(st.session_state.requested_modules) < 3:
                        st.session_state.requested_modules.add(key)
                    else:
                        st.warning(
                            "You have reached the limit of 3 modules. "
                            "Use the sidebar to move to Phase 2."
                        )

    # Show data for requested modules
    if st.session_state.requested_modules:
        st.markdown("### Data you have unlocked:")
    else:
        st.markdown("_No extra data unlocked yet._")

    if "financials" in st.session_state.requested_modules:
        st.markdown("#### Financial Valuation Data")
        st.write(
            pd.DataFrame(
                [
                    ["Purchase price (EV)", "$5.0 B"],
                    ["Base-year EBITDAX (@ $80 WTI)", "$1.30 B (implied)"],
                    ["FCF conversion (EBITDAX → FCF)", "80%"],
                    ["Net decline (after new capex)", "8% per year"],
                    ["Discount rate (company hurdle)", "10% nominal"],
                ],
                columns=["Metric", "Value"],
            )
        )

    if "peers" in st.session_state.requested_modules:
        st.markdown("#### Peer Comparable Transactions")
        peers_df = pd.DataFrame(
            [
                ["Chord Energy – Enerplus", "Williston", 11.0, "~4.5×", "Scale & synergies"],
                ["Oxy – CrownRock", "Permian", 12.0, "~4.0×", "Premium core inventory"],
                ["Diamondback – Endeavor", "Permian", 26.0, "~3.5×", "Largest Permian independent"],
                ["APA – Callon", "Permian", 4.5, "~4.0× (est.)", "Consolidation"],
            ],
            columns=["Deal", "Basin", "EV ($B)", "EV/EBITDAX", "Rationale"],
        )
        st.dataframe(peers_df, use_container_width=True)

    if "market" in st.session_state.requested_modules:
        st.markdown("#### WTI History & Volatility (2015–2024)")
        wti_df = pd.DataFrame(
            [
                [2015, 48.7, 61, 37],
                [2016, 43.3, 54, 27],
                [2018, 64.9, 76, 43],
                [2020, 39.2, 53, 21],
                [2022, 94.9, 122, 71],
                [2024, 79.4, 91, 70],
            ],
            columns=["Year", "Avg WTI ($/bbl)", "High", "Low"],
        )
        st.dataframe(wti_df, use_container_width=True)
        st.caption("Subset of years illustrating range and volatility.")

    if "strategic" in st.session_state.requested_modules:
        st.markdown("#### Strategic Fit & Synergies")
        st.markdown(
            """
- Williston production for Devon rises from **~50 kboe/d** to **~150 kboe/d**.
- Adds **~500 gross locations** and **~300 refrac candidates** (~10 years of inventory at a 3-rig pace).
- Owned midstream contributes **> $125 MM per year in EBITDAX**.
- Management guides to **~$50 MM per year** in operating / marketing synergies.
            """
        )

    if "capital" in st.session_state.requested_modules:
        st.markdown("#### Capital Structure Impact")
        st.markdown(
            """
- Funding mix: **$3.25 B cash** + **$1.75 B stock (≈37M shares)**.
- Devon targets **~1.0× net debt / EBITDAX** pro forma.
- Company maintains a sizable **share repurchase** program and base dividend.
            """
        )

    if "ops" in st.session_state.requested_modules:
        st.markdown("#### Operational Details & Risks")
        st.markdown(
            """
- Basin: **Williston/Bakken**, a more mature shale play than the Permian.
- Decline rates are moderate; refracs can unlock additional volumes at lower cost.
- Regulatory risk: flaring restrictions, water disposal constraints, and ESG scrutiny.
            """
        )

    st.markdown("---")
    st.markdown(
        "Use the **sidebar** to move to Phase 2 (Valuation Lab) once "
        "you’re satisfied with the data you’ve opened."
    )


def section_valuation():
    st.title("Phase 2 – Valuation Lab")

    st.markdown(
        """
Use this lab to test whether the Grayson Mill acquisition **creates value** under your
assumptions about oil prices and discount rate.
"""
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        wti = st.slider("WTI price assumption ($/bbl)", min_value=60, max_value=100, value=80, step=2)
    with col2:
        dr = st.selectbox("Discount rate", options=[0.08, 0.10, 0.12], format_func=lambda x: f"{int(x*100)}%")
    with col3:
        include_synergies = st.checkbox("Include $50 MM/yr synergies", value=True)

    st.session_state.assumed_wti = wti

    result = compute_cash_flows(
        wti_price=wti,
        discount_rate=dr,
        include_synergies=include_synergies,
    )

    st.subheader("Key Outputs (10-year horizon, no terminal value)")
    colA, colB, colC = st.columns(3)
    with colA:
        st.metric("Year 1 EBITDAX ($B)", f"{result['ebitdax_year1']:.2f}")
    with colB:
        st.metric("Year 1 FCF ($B)", f"{result['fcf_year1']:.2f}")
    with colC:
        st.metric("NPV ($B)", f"{result['NPV']:.2f}")

    st.metric("IRR (approx)", f"{result['IRR']*100:.1f}%")

    st.markdown("##### Cash Flow Table")
    st.dataframe(result["table"], use_container_width=True)

    st.markdown("##### Cumulative Discounted Cash Flow")
    st.line_chart(
        result["table"].set_index("Year")["Cumulative PV ($B)"],
        height=250,
    )

    st.caption(
        "Note: NPV is computed relative to an initial $5.0 B investment. "
        "IRR is a numerical approximation via bisection."
    )


def section_strategic_rating():
    st.title("Phase 3 – Strategic Rating")

    st.markdown(
        """
Now rate the **strategic attractiveness** of the acquisition.  
Assign scores from **1 (poor)** to **5 (excellent)** for each criterion, and the app will
compute an overall strategic score.
"""
    )

    criteria = [
        "Portfolio fit (multi-basin balance)",
        "Basin quality (Williston vs. Permian)",
        "Cost structure & midstream advantage",
        "Synergy credibility",
        "ESG / regulatory risk profile",
        "Long-term optionality & inventory depth",
    ]

    weights = {
        "Portfolio fit (multi-basin balance)": 0.2,
        "Basin quality (Williston vs. Permian)": 0.2,
        "Cost structure & midstream advantage": 0.2,
        "Synergy credibility": 0.15,
        "ESG / regulatory risk profile": 0.1,
        "Long-term optionality & inventory depth": 0.15,
    }

    scores = {}
    total = 0
    weight_sum = 0

    for c in criteria:
        score = st.slider(c, min_value=1, max_value=5, value=3, step=1)
        scores[c] = score
        total += score * weights[c]
        weight_sum += weights[c]

    strategic_score = total / weight_sum if weight_sum > 0 else 0

    st.markdown("---")
    st.subheader(f"Overall Strategic Score: **{strategic_score:.1f} / 5.0**")

    st.caption(
        "This score is purely a teaching aid; encourage students to explain why they assigned each rating."
    )


def section_vote():
    st.title("Phase 4 – Committee Vote & Debrief")

    st.markdown(
        """
You’ve seen the financials and the strategic context.  
Now act as Devon’s Capital Committee and **record your decision**.
"""
    )

    st.subheader("Decision")

    vote = st.radio(
        "Do you recommend approving the Grayson Mill acquisition?",
        options=[
            "Approve",
            "Reject",
            "Approve with conditions",
        ],
    )
    st.session_state.vote = vote

    st.subheader("Your Reasoning")
    reasoning = st.text_area(
        "Summarize your reasoning (key assumptions, risks, and strategic arguments):",
        value=st.session_state.reasoning,
        height=200,
    )
    st.session_state.reasoning = reasoning

    assumed_wti = st.number_input(
        "What long-term WTI price ($/bbl) are you implicitly assuming?",
        min_value=40,
        max_value=120,
        value=int(st.session_state.assumed_wti),
        step=1,
    )

    st.markdown("---")
    st.write("### Your Recorded Recommendation")
    st.write(f"- **Decision:** {st.session_state.vote}")
    st.write(f"- **Assumed long-term WTI:** ${assumed_wti}/bbl")
    st.write("- **Key reasoning:**")
    st.write(st.session_state.reasoning)

    st.info(
        "In a real class, you could export these responses or have each team submit a PDF / LMS upload."
    )


# -----------------------------
# Main app
# -----------------------------

def main():
    st.set_page_config(page_title="Devon–Grayson Mill Decision Exercise", layout="wide")
    init_session_state()
    phase = sidebar_navigation()

    if phase.startswith("1️⃣"):
        section_briefing()
    elif phase.startswith("2️⃣"):
        section_valuation()
    elif phase.startswith("3️⃣"):
        section_strategic_rating()
    elif phase.startswith("4️⃣"):
        section_vote()


if __name__ == "__main__":
    main()
