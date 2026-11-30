"""
Main options monitoring class.
"""
import os
import time
import json
import datetime as dt
import threading
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional

from ..utils.logging_setup import logger
from ..utils.helpers import calculate_days_to_expiry
from ..models.option_greeks import OptionGreeksCalculator
from ..services.kite_service import KiteService
from ..services.llm_service import LLMService
from ..core.portfolio import display_positions, display_llm_guidance, analyze_portfolio_risk
from ..core.visualization import plot_positions
from ..config import POSITIONS_FILE

class KiteOptionsMonitor:
    """Main class for monitoring options positions using Kite API and providing LLM guidance."""

    def __init__(self, api_key: str, api_secret: str, risk_free_rate: float = 0.05):
        """Initialize the options monitor."""
        self.risk_free_rate = risk_free_rate
        self.positions = {}
        self.watchlist = {'NIFTY': [], 'BANKNIFTY': []}
        self.market_data = {}
        self.positions_df = pd.DataFrame()
        self.stop_monitoring = False
        self.monitoring_thread = None
        
        # Initialize services
        self.kite_service = KiteService(api_key, api_secret)
        self.llm_service = LLMService()
        
        self._load_positions()
        logger.info("Options Monitor initialized")

    def generate_access_token(self, request_token: str) -> bool:
        """Generate access token from request token."""
        return self.kite_service.generate_access_token(request_token)

    def load_access_token(self) -> bool:
        """Load access token from file if available."""
        return self.kite_service.load_access_token()

    def _load_positions(self):
        """Load positions from file if exists."""
        if os.path.exists(POSITIONS_FILE):
            try:
                with open(POSITIONS_FILE, 'r') as f:
                    data = json.load(f)
                    self.positions = data.get('positions', {})
                    loaded_watchlist = data.get('watchlist', {'NIFTY': [], 'BANKNIFTY': []})
                    self.watchlist = loaded_watchlist if isinstance(loaded_watchlist, dict) else {'NIFTY': [], 'BANKNIFTY': []}
                    # Rebuild watchlist from positions for consistency
                    temp_watchlist = {'NIFTY': [], 'BANKNIFTY': []}
                    for pos_data in self.positions.values():
                        symbol = pos_data.get('symbol')
                        token = pos_data.get('instrument_token')
                        if symbol in temp_watchlist and token and token not in temp_watchlist[symbol]:
                            temp_watchlist[symbol].append(token)
                    self.watchlist = temp_watchlist
                logger.info(f"Positions loaded from file. {len(self.positions)} positions found.")
            except json.JSONDecodeError as e:
                logger.error(f"Error decoding positions.json: {e}. Starting fresh.")
                self.positions = {}
                self.watchlist = {'NIFTY': [], 'BANKNIFTY': []}
            except Exception as e:
                logger.error(f"Error loading positions: {e}", exc_info=True)
        else:
            logger.info("No positions file found. Starting fresh.")

    def _save_positions(self):
        """Save positions and watchlist to file."""
        try:
            data = {'positions': self.positions, 'watchlist': self.watchlist}
            with open(POSITIONS_FILE, 'w') as f:
                json.dump(data, f, indent=4)
            logger.info("Positions saved to file")
        except Exception as e:
            logger.error(f"Error saving positions: {e}", exc_info=True)

    def add_position(self, symbol: str, expiry_date: dt.date, strike: float,
                    option_type: str, quantity: int, entry_price: float,
                    entry_date: Optional[dt.date] = None):
        """Add or update a position."""
        try:
            entry_date = entry_date or dt.date.today()
            option_type_upper = option_type.upper()
            if option_type_upper not in ['CALL', 'PUT', 'CE', 'PE']:
                return False
                
            option_type_abbr = 'CE' if option_type_upper in ['CALL', 'CE'] else 'PE'

            instrument_token = self.kite_service.get_instrument_token('NFO', symbol, expiry_date, strike, option_type_abbr)
            if not instrument_token:
                logger.error(f"Failed to add position: No token found for {symbol} {expiry_date} {strike} {option_type_abbr}")
                return False

            expiry_date_str = expiry_date.strftime('%Y-%m-%d')
            entry_date_str = entry_date.strftime('%Y-%m-%d')
            position_key = f"{symbol}_{expiry_date_str.replace('-', '')}_{strike}_{option_type_abbr}"

            self.positions[position_key] = {
                'symbol': symbol, 'expiry_date': expiry_date_str, 'strike': strike,
                'option_type': option_type_abbr, 'quantity': quantity, 'entry_price': entry_price,
                'entry_date': entry_date_str, 'instrument_token': instrument_token,
                'current_price': entry_price, 'pnl': 0, 'pnl_percent': 0,
                'greeks': {'delta': np.nan, 'gamma': np.nan, 'theta': np.nan, 'vega': np.nan},
                'implied_volatility': np.nan
            }

            if symbol not in self.watchlist:
                self.watchlist[symbol] = []
                
            if instrument_token not in self.watchlist[symbol]:
                self.watchlist[symbol].append(instrument_token)

            self._save_positions()
            logger.info(f"Added/Updated position: {position_key}")
            self._update_positions_dataframe()
            return True
        except Exception as e:
            logger.error(f"Error adding position: {e}", exc_info=True)
            return False

    def remove_position(self, position_key: str):
        """Remove a position from tracking."""
        try:
            if position_key in self.positions:
                position = self.positions.pop(position_key)  # Remove and get data
                symbol = position['symbol']
                instrument_token = position['instrument_token']

                # Check if token is used by other positions
                token_in_use = any(pos['instrument_token'] == instrument_token for pos in self.positions.values())

                if not token_in_use and symbol in self.watchlist and instrument_token in self.watchlist[symbol]:
                    self.watchlist[symbol].remove(instrument_token)
                    if not self.watchlist[symbol]:
                        del self.watchlist[symbol]  # Remove empty symbol list

                self._save_positions()
                logger.info(f"Removed position: {position_key}")
                self._update_positions_dataframe()
                return True
            else:
                logger.warning(f"Position not found: {position_key}")
                return False
        except Exception as e:
            logger.error(f"Error removing position: {e}", exc_info=True)
            return False

    def update_market_data(self):
        """Get latest market data for positions and required indices."""
        try:
            instrument_tokens = list({pos['instrument_token'] for pos in self.positions.values()})
            symbols_in_positions = {pos['symbol'] for pos in self.positions.values()}

            index_map = {'NIFTY': 'NIFTY 50', 'BANKNIFTY': 'NIFTY BANK'}
            for symbol, index_name in index_map.items():
                if symbol in symbols_in_positions:
                    token = self.kite_service.get_indices_token(index_name, 'NSE')
                    if token and token not in instrument_tokens:
                        instrument_tokens.append(token)

            if not instrument_tokens:
                logger.info("No instruments to fetch market data for.")
                self.market_data = {}
                return

            self.market_data = self.kite_service.get_market_data(instrument_tokens)

        except Exception as e:
            logger.error(f"Unexpected error updating market data: {e}", exc_info=True)

    def update_greeks_and_pnl(self):
        """Update greeks and PnL for all positions."""
        if not self.market_data or not self.positions:
            return

        underlying_prices = {}
        index_map = {'NIFTY': 'NIFTY 50', 'BANKNIFTY': 'NIFTY BANK'}
        for symbol, index_name in index_map.items():
            token = self.kite_service.get_indices_token(index_name, 'NSE')
            if token and str(token) in self.market_data:
                underlying_prices[symbol] = self.market_data[str(token)].get('last_price')

        updated_count = 0
        for key, position in self.positions.items():
            token_str = str(position['instrument_token'])
            if token_str not in self.market_data:
                logger.warning(f"Market data missing for {key} (Token: {token_str}). Skipping update.")
                continue

            quote = self.market_data[token_str]
            current_price = quote.get('last_price')
            if current_price is None or current_price <= 0:
                logger.warning(f"Invalid LTP ({current_price}) for {key}. Skipping PnL/Greeks.")
                continue  # Skip if price is invalid

            # Update PnL
            position['current_price'] = current_price
            pnl = (current_price - position['entry_price']) * position['quantity']
            position['pnl'] = pnl
            try:
                entry_value = position['entry_price'] * abs(position['quantity'])
                position['pnl_percent'] = (pnl / entry_value * 100) if entry_value != 0 else np.inf * np.sign(pnl)
            except ZeroDivisionError:
                position['pnl_percent'] = np.inf * np.sign(pnl) if pnl != 0 else 0

            # Update Greeks
            underlying_price = underlying_prices.get(position['symbol'])
            if not underlying_price or underlying_price <= 0:
                logger.warning(f"Underlying LTP missing or invalid for {position['symbol']}. Cannot calc Greeks for {key}.")
                position.update({'implied_volatility': np.nan, 'greeks': {'delta': np.nan, 'gamma': np.nan, 'theta': np.nan, 'vega': np.nan}})
                continue

            try:
                years_to_expiry = calculate_days_to_expiry(position['expiry_date'])  # Use precise T
                option_type = 'call' if position['option_type'] == 'CE' else 'put'
                strike = position['strike']
                # Use market price (current_price) for IV calculation
                implied_vol = OptionGreeksCalculator.calculate_implied_volatility(
                    current_price, underlying_price, strike, years_to_expiry, self.risk_free_rate, option_type
                )

                if not np.isfinite(implied_vol):  # Handle NaN/Inf IV
                    logger.warning(f"IV calculation failed for {key}. Setting IV/Greeks to NaN.")
                    delta, gamma, theta, vega = np.nan, np.nan, np.nan, np.nan
                    implied_vol = np.nan
                else:
                    # Calculate Greeks using the calculated IV
                    if option_type == 'call':
                        delta = OptionGreeksCalculator.calculate_call_delta(underlying_price, strike, years_to_expiry, self.risk_free_rate, implied_vol)
                        theta = OptionGreeksCalculator.calculate_call_theta(underlying_price, strike, years_to_expiry, self.risk_free_rate, implied_vol)
                    else:  # Put
                        delta = OptionGreeksCalculator.calculate_put_delta(underlying_price, strike, years_to_expiry, self.risk_free_rate, implied_vol)
                        theta = OptionGreeksCalculator.calculate_put_theta(underlying_price, strike, years_to_expiry, self.risk_free_rate, implied_vol)
                    gamma = OptionGreeksCalculator.calculate_gamma(underlying_price, strike, years_to_expiry, self.risk_free_rate, implied_vol)
                    vega = OptionGreeksCalculator.calculate_vega(underlying_price, strike, years_to_expiry, self.risk_free_rate, implied_vol)

                position['implied_volatility'] = implied_vol
                position['greeks']['delta'] = delta
                position['greeks']['gamma'] = gamma
                position['greeks']['theta'] = theta
                position['greeks']['vega'] = vega
                updated_count += 1

            except Exception as e:
                logger.error(f"Error calculating IV or Greeks for {key}: {e}", exc_info=True)
                position.update({'implied_volatility': np.nan, 'greeks': {'delta': np.nan, 'gamma': np.nan, 'theta': np.nan, 'vega': np.nan}})

        logger.info(f"Updated PnL for {len(self.positions)} pos. Calculated Greeks for {updated_count} pos.")
        self._update_positions_dataframe()  # Update DF after all calculations

    def _update_positions_dataframe(self):
        """Update the internal positions DataFrame."""
        try:
            if not self.positions:
                self.positions_df = pd.DataFrame()
                return

            data = []
            for key, pos in self.positions.items():
                # Use days for display, T (years) was used for calculation
                try:
                    expiry_date_dt = dt.datetime.strptime(pos.get('expiry_date', ''), '%Y-%m-%d').date()
                    days_to_expiry_display = max(0, (expiry_date_dt - dt.date.today()).days)
                except ValueError:
                    days_to_expiry_display = np.nan

                greeks = pos.get('greeks', {})
                data.append({
                    'Position': key, 'Symbol': pos.get('symbol'), 'Type': pos.get('option_type'),
                    'Strike': pos.get('strike'), 'Expiry': pos.get('expiry_date'),
                    'Days To Expiry': days_to_expiry_display,  # Display days remaining
                    'Quantity': pos.get('quantity'), 'Entry Price': pos.get('entry_price'),
                    'Current Price': pos.get('current_price'), 'PnL': pos.get('pnl'),
                    'PnL %': pos.get('pnl_percent'), 'Delta': greeks.get('delta'),
                    'Gamma': greeks.get('gamma'), 'Theta': greeks.get('theta'),  # Daily Theta
                    'Vega': greeks.get('vega'),   # Vega per 1%
                    'IV': pos.get('implied_volatility')  # IV in decimal
                })
            self.positions_df = pd.DataFrame(data)
        except Exception as e:
            logger.error(f"Error updating positions DataFrame: {e}", exc_info=True)
            self.positions_df = pd.DataFrame()  # Reset DF on error

    def display_positions(self):
        """Display current positions and their metrics."""
        display_positions(self.positions_df)

    def plot_positions(self):
        """Plot position PnL and greeks."""
        plot_positions(self.positions_df)

    def analyze_portfolio_risk(self):
        """Calculate and display portfolio-wide risk metrics."""
        return analyze_portfolio_risk(self.positions_df)

    def get_data_for_llm(self) -> Optional[str]:
        """Formats current positions and market context into a JSON string for the LLM."""
        if self.positions_df.empty:
            return None
            
        try:
            nifty_ltp, banknifty_ltp = None, None
            nifty_token = self.kite_service.get_indices_token('NIFTY 50', 'NSE')
            banknifty_token = self.kite_service.get_indices_token('NIFTY BANK', 'NSE')
            if nifty_token and str(nifty_token) in self.market_data:
                nifty_ltp = self.market_data[str(nifty_token)].get('last_price')
            if banknifty_token and str(banknifty_token) in self.market_data:
                banknifty_ltp = self.market_data[str(banknifty_token)].get('last_price')

            llm_data = {
                "timestamp": dt.datetime.now().isoformat(),
                "market_context": {"nifty50_ltp": nifty_ltp, "niftybank_ltp": banknifty_ltp, "risk_free_rate": self.risk_free_rate},
                "positions": []
            }
            cols_for_llm = ['Position', 'Symbol', 'Type', 'Strike', 'Days To Expiry', 'Quantity', 'Entry Price', 'Current Price', 'PnL', 'Delta', 'Gamma', 'Theta', 'Vega', 'IV']
            df_llm = self.positions_df[[c for c in cols_for_llm if c in self.positions_df.columns]].copy()
            numeric_cols = ['Strike', 'Days To Expiry', 'Entry Price', 'Current Price', 'PnL', 'Delta', 'Gamma', 'Theta', 'Vega', 'IV']
            for col in numeric_cols:
                if col in df_llm.columns:
                    df_llm[col] = pd.to_numeric(df_llm[col], errors='coerce').round(4)
            df_llm = df_llm.where(pd.notna(df_llm), None)  # Replace NaN with None for JSON
            llm_data["positions"] = df_llm.to_dict(orient='records')
            return json.dumps(llm_data, indent=2)
        except Exception as e:
            logger.error(f"Error formatting data for LLM: {e}", exc_info=True)
            return None

    def get_llm_guidance(self) -> Optional[str]:
        """Get guidance from LLM based on current positions."""
        position_data_json = self.get_data_for_llm()
        if not position_data_json:
            return None
            
        return self.llm_service.get_llm_guidance(position_data_json)

    def display_llm_guidance(self, guidance_json: Optional[str]):
        """Displays the formatted LLM guidance."""
        display_llm_guidance(guidance_json, self.positions)

    def start_monitoring(self, update_interval=30):
        """Start monitoring positions in a background thread, including LLM guidance."""
        if self.monitoring_thread and self.monitoring_thread.is_alive():
            return
            
        if not self.kite_service.access_token:
            logger.error("Cannot start monitoring: Kite access token is missing.")
            return

        log_msg = "Starting monitoring"
        if self.llm_service.use_llm_guidance:
            log_msg += " WITH LLM guidance."
        else:
            log_msg += " WITHOUT LLM guidance."
        logger.info(log_msg)

        self.stop_monitoring = False

        def monitor_loop():
            logger.info("Monitoring thread started.")
            last_llm_call_time = 0
            # LLM interval should generally be >= data update interval to avoid redundant calls
            llm_interval = max(update_interval, 60)  # Call LLM at most every 60 seconds

            while not self.stop_monitoring:
                cycle_start_time = time.time()
                try:
                    logger.info("Updating market data...")
                    self.update_market_data()
                    logger.info("Updating greeks and PnL...")
                    self.update_greeks_and_pnl()

                    # LLM Guidance Logic
                    current_time = time.time()
                    if self.llm_service.use_llm_guidance and (current_time - last_llm_call_time >= llm_interval):
                        logger.info("Preparing data for LLM...")
                        llm_guidance_json = self.get_llm_guidance()
                        if llm_guidance_json:  # Only display if guidance was received
                            self.display_llm_guidance(llm_guidance_json)
                        last_llm_call_time = time.time()  # Update time even if guidance fails, to respect interval
                    elif self.llm_service.use_llm_guidance:
                        wait_time = llm_interval - (current_time - last_llm_call_time)
                        logger.debug(f"LLM call deferred, wait another {wait_time:.1f}s.")

                    # Display regular data (optional, can be noisy)
                    # self.display_positions() # Uncomment if needed

                except Exception as e:
                    logger.error(f"Error in monitoring loop: {e}", exc_info=True)
                    time.sleep(10)  # Pause after error
                    continue

                elapsed_time = time.time() - cycle_start_time
                sleep_time = max(0, update_interval - elapsed_time)
                if sleep_time > 0:
                    logger.debug(f"Cycle finished in {elapsed_time:.2f}s. Sleeping for {sleep_time:.2f}s...")
                    # Check stop flag again before sleeping long
                    for _ in range(int(sleep_time)):
                        if self.stop_monitoring:
                            break
                        time.sleep(1)
                    if self.stop_monitoring:
                        break
                    remaining_sleep = sleep_time - int(sleep_time)
                    if remaining_sleep > 0:
                        time.sleep(remaining_sleep)

                else:
                    logger.warning(f"Cycle ({elapsed_time:.2f}s) exceeded interval ({update_interval}s).")
            # End While loop
            logger.info("Monitoring thread stopped.")
        # End monitor_loop function

        self.monitoring_thread = threading.Thread(target=monitor_loop, name="OptionsMonitorThread", daemon=True)
        self.monitoring_thread.start()
        logger.info(f"Background monitoring started. Data refresh: {update_interval}s. LLM refresh: ~{max(update_interval, 60)}s.")

    def stop_monitoring_thread(self):
        """Signal the monitoring thread to stop."""
        if not self.monitoring_thread or not self.monitoring_thread.is_alive():
            logger.info("Monitoring thread is not running.")
            return
        logger.info("Attempting to stop the monitoring thread...")
        self.stop_monitoring = True
        self.monitoring_thread.join(timeout=10)
        if self.monitoring_thread.is_alive():
            logger.warning("Monitoring thread did not stop gracefully.")
        else:
            logger.info("Monitoring thread stopped.")
        self.monitoring_thread = None
