import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Home Buying Strategy & Simulator", layout="wide")


# --- HELPER FUNCTIONS ---
def get_rbi_ltv(property_value_lakhs):
    """RBI LTV (Loan-to-Value) guidelines for home loans in India."""
    if property_value_lakhs <= 30:
        return 0.90  # 10% down payment
    elif property_value_lakhs <= 75:
        return 0.80  # 20% down payment
    else:
        return 0.75  # 25% down payment


def calculate_emi(principal, annual_rate, years):
    r = (annual_rate / 100) / 12
    n = years * 12
    if r == 0:
        return principal / n
    return principal * r * ((1 + r) ** n) / (((1 + r) ** n) - 1)


def simulate_amortization(
    principal, annual_rate, years, extra_monthly=0, annual_lumpsum=0
):
    """Simulates month-by-month amortization with optional prepayments."""
    r = (annual_rate / 100) / 12
    base_emi = calculate_emi(principal, annual_rate, years)
    balance = principal
    total_interest = 0
    history = []

    month = 0
    max_months = years * 12
    while balance > 0 and month < max_months:
        month += 1
        interest_for_month = balance * r
        principal_paid = (base_emi - interest_for_month) + extra_monthly

        # Apply annual lump sum at the end of every 12th month
        if annual_lumpsum > 0 and month % 12 == 0:
            principal_paid += annual_lumpsum

        if principal_paid > balance:
            principal_paid = balance

        balance -= principal_paid
        total_interest += interest_for_month

        if month % 12 == 0 or balance == 0:
            history.append(
                {
                    "Year": round(month / 12, 1),
                    "Remaining Balance (₹ Lakhs)": round(balance / 1e5, 2),
                    "Cumulative Interest (₹ Lakhs)": round(total_interest / 1e5, 2),
                }
            )

    return pd.DataFrame(history), total_interest, month, base_emi


# --- MARKET DATASET (Dec 2026 Indicative Averages) ---
CITY_DATA = [
    # Mumbai Suburbs (2 BHK ~650-750 sq ft carpet or 1 BHK in closer areas)
    {
        "City": "Mumbai",
        "Locality": "Chembur / Deonar",
        "Type": "2 BHK Apartment (700 sq ft)",
        "Price_Lakhs": 215,
        "Rate_SqFt": 30900,
        "Commute_KM_OneWay": 3.5,
        "Est_Time_Mins": 15,
    },
    {
        "City": "Mumbai",
        "Locality": "Ghatkopar East/West",
        "Type": "2 BHK Apartment (700 sq ft)",
        "Price_Lakhs": 185,
        "Rate_SqFt": 26500,
        "Commute_KM_OneWay": 8.0,
        "Est_Time_Mins": 30,
    },
    {
        "City": "Mumbai",
        "Locality": "Mulund / Powai Fringe",
        "Type": "2 BHK Apartment (700 sq ft)",
        "Price_SqFt": 25000,
        "Price_Lakhs": 170,
        "Rate_SqFt": 25000,
        "Commute_KM_OneWay": 15.0,
        "Est_Time_Mins": 45,
    },
    {
        "City": "Mumbai",
        "Locality": "Thane (Kolshet / Ghodbunder)",
        "Type": "2 BHK Apartment (700 sq ft)",
        "Price_Lakhs": 115,
        "Rate_SqFt": 16500,
        "Commute_KM_OneWay": 22.0,
        "Est_Time_Mins": 60,
    },
    {
        "City": "Mumbai",
        "Locality": "Kharghar (Navi Mumbai)",
        "Type": "2 BHK Apartment (750 sq ft)",
        "Price_Lakhs": 90,
        "Rate_SqFt": 12000,
        "Commute_KM_OneWay": 24.0,
        "Est_Time_Mins": 50,
    },
    {
        "City": "Mumbai",
        "Locality": "Panvel / Dombivli",
        "Type": "2 BHK Apartment (750 sq ft)",
        "Price_Lakhs": 80,
        "Rate_SqFt": 10800,
        "Commute_KM_OneWay": 35.0,
        "Est_Time_Mins": 75,
    },
    # Indore (Duplexes)
    {
        "City": "Indore",
        "Locality": "Nipania / Alok Nagar",
        "Type": "3 BHK Independent Duplex",
        "Price_Lakhs": 135,
        "Rate_SqFt": 15300,
        "Commute_KM_OneWay": 8.0,
        "Est_Time_Mins": 20,
    },
    {
        "City": "Indore",
        "Locality": "Sapna Sangeeta / Kanadia Rd",
        "Type": "3 BHK Duplex Floor",
        "Price_Lakhs": 75,
        "Rate_SqFt": 6500,
        "Commute_KM_OneWay": 6.0,
        "Est_Time_Mins": 18,
    },
    # Ahmedabad (Apartment & Duplex)
    {
        "City": "Ahmedabad",
        "Locality": "Gota / Ognaj / Godrej Garden City",
        "Type": "3 BHK Apartment",
        "Price_Lakhs": 95,
        "Rate_SqFt": 6300,
        "Commute_KM_OneWay": 10.0,
        "Est_Time_Mins": 25,
    },
    {
        "City": "Ahmedabad",
        "Locality": "Ognaj / Bopal / Bhadaj",
        "Type": "3–4 BHK Duplex",
        "Price_Lakhs": 175,
        "Rate_SqFt": 9500,
        "Commute_KM_OneWay": 12.0,
        "Est_Time_Mins": 30,
    },
]
df_cities = pd.DataFrame(CITY_DATA)

