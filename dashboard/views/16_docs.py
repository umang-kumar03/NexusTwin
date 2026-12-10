import json

import pandas as pd
import plotly.express as px
import streamlit as st
from components.core import ROOT, get_platform, page_header, show

from omnitwin.forecasting.research import evaluate_monthly, read_demand_csv

p = get_platform()
page_header("Research & Documentation", "Architecture, methodology, research, datasets, evaluation and limitations.")
about, datasets, library = st.tabs(["About NexusTwin", "Datasets & uploads", "Research library"])
report = ROOT / "reports" / "real_data"
evidence_file = report / "experiments.json"
evidence = json.loads(evidence_file.read_text()) if evidence_file.exists() else {}
with about:
    st.markdown("### Operations decisions under uncertainty")
    st.write(
        "NexusTwin, developed by Umang Kumar, supports demand planning, inventory availability, delivery risk "
        "and business decisions. It combines forecasts, paired scenario simulation and human-governed recommendations."
    )
    st.link_button("GitHub repository", "https://github.com/umang-kumar03/NexusTwin")
    st.markdown("#### Architecture and research")
    st.write(
        "Validated data powers the Python platform facade, which connects Streamlit and FastAPI to "
        "LightGBM, scikit-learn, SimPy, NetworkX and OR-Tools. SQLAlchemy supports SQLite and PostgreSQL "
        "for analytical tables. The twin uses paired Monte Carlo runs with common random numbers. "
        "Agents propose decisions through audited tools and require human approval before sandbox execution."
    )
    cards = st.columns(3)
    cards[0].metric("Real datasets evaluated", len(evidence))
    cards[1].metric("Active orders", f"{len(p.data.orders):,}")
    cards[2].metric("Department views", 6)
    st.caption(f"Active data provenance: {p.data.provenance.value}")
    if evidence:
        olist = evidence["olist"]
        retail = evidence["us_retail"]
        st.markdown("#### Models and independent evaluation")
        st.write(
            f"Brazilian Olist: {olist['table_rows']['orders']:,} orders across "
            f"{len(olist['table_rows'])} tables. U.S. retail sales: {retail['observations']:,} monthly observations."
        )
        st.dataframe(pd.DataFrame(olist["forecasts"]), width="stretch", hide_index=True)
        st.dataframe(pd.DataFrame(retail["metrics"]), width="stretch", hide_index=True)
        delay = olist["training"]["delivery_delay"]["metrics"]
        warning = olist["training"]["crisis_early_warning"]["metrics"]
        st.write(
            f"Olist delivery classifier: AUC {delay['auc']:.3f}, Brier {delay['brier']:.4f} "
            f"(baseline {delay['brier_baseline']:.4f}). Simulated crisis classifier: AUC {warning['auc']:.3f}."
        )
    st.markdown("#### Limitations and roadmap")
    st.write(
        "Enterprise financial and capacity inputs include assumptions. Simulation outcomes and crisis histories "
        "are synthetic. The roadmap prioritizes stronger identity controls, live calibration and licensed "
        "dataset expansion."
    )
    st.caption("Open the Research library for references, methodology, limitations and reproduction details.")

with datasets:
    st.write("Choose synthetic or Olist enterprise data from the sidebar. Demand-series research runs separately.")
    sources = ["Upload monthly demand CSV"]
    if evidence:
        sources.insert(0, "U.S. retail sales benchmark")
    study = st.selectbox("Forecast dataset", sources)
    if study == "U.S. retail sales benchmark":
        predictions = pd.read_csv(report / "us_retail_predictions.csv", parse_dates=["date"]).set_index("date")
        st.caption("Observed U.S. retail data with one-step estimates on the last 24 months.")
        shown = st.multiselect("Forecast series", list(predictions), default=list(predictions))
        if shown:
            show(px.line(predictions[shown], labels={"value": "Sales (USD millions)", "variable": "Series"}))
        st.dataframe(pd.DataFrame(evidence["us_retail"]["metrics"]), width="stretch", hide_index=True)
    else:
        st.caption(
            "Upload two columns named date and demand. Provide 60–3,000 consecutive month starts "
            "(YYYY-MM-01) and nonnegative numeric values. Maximum size 2 MB. Use aggregate data without identifiers."
        )
        uploaded = st.file_uploader("Monthly demand CSV", type="csv", max_upload_size=2)
        if uploaded:
            try:
                series = read_demand_csv(uploaded.getvalue())
            except (ValueError, pd.errors.ParserError) as exc:
                st.error(str(exc))
            else:
                st.success(f"Validated {len(series):,} months. Source: user-provided data.")
                if st.button("Evaluate monthly forecasts"):
                    metrics, predictions, _ = evaluate_monthly(series)
                    st.dataframe(metrics, width="stretch")
                    show(px.line(predictions, labels={"value": "Demand", "variable": "Series"}))

with library:
    DOCS = {
        "Project overview (README)": ROOT / "README.md",
        "Architecture": ROOT / "ARCHITECTURE.md",
        "User guide": ROOT / "docs" / "user_guide.md",
        "Literature review": ROOT / "research" / "literature_review.md",
        "GitHub analysis": ROOT / "research" / "github_analysis.md",
        "Competitor analysis": ROOT / "research" / "competitor_analysis.md",
        "Dataset documentation": ROOT / "docs" / "datasets.md",
        "ML methodology": ROOT / "docs" / "ml_methodology.md",
        "Digital twin methodology": ROOT / "docs" / "digital_twin_methodology.md",
        "Simulation assumptions": ROOT / "docs" / "simulation_assumptions.md",
        "Benchmark report": ROOT / "reports" / "benchmark_report.md",
        "Test results": ROOT / "TEST_RESULTS.md",
        "Security & governance": ROOT / "docs" / "security_governance.md",
        "Known limitations": ROOT / "KNOWN_ISSUES.md",
        "Research limitations": ROOT / "research" / "research_limitations.md",
    }
    choice = st.selectbox("Document", list(DOCS))
    path = DOCS[choice]
    if path.exists():
        st.markdown(path.read_text(encoding="utf-8"))
    else:
        st.warning(f"{path.relative_to(ROOT)} not found.")
    mx = ROOT / "research" / "research_matrix.csv"
    if choice == "Literature review" and mx.exists():
        st.markdown("#### Research matrix")
        st.dataframe(pd.read_csv(mx), width="stretch")
