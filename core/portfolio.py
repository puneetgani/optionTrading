"""
Portfolio analysis functions for option trading.
"""
import pandas as pd
from typing import Dict, Optional
from tabulate import tabulate
from ..utils.logging_setup import logger
from .visualization import plot_portfolio_risk

def analyze_portfolio_risk(positions_df: pd.DataFrame) -> Optional[Dict]:
    """Calculate and display portfolio-wide risk metrics."""
    try:
        if positions_df.empty:
            print("\nNo positions available for portfolio risk analysis.")
            return None

        required_cols = ['PnL', 'Delta', 'Gamma', 'Theta', 'Vega', 'Quantity', 'Symbol']
        if not all(col in positions_df.columns for col in required_cols):
            logger.error("Required columns missing for risk analysis.")
            return None

        df_analysis = positions_df[required_cols].fillna(0.0)
        df_analysis['Quantity'] = pd.to_numeric(df_analysis['Quantity'], errors='coerce').fillna(0)

        total_pnl = df_analysis['PnL'].sum()
        net_delta = (df_analysis['Delta'] * df_analysis['Quantity']).sum()
        net_gamma = (df_analysis['Gamma'] * df_analysis['Quantity']).sum()
        net_theta = (df_analysis['Theta'] * df_analysis['Quantity']).sum()
        net_vega = (df_analysis['Vega'] * df_analysis['Quantity']).sum()

        risk_by_symbol = df_analysis.groupby('Symbol').agg(
            pnl=('PnL', 'sum'),
            delta=(lambda x: (x['Delta'] * x['Quantity']).sum()),  # Custom agg needed
            gamma=(lambda x: (x['Gamma'] * x['Quantity']).sum()),
            theta=(lambda x: (x['Theta'] * x['Quantity']).sum()),
            vega=(lambda x: (x['Vega'] * x['Quantity']).sum())
        ).to_dict(orient='index')  # Simpler aggregation

        print("\n=== PORTFOLIO RISK ANALYSIS ===")
        print(f"Total Portfolio PnL: ₹{total_pnl:,.2f}")
        print(f"Net Portfolio Delta: {net_delta:,.4f}")
        print(f"Net Portfolio Gamma: {net_gamma:,.4f}")
        print(f"Net Portfolio Theta (Daily): {net_theta:,.4f}")
        print(f"Net Portfolio Vega (per 1% IV): {net_vega:,.4f}")

        print("\n=== RISK EXPOSURE BY UNDERLYING ===")
        if risk_by_symbol:
            table_data = [[symbol, f"{m['pnl']:,.2f}", f"{m['delta']:,.4f}", f"{m['gamma']:,.4f}", f"{m['theta']:,.4f}", f"{m['vega']:,.4f}"]
                          for symbol, m in risk_by_symbol.items()]
            headers = ["Underlying", "PnL (₹)", "Net Delta", "Net Gamma", "Net Theta", "Net Vega"]
            print(tabulate(table_data, headers=headers, tablefmt='grid'))
        else:
            print("No data aggregated by symbol.")

        if risk_by_symbol:
            plot_portfolio_risk(risk_by_symbol)
            
        return {
            'total_pnl': total_pnl,
            'net_delta': net_delta,
            'net_gamma': net_gamma,
            'net_theta': net_theta,
            'net_vega': net_vega,
            'risk_by_symbol': risk_by_symbol
        }

    except Exception as e:
        logger.error(f"Error analyzing portfolio risk: {e}", exc_info=True)
        return None

def display_positions(positions_df: pd.DataFrame):
    """Display current positions and their metrics."""
    try:
        if positions_df.empty:
            print("\nNo active positions to display.")
            return

        print("\n=== OPTION POSITIONS OVERVIEW ===")
        pos_cols = ['Position', 'Symbol', 'Type', 'Strike', 'Expiry', 'Days To Expiry', 'Quantity', 'Entry Price', 'Current Price', 'PnL', 'PnL %']
        pos_formats = {'Strike': ",.2f", 'Days To Expiry': ",.0f", 'Quantity': ",.0f", 'Entry Price': ",.2f", 'Current Price': ",.2f", 'PnL': ",.2f", 'PnL %': ",.2f"}
        df_pos = positions_df[[c for c in pos_cols if c in positions_df.columns]].copy()
        for col, fmt in pos_formats.items():
            if col in df_pos.columns:
                df_pos[col] = df_pos[col].map(lambda x: f"{x:{fmt}}" if pd.notna(x) else "N/A")
        print(tabulate(df_pos, headers='keys', tablefmt='grid', showindex=False))

        print("\n=== OPTION GREEKS & IV ===")
        greek_cols = ['Position', 'Delta', 'Gamma', 'Theta', 'Vega', 'IV']
        greek_formats = {'Delta': ".4f", 'Gamma': ".4f", 'Theta': ".4f", 'Vega': ".4f", 'IV': ".4f"}
        df_greeks = positions_df[[c for c in greek_cols if c in positions_df.columns]].copy()
        for col, fmt in greek_formats.items():
            if col in df_greeks.columns:
                df_greeks[col] = df_greeks[col].map(lambda x: f"{x:{fmt}}" if pd.notna(x) else "N/A")
        print(tabulate(df_greeks, headers='keys', tablefmt='grid', showindex=False))

    except Exception as e:
        logger.error(f"Error displaying positions: {e}", exc_info=True)

def display_llm_guidance(guidance_json: Optional[str], positions: Dict):
    """Displays the formatted LLM guidance."""
    print("\n" + "="*15 + " LLM Guidance (Suggestions ONLY) " + "="*15)
    print("⚠️ IMPORTANT: NOT FINANCIAL ADVICE. Informational purposes only. Make your own decisions.")
    print("-"*60)

    if not guidance_json:
        print("No guidance received or LLM is disabled.")
        print("="*60)
        return

    try:
        guidance_data = json.loads(guidance_json)  # Parse the JSON string
        if not isinstance(guidance_data, dict):
            raise TypeError("Parsed guidance is not a dict.")

        table_data = []
        headers = ["Position Key", "Suggestion", "Rationale"]
        # Ensure display order matches positions dict if possible
        position_keys = list(positions.keys())
        displayed_keys = set()

        for pos_key in position_keys:
            pos_guidance = guidance_data.get(pos_key)
            if pos_guidance and isinstance(pos_guidance, dict):
                table_data.append([
                    pos_key,
                    pos_guidance.get("Suggestion", "N/A"),
                    pos_guidance.get("Rationale", "N/A")
                ])
                displayed_keys.add(pos_key)
            else:
                table_data.append([pos_key, "No Suggestion", "LLM did not provide guidance for this key."])

        # Add any guidance keys received that weren't in our known positions (shouldn't happen with good prompt)
        for key, value in guidance_data.items():
            if key not in displayed_keys and isinstance(value, dict):
                table_data.append([f"{key} (Unknown)", value.get("Suggestion", "N/A"), value.get("Rationale", "N/A")])

        if table_data:
            print(tabulate(table_data, headers=headers, tablefmt="grid", maxcolwidths=[None, 25, 50]))
        else:
            print("Could not extract guidance data in the expected table format.")
            print("Raw LLM Response JSON:")
            print(guidance_json)

    except (json.JSONDecodeError, TypeError) as e:
        print(f"Could not parse or display LLM guidance (Error: {e}). Raw Response:")
        print(guidance_json)
    print("="*60 + "\n")