# --- SIDEBAR CONTROLS ---
st.sidebar.header("1. Your Loan & Budget Inputs")
monthly_emi_budget = st.sidebar.slider(
    "Max Comfortable Monthly EMI (₹)", 25000, 180000, 65000, 5000
)
interest_rate = st.sidebar.slider(
    "Home Loan Interest Rate (% p.a.)", 7.0, 11.0, 8.5, 0.1
)
tenure_years = st.sidebar.slider("Loan Tenure (Years)", 5, 30, 20, 1)

st.sidebar.header("2. Interest Reduction Strategy")
extra_emi_monthly = st.sidebar.number_input(
    "Extra Monthly Prepayment (₹)", 0, 50000, 5000, 1000
)
annual_lumpsum = st.sidebar.number_input(
    "Annual Bonus Prepayment (₹)", 0, 500000, 50000, 10000
)

# Calculate Maximum Affordable Loan from EMI
r_monthly = (interest_rate / 100) / 12
n_months = tenure_years * 12
max_loan = (
    monthly_emi_budget * (((1 + r_monthly) ** n_months) - 1)
    / (r_monthly * ((1 + r_monthly) ** n_months))
)
max_loan_lakhs = max_loan / 1e5

# Reverse-calculate property value assuming 20-25% down payment
est_dp_pct = 0.25 if max_loan_lakhs > 56 else 0.20
max_property_lakhs = max_loan_lakhs / (1 - est_dp_pct)
req_dp_lakhs = max_property_lakhs - max_loan_lakhs

# --- MAIN PAGE ---
st.title("Mumbai vs Indore vs Ahmedabad: Home Buying Simulator")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Max Eligible Loan", f"₹ {max_loan_lakhs:.1f} L")
col2.metric("Target Property Value", f"₹ {max_property_lakhs:.1f} L")
col3.metric(
    f"Min Down Payment (~{int(est_dp_pct*100)}%)", f"₹ {req_dp_lakhs:.1f} L"
)
col4.metric("Selected Monthly EMI", f"₹ {monthly_emi_budget:,.0f}")

st.divider()

# --- TABS ---
tab1, tab2, tab3 = st.tabs(
    [
        "Affordability & Commute Map",
        "Interest Reduction Simulator",
        "Mumbai vs Indore vs Ahmedabad",
    ]
)

