"""
OpenAI/LLM integration service.
"""
import os
import datetime as dt
import json
import openai
from typing import Optional
from ..utils.logging_setup import logger
from ..config import OPENAI_API_KEY, USE_LLM_GUIDANCE

class LLMService:
    """Service for interacting with OpenAI's LLM."""
    
    def __init__(self):
        """Initialize the LLM service."""
        self.use_llm_guidance = USE_LLM_GUIDANCE
        self.openai_client = None
        self._initialize_client()
        
    def _initialize_client(self):
        """Initialize the OpenAI client."""
        try:
            if not OPENAI_API_KEY:
                raise ValueError("OPENAI_API_KEY environment variable not set.")
                
            # Initialize the client (Using OpenAI v1.x+ SDK syntax)
            self.openai_client = openai.OpenAI(api_key=OPENAI_API_KEY)
            
            # Perform a simple test call (optional, but recommended)
            self.openai_client.models.list()  # This will raise AuthenticationError if key is wrong
            
            logger.info("OpenAI client initialized and validated successfully.")
            self.use_llm_guidance = True  # Enable LLM features only if initialization succeeds
            
        except ValueError as e:
            logger.error(f"OpenAI Configuration error: {e}")
            print(f"Error: {e}. LLM Guidance will be disabled.")
            self.use_llm_guidance = False
            
        except openai.AuthenticationError as e:
            logger.error(f"OpenAI Authentication Error: {e} - Check your OPENAI_API_KEY. LLM Guidance disabled.")
            print(f"OpenAI Authentication Error. LLM Guidance will be disabled.")
            self.use_llm_guidance = False
            
        except Exception as e:
            logger.error(f"Failed to initialize or test OpenAI client: {e}. LLM Guidance disabled.", exc_info=True)
            print(f"Failed to initialize OpenAI client. LLM Guidance will be disabled.")
            self.use_llm_guidance = False
    
    def get_llm_guidance(self, position_data_json: str) -> Optional[str]:
        """Sends position data to the LLM and returns its guidance."""
        if not self.use_llm_guidance:
            return None
            
        if not position_data_json:
            return None

        prompt = f"""
                You are an AI assistant analyzing options trading positions. Provide SUGGESTIONS ONLY, NOT FINANCIAL ADVICE. Market conditions are volatile.

                Current Time: {dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

                Analyze the following options positions based on the provided snapshot data (prices, PnL, Greeks, IV, days to expiry).

                Consider: Profit/Loss, Time decay (Theta), Directional exposure (Delta), Volatility exposure (Vega/IV), Gamma risk, Days to Expiry.

                Position Data:
                ```json
                {position_data_json}
                For EACH position listed, provide:

                Position Key: Identifier from the data.

                Suggestion: Brief action suggestion (e.g., Hold, Monitor Closely, Consider Partial Profit, Consider Stop-Loss Adjustment, Consider Exit). Be conservative.

                Rationale: Concise (1-2 sentences) explanation referencing specific data (PnL %, Delta, Theta, DTE).

                Output Format: MUST be a valid JSON object where keys are the 'Position Key' strings, and values are objects containing 'Suggestion' and 'Rationale' strings ONLY. Example:
                {{
                "NIFTY_YYYYMMDD_STRIKE_CE": {{ "Suggestion": "Hold", "Rationale": "Profitable (PnL > 0) with positive Delta. Monitor IV." }},
                "BANKNIFTY_YYYYMMDD_STRIKE_PE": {{ "Suggestion": "Consider Stop-Loss", "Rationale": "Near breakeven, high negative Theta as DTE is low." }}
                }}

                IMPORTANT: This is NOT financial advice. Use cautious language ("Consider", "Monitor"). Focus on risk management suggestions based only on the provided snapshot. Output ONLY the JSON object.
                """

        try:
            logger.info("Sending request to LLM for guidance...")
            response = self.openai_client.chat.completions.create(  # Using OpenAI v1.x+ SDK
                model="gpt-3.5-turbo",  # Or "gpt-4" etc.
                messages=[
                    {"role": "system", "content": "You are an AI options trading assistant. Provide suggestions only, not financial advice. Output ONLY the requested JSON object."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1000,
                response_format={"type": "json_object"}  # Crucial for reliable JSON output
            )
            guidance = response.choices[0].message.content.strip()
            logger.info("Received guidance from LLM.")
            
            # Basic validation that it's likely JSON before returning
            if guidance.startswith('{') and guidance.endswith('}'):
                return guidance  # Return raw JSON string
            else:
                logger.error(f"LLM response was not in expected JSON format:\n{guidance}")
                return f'{{"error": "LLM response format unexpected", "raw_response": {json.dumps(guidance)} }}'

        except openai.AuthenticationError as e:
            logger.error(f"OpenAI Authentication Error: {e} - Disabling LLM Guidance.")
            self.use_llm_guidance = False
            return None
            
        except openai.RateLimitError as e:
            logger.error(f"OpenAI Rate Limit Error: {e} - Skipping LLM call this cycle.")
            return None
            
        except openai.APIError as e:  # Catch broader API errors
            logger.error(f"OpenAI API Error: {e} - Skipping LLM call this cycle.")
            return None
            
        except Exception as e:
            logger.error(f"Error getting LLM guidance: {e}", exc_info=True)
            return None
