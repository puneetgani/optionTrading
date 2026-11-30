# Option Trading Monitor

A Python application for monitoring options positions, calculating Greeks, and providing AI-powered trading insights.

## Features

- Connect to Zerodha Kite API for real-time market data
- Track options positions and calculate P&L
- Calculate option Greeks using Black-Scholes model
- Visualize positions and portfolio risk metrics
- Optional AI-powered trading insights using OpenAI GPT

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd optionTrading
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Create a `.env` file in the project root with your API keys:
```
KITE_API_KEY=your_kite_api_key
KITE_API_SECRET=your_kite_api_secret
OPENAI_API_KEY=your_openai_api_key  # Optional for AI insights
```

## Usage

### Running Locally

Run the application:
```bash
python main.py
```

### Running with Docker

You can also run the application using Docker:

```bash
# Build and start the container
docker-compose up -d

# View logs
docker-compose logs -f

# Stop the container
docker-compose down
```

### Authentication

On first run, you'll need to authenticate with Zerodha:
1. The application will provide a login URL
2. Open the URL in your browser and log in to your Zerodha account
3. After successful login, you'll be redirected to a page with a request token
4. Copy the request token and paste it into the application when prompted

## Project Structure

```
optionTrading/
├── config.py                 # Configuration settings
├── main.py                   # Entry point
├── Dockerfile                # Docker configuration
├── docker-compose.yml        # Docker Compose configuration
├── utils/                    # Utility functions
│   ├── logging_setup.py      # Logging configuration
│   └── helpers.py            # Helper functions
├── models/                   # Data models
│   └── option_greeks.py      # Option Greeks calculator
├── services/                 # External services
│   ├── kite_service.py       # Kite API interactions
│   └── llm_service.py        # OpenAI/LLM integration
├── core/                     # Core functionality
│   ├── monitor.py            # Main monitoring class
│   ├── portfolio.py          # Portfolio analysis
│   └── visualization.py      # Data visualization
└── data/                     # Data storage
```

## License

[MIT License](LICENSE)

## Disclaimer

This software is for educational and informational purposes only. It is not intended to provide investment advice. Always do your own research and consult with a licensed financial advisor before making investment decisions.