with tab1:
    st.subheader(
        f"Where can you afford a home at ₹ {monthly_emi_budget:,.0f}/month EMI?"
    )
    df_cities["Required_DP_Lakhs"] = df_cities["Price_Lakhs"].apply(
        lambda x: round(x * (1 - get_rbi_ltv(x)), 1)
    )
    df_cities["Loan_Lakhs"] = df_cities["Price_Lakhs"] - df_cities["Required_DP_Lakhs"]
    df_cities["Est_EMI"] = df_cities["Loan_Lakhs"].apply(
        lambda x: round(calculate_emi(x * 1e5, interest_rate, tenure_years))
    )
    df_cities["Affordable?"] = df_cities["Est_EMI"].apply(
        lambda x: "Yes" if x <= monthly_emi_budget else "Above Budget"
    )

    st.dataframe(
        df_cities[
            [
                "City",
                "Locality",
                "Type",
                "Price_Lakhs",
                "Required_DP_Lakhs",
                "Est_EMI",
                "Commute_KM_OneWay",
                "Est_Time_Mins",
                "Affordable?",
            ]
        ],
        use_container_width=True,
    )

    fig_commute = px.scatter(
        df_cities[df_cities["City"] == "Mumbai"],
        x="Commute_KM_OneWay",
        y="Price_Lakhs",
        color="Affordable?",
        size="Est_Time_Mins",
        text="Locality",
        title="Mumbai Suburbs: Property Price vs One-Way Commute Distance (km)",
        labels={
            "Commute_KM_OneWay": "Avg One-Way Commute Distance (km)",
            "Price_Lakhs": "Avg Price (₹ Lakhs)",
        },
        color_discrete_map={"Yes": "#059669", "Above Budget": "#dc2626"},
    )
    fig_commute.update_traces(textposition="top center")
    st.plotly_chart(fig_commute, use_container_width=True)

with tab2:
    st.subheader("How Much Interest Will You Pay & How to Cut It")
    df_base, int_base, months_base, emi_base = simulate_amortization(
        max_loan, interest_rate, tenure_years, 0, 0
    )
    df_opt, int_opt, months_opt, _ = simulate_amortization(
        max_loan,
        interest_rate,
        tenure_years,
        extra_emi_monthly,
        annual_lumpsum,
    )

    saved_interest = (int_base - int_opt) / 1e5
    months_saved = months_base - months_opt

    m1, m2, m3 = st.columns(3)
    m1.metric("Standard Total Interest", f"₹ {int_base/1e5:.1f} L")
    m2.metric("Optimized Total Interest", f"₹ {int_opt/1e5:.1f} L")
    m3.metric(
        "Total Interest Saved",
        f"₹ {saved_interest:.1f} L",
        delta=f"{months_saved // 12} yrs {months_saved % 12} mos earlier",
    )

    fig_amort = go.Figure()
    fig_amort.add_trace(
        go.Scatter(
            x=df_base["Year"],
            y=df_base["Remaining Balance (₹ Lakhs)"],
            name="Standard Loan Balance",
            line=dict(color="#dc2626", dash="dash"),
        )
    )
    fig_amort.add_trace(
        go.Scatter(
            x=df_opt["Year"],
            y=df_opt["Remaining Balance (₹ Lakhs)"],
            name="With Prepayments",
            line=dict(color="#059669", width=3),
        )
    )
    fig_amort.update_layout(
        title="Loan Balance Payoff Curve",
        xaxis_title="Years",
        yaxis_title="Remaining Loan (₹ Lakhs)",
    )
    st.plotly_chart(fig_amort, use_container_width=True)

with tab3:
    st.subheader("Direct Comparison: Mumbai vs Indore vs Ahmedabad")
    fig_bar = px.bar(
        df_cities,
        x="Locality",
        y="Price_Lakhs",
        color="City",
        text="Type",
        title="Property Prices Across Cities (₹ Lakhs)",
        labels={"Price_Lakhs": "Estimated Price (₹ Lakhs)"},
    )
    st.plotly_chart(fig_bar, use_container_width=True)