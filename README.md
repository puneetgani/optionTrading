# Option Trading Monitor

[![Python](https://img.shields.io/badge/python-3.9+-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A Python monitor for NSE options positions: it pulls market data from Zerodha Kite, computes Black–Scholes Greeks and P&L, and can optionally ask OpenAI for commentary.

## Overview

The app authenticates with Kite, tracks a set of NIFTY and BANKNIFTY option positions, refreshes quotes on a timer, and prints portfolio snapshots. Greeks are calculated in `models/option_greeks.py`. OpenAI integration is optional and off until a valid key is present (`USE_LLM_GUIDANCE` in `config.py`).

This is for education and personal monitoring only. It is not investment advice.

## Features

- Zerodha Kite Connect for NFO instruments and live quotes
- Position tracking with P&L
- Black–Scholes Greeks
- Portfolio tables and matplotlib visualizations
- Optional OpenAI insights
- Docker image and Compose file for running the monitor in a container

## Tech stack

Python 3.9+, `kiteconnect`, `pandas`, `numpy`, `scipy`, `matplotlib`, `tabulate`, `openai`, `python-dotenv`. Docker is optional.

## Project structure

```
.
├── main.py                  # Entry point
├── config.py                # Env vars and app settings
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── core/
│   ├── monitor.py           # Monitoring loop
│   ├── portfolio.py         # Portfolio analysis
│   └── visualization.py     # Plots
├── models/option_greeks.py  # Black–Scholes Greeks
├── services/
│   ├── kite_service.py      # Kite API
│   └── llm_service.py       # OpenAI client
├── utils/
└── data/                    # Runtime files (gitignored except .gitkeep)
```

## Setup

**Prerequisites:** Python 3.9 or later, and a [Zerodha Kite Connect](https://kite.trade/) app. An OpenAI key is optional.

```bash
git clone https://github.com/puneetgani/optionTrading.git
cd optionTrading
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env` (placeholders only in the example file):

```bash
KITE_API_KEY=your_kite_api_key_here
KITE_API_SECRET=your_kite_api_secret_here
OPENAI_API_KEY=your_openai_api_key_here   # optional
```

`config.py` also uses a risk-free rate of `0.06` and a monitoring interval of `30` seconds. The Kite access token is written to `data/access_token.txt` at runtime and is not committed.

## Usage

```bash
python main.py
```

On first run, the app prints a Kite login URL. After you sign in, paste the `request_token` from the redirect into the prompt. Subsequent runs reuse the saved access token until it expires.

`main.py` seeds a few example NIFTY and BANKNIFTY positions for a trial run. Press Ctrl+C to stop the monitor; positions are saved on exit.

### Docker

```bash
docker-compose up -d
docker-compose logs -f
docker-compose down
```

Compose mounts `./.env` and `./data` into the container. The service is interactive (`tty: true`) so you can paste a request token if needed. The timezone is set to `Asia/Kolkata`.


Created by [Puneet Gani](https://github.com/puneetgani).
