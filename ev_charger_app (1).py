
import streamlit as st
import pandas as pd
import json
import plotly.graph_objs as go

st.set_page_config(page_title="EV Charger Log Analyzer", layout="wide")

st.title("🔌 EV Charger Log Analyzer")

uploaded_file = st.file_uploader("Upload Charger Log Excel File", type=["xlsx"])

if uploaded_file:
    df = pd.read_excel(uploaded_file, engine="openpyxl")

    # Filter MeterValues messages from CP to CMS
    meter_df = df[(df['Command'] == 'MeterValues') & (df['MsgFlow'].str.contains('CP'))]

    # Extract relevant data
    records = []
    for _, row in meter_df.iterrows():
        try:
            payload = json.loads(row['PayloadData'])
            tid = payload.get('transactionId', None)
            for mv in payload.get('meterValue', []):
                ts = mv.get('timestamp')
                for sv in mv.get('sampledValue', []):
                    meas = sv.get('measurand')
                    loc = sv.get('location', '')
                    val = float(sv.get('value'))
                    records.append({
                        'TransactionID': tid,
                        'Timestamp': ts,
                        'Measurand': meas,
                        'Location': loc,
                        'Value': val
                    })
        except Exception:
            continue

    data_df = pd.DataFrame(records)

    # Pivot for analysis
    pivot_df = data_df.pivot_table(index=['TransactionID', 'Timestamp'], 
                                   columns=['Measurand', 'Location'], 
                                   values='Value', aggfunc='first').reset_index()

    # Rename columns for clarity
    pivot_df.columns.name = None
    pivot_df.columns = ['TransactionID', 'Timestamp'] + [f"{c[0]}_{c[1]}" for c in pivot_df.columns[2:]]

    # Compute average metrics
    avg_metrics = {
        'Avg Vehicle Current (A)': pivot_df['Current.Import_EV'].mean(),
        'Avg Charger Output (A)': pivot_df['Current.Import_Outlet'].mean(),
        'Avg Voltage (V)': pivot_df['Voltage_EV'].mean(),
        'Avg Energy (kWh)': pivot_df['Energy.Active.Import.Register_'].mean(),
        'Avg Temperature (if available)': pivot_df.filter(like='Temperature').mean().mean()
    }

    st.subheader("📋 Summary Metrics")
    st.json(avg_metrics)

    # Charging Status
    pivot_df['Charging Status'] = pivot_df.apply(
        lambda x: 'Slow Charging' if x.get('Current.Import_EV', 0) < 0.5 * x.get('Current.Import_Outlet', 1) else 'Normal Charging',
        axis=1
    )

    st.subheader("🔍 Charging Status Table")
    st.dataframe(pivot_df[['TransactionID', 'Timestamp', 'Current.Import_EV', 'Current.Import_Outlet', 'Charging Status']])

    # Plot
    st.subheader("📊 Vehicle Demand vs Charger Output (Current in A)")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=pivot_df['Timestamp'], y=pivot_df['Current.Import_EV'], mode='lines+markers', name='Vehicle Demand (A)', line=dict(color='blue')))
    fig.add_trace(go.Scatter(x=pivot_df['Timestamp'], y=pivot_df['Current.Import_Outlet'], mode='lines+markers', name='Charger Output (A)', line=dict(color='green')))
    st.plotly_chart(fig, use_container_width=True)
