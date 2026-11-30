"""
Kite Connect API service.
"""
import os
import datetime as dt
from typing import Dict, List, Tuple, Optional
from kiteconnect import KiteConnect, exceptions as kite_exceptions
from ..utils.logging_setup import logger
from ..config import ACCESS_TOKEN_FILE

class KiteService:
    """Service for interacting with Kite Connect API."""
    
    def __init__(self, api_key: str, api_secret: str):
        """Initialize the Kite service."""
        self.api_key = api_key
        self.api_secret = api_secret
        self.kite = KiteConnect(api_key=api_key)
        self.access_token = None
        self._instruments_cache = {}  # Cache instruments by exchange
        
    def generate_access_token(self, request_token: str) -> bool:
        """Generate access token from request token."""
        try:
            data = self.kite.generate_session(request_token=request_token, api_secret=self.api_secret)
            self.access_token = data["access_token"]
            self.kite.set_access_token(self.access_token)
            with open(ACCESS_TOKEN_FILE, 'w') as f:
                f.write(self.access_token)
            logger.info("Access token generated and saved successfully")
            return True
        except kite_exceptions.TokenException as te:
            logger.error(f"Token Exception during access token generation: {te}. Invalid request token or API key/secret?")
            return False
        except Exception as e:
            logger.error(f"Error generating access token: {e}", exc_info=True)
            return False
    
    def load_access_token(self) -> bool:
        """Load access token from file if available."""
        try:
            if os.path.exists(ACCESS_TOKEN_FILE):
                with open(ACCESS_TOKEN_FILE, 'r') as f:
                    self.access_token = f.read().strip()
                if not self.access_token:
                    logger.warning("Access token file is empty.")
                    return False
                self.kite.set_access_token(self.access_token)
                try:
                    self.kite.profile()  # Validate token
                    logger.info("Access token loaded from file and validated.")
                    return True
                except kite_exceptions.TokenException:
                    logger.warning("Saved access token is invalid or expired. Please generate a new one.")
                    os.remove(ACCESS_TOKEN_FILE)
                    return False
            else:
                logger.info("No access token file found.")
                return False
        except Exception as e:
            logger.error(f"Error loading access token: {e}", exc_info=True)
            return False
    
    def load_instruments(self, exchange='NFO') -> List:
        """Load and cache instruments list from Kite."""
        if exchange not in self._instruments_cache:
            try:
                logger.info(f"Fetching instruments for exchange: {exchange}")
                instruments = self.kite.instruments(exchange)
                self._instruments_cache[exchange] = instruments
                logger.info(f"Successfully fetched {len(instruments)} instruments for {exchange}")
            except Exception as e:
                logger.error(f"Error fetching instruments for {exchange}: {e}", exc_info=True)
                self._instruments_cache[exchange] = []  # Set empty list on failure
        return self._instruments_cache[exchange]
    
    def get_instrument_token(self, exchange: str, symbol: str, expiry_date: dt.date,
                           strike: float, option_type: str) -> Optional[int]:
        """Get instrument token for a given option contract."""
        try:
            instruments = self.load_instruments(exchange)
            if not instruments:
                return None
                
            option_type_abbr = option_type[:2].upper()

            for instrument in instruments:
                if (instrument.get('instrument_type') == option_type_abbr and
                    instrument.get('strike') == strike and
                    instrument.get('name') == symbol):
                    try:
                        inst_expiry_str = str(instrument.get('expiry'))
                        instrument_expiry = dt.datetime.strptime(inst_expiry_str, '%Y-%m-%d').date()
                        if instrument_expiry == expiry_date:
                            return instrument['instrument_token']
                    except (ValueError, TypeError):
                        continue  # Skip if expiry format is wrong

            logger.warning(f"No matching instrument found for {exchange} {symbol} {expiry_date} {strike} {option_type_abbr}")
            return None
        except Exception as e:
            logger.error(f"Error getting instrument token for {symbol} {expiry_date} {strike} {option_type}: {e}", exc_info=True)
            return None
    
    def get_indices_token(self, index_name: str, exchange: str = 'NSE') -> Optional[int]:
        """Get instrument token for index."""
        try:
            instruments = self.load_instruments(exchange)
            if not instruments:
                instruments = self.load_instruments('NFO')  # Fallback
            if not instruments:
                return None

            for instrument in instruments:
                # Prioritize INDICES segment if available
                if instrument.get('name') == index_name and instrument.get('segment') == 'INDICES':
                    return instrument['instrument_token']
                    
            # Fallback: Check by name only if INDICES segment match failed
            for instrument in instruments:
                if instrument.get('name') == index_name:
                    logger.debug(f"Found potential index {index_name} token by name only (segment: {instrument.get('segment')}).")
                    return instrument['instrument_token']

            logger.warning(f"No matching index found for '{index_name}' in loaded instruments.")
            return None
        except Exception as e:
            logger.error(f"Error getting index token for {index_name}: {e}", exc_info=True)
            return None
    
    def get_market_data(self, instrument_tokens: List[int]) -> Dict:
        """Get market data for the given instrument tokens."""
        try:
            if not instrument_tokens:
                logger.info("No instruments to fetch market data for.")
                return {}
                
            quotes = self.kite.quote(instrument_tokens)
            market_data = {str(token): data for token, data in quotes.items()}
            logger.info(f"Updated market data for {len(market_data)} instruments")
            return market_data
            
        except kite_exceptions.NetworkException as ne:
            logger.error(f"Network error updating market data: {ne}")
            return {}
        except kite_exceptions.TokenException as te:
            logger.error(f"Token error updating market data: {te}. Access token might be invalid.")
            return {}
        except Exception as e:
            logger.error(f"Unexpected error updating market data: {e}", exc_info=True)
            return {}
