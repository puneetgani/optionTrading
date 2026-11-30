"""
Configuration settings for the Option Trading application.
"""
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# API Keys
KITE_API_KEY = os.environ.get('KITE_API_KEY')
KITE_API_SECRET = os.environ.get('KITE_API_SECRET')
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')

# Application settings
RISK_FREE_RATE = 0.06
MONITORING_INTERVAL_SECONDS = 30

# LLM Settings
USE_LLM_GUIDANCE = False  # Default to disabled, will be enabled if API key is valid

# File paths
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
ACCESS_TOKEN_FILE = os.path.join(DATA_DIR, 'access_token.txt')
POSITIONS_FILE = os.path.join(DATA_DIR, 'positions.json')
LOG_FILE = os.path.join(DATA_DIR, 'option_monitor.log')

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)
