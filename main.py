"""
Main entry point for the Option Trading application.
"""
import os
import time
import datetime as dt
import sys

from utils.logging_setup import logger
from utils.helpers import get_next_expiry, image_title_list
from core.monitor import KiteOptionsMonitor
from config import KITE_API_KEY, KITE_API_SECRET, RISK_FREE_RATE, MONITORING_INTERVAL_SECONDS

def main():
    """Main function to run the Option Trading application."""
    logger.info("Starting Options Monitor Application")

    # --- Configuration ---
    try:
        if not KITE_API_KEY or not KITE_API_SECRET:
            raise ValueError("KITE keys not set.")
    except ValueError as e:
        logger.critical(f"Configuration error: {e}. Exiting.")
        sys.exit(1)
    except Exception as e:
        logger.critical(f"Unexpected config error: {e}. Exiting.", exc_info=True)
        sys.exit(1)

    # --- Initialize Monitor ---
    monitor = KiteOptionsMonitor(api_key=KITE_API_KEY, api_secret=KITE_API_SECRET, risk_free_rate=RISK_FREE_RATE)

    # --- Authentication ---
    if not monitor.load_access_token():
        try:
            login_url = monitor.kite_service.kite.login_url()
            print(f"\nPlease login using this URL:\n{login_url}\n")
            request_token = input("Paste the request_token here: ").strip()
            if not request_token or not monitor.generate_access_token(request_token):
                logger.critical("Authentication failed. Exiting.")
                sys.exit(1)
        except Exception as e:
            logger.critical(f"Authentication process error: {e}. Exiting.", exc_info=True)
            sys.exit(1)

    # --- Load Instruments & Determine Expiry ---
    nfo_instruments = monitor.kite_service.load_instruments('NFO')  # Preload instruments

    try:
        nifty_weekly_expiry = get_next_expiry('NIFTY', nfo_instruments)
        banknifty_weekly_expiry = get_next_expiry('BANKNIFTY', nfo_instruments)
    except Exception as e:  # Catch errors in expiry determination
        logger.error(f"Failed to determine expiry dates accurately: {e}. Exiting.")
        sys.exit(1)

    # --- Get Current Prices for Strike Selection ---
    current_nifty_ltp, current_banknifty_ltp = None, None
    try:
        monitor.update_market_data()  # Initial data fetch
        nifty_token = monitor.kite_service.get_indices_token('NIFTY 50', 'NSE')
        banknifty_token = monitor.kite_service.get_indices_token('NIFTY BANK', 'NSE')
        if nifty_token and str(nifty_token) in monitor.market_data:
            current_nifty_ltp = monitor.market_data[str(nifty_token)]['last_price']
        if banknifty_token and str(banknifty_token) in monitor.market_data:
            current_banknifty_ltp = monitor.market_data[str(banknifty_token)]['last_price']
    except Exception as e:
        logger.warning(f"Could not fetch initial index LTPs: {e}. Using defaults.")

    atm_strike_nifty = round(current_nifty_ltp / 50) * 50 if current_nifty_ltp else 22500  # Example default
    atm_strike_banknifty = round(current_banknifty_ltp / 100) * 100 if current_banknifty_ltp else 48000  # Example default
    logger.info(f"Using ATM strikes - NIFTY: {atm_strike_nifty}, BANKNIFTY: {atm_strike_banknifty}")

    # --- Add/Manage Example Positions ---
    # Clear existing positions from file if needed for clean test run
    # monitor.positions = {} # Uncomment to start fresh each time
    print("\n--- Managing Positions ---")
    monitor.add_position('NIFTY', nifty_weekly_expiry, atm_strike_nifty, 'CALL', 50, 120.0)
    monitor.add_position('NIFTY', nifty_weekly_expiry, atm_strike_nifty - 200, 'PUT', 50, 65.0)
    monitor.add_position('BANKNIFTY', banknifty_weekly_expiry, atm_strike_banknifty + 300, 'CALL', -15, 180.0)  # Short
    monitor.add_position('BANKNIFTY', banknifty_weekly_expiry, atm_strike_banknifty, 'PUT', 15, 210.0)
    # Add more positions or remove old ones as needed

    # --- Perform Initial Analysis (Optional Snapshot) ---
    print("\n--- Initial Snapshot ---")
    monitor.update_market_data()
    monitor.update_greeks_and_pnl()
    monitor.display_positions()
    # monitor.plot_positions() # Optional initial plot
    # monitor.analyze_portfolio_risk() # Optional initial plot

    # --- Start Continuous Monitoring ---
    print(f"\nStarting background monitoring (Data: {MONITORING_INTERVAL_SECONDS}s)... Press Ctrl+C to stop.")
    monitor.start_monitoring(update_interval=MONITORING_INTERVAL_SECONDS)

    try:
        while True:
            time.sleep(1)  # Keep main thread alive
    except KeyboardInterrupt:
        print("\nCtrl+C detected. Stopping monitoring...")
    except Exception as e:  # Catch unexpected errors in main thread
        logger.error(f"Error in main execution thread: {e}", exc_info=True)
    finally:
        # --- Cleanup and Exit ---
        monitor.stop_monitoring_thread()
        monitor._save_positions()
        print("\nFinal positions saved.")
        print("\n--- Generated Plot Titles ---")
        if image_title_list:
            print("\n".join(f"- {t}" for t in image_title_list))
        else:
            print("No plots generated.")
        logger.info("Options Monitor Application finished.")
        print("\nExiting application.")

if __name__ == "__main__":
    main()
