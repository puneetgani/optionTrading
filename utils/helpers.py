"""
Helper functions for the Option Trading application.
"""
import datetime as dt
from typing import List, Optional
from ..utils.logging_setup import logger

# Global variable for image titles as required
image_title_list = []

def calculate_days_to_expiry(expiry_date_str: str) -> float:
    """Calculate days to expiry from expiry date string (YYYY-MM-DD)."""
    try:
        expiry_date = dt.datetime.strptime(expiry_date_str, '%Y-%m-%d').date()
        today = dt.date.today()
        # Include fractional day based on typical market close (3:30 PM IST) for T calculation
        now = dt.datetime.now()
        market_close_time = dt.time(15, 30)
        today_market_close_dt = dt.datetime.combine(today, market_close_time)

        if now > today_market_close_dt and expiry_date == today:
            # Expired today after market close
            time_left_seconds = 0
        elif expiry_date == today:
            # Expiring today, calculate remaining time
            time_left_seconds = max(0, (today_market_close_dt - now).total_seconds())
        else:
            # Expires on a future date
            days_diff = (expiry_date - today).days
            # Add remaining time today + full days in between + time until expiry on expiry day
            time_left_today = max(0, (today_market_close_dt - now).total_seconds()) if days_diff >= 0 else 0
            seconds_on_expiry_day = market_close_time.hour * 3600 + market_close_time.minute * 60
            full_days_seconds = max(0, days_diff - 1) * 24 * 3600  # Exclude today and expiry day if diff > 0
            time_left_seconds = time_left_today + full_days_seconds + seconds_on_expiry_day if days_diff > 0 else time_left_today

        # Convert seconds to fraction of a year (trading days or calendar days?)
        # Using calendar days for standard BS model T
        trading_day_seconds = (market_close_time.hour * 3600 + market_close_time.minute * 60) - (9 * 3600 + 15 * 60)  # Approx 6.25 hours
        # return max(1e-9, time_left_seconds / (trading_day_seconds * 252.0)) # T based on trading time/year
        return max(1e-9, time_left_seconds / (365.0 * 24 * 3600))  # T based on calendar days/year (standard)

    except ValueError:
        logger.error(f"Invalid date format for expiry: {expiry_date_str}")
        return 0.0  # Return 0 days on error

def get_next_expiry(symbol: str = 'NIFTY', instruments_list: List = None) -> dt.date:
    """Find the nearest weekly expiry date from instruments list."""
    today = dt.date.today()
    min_expiry = None

    if not instruments_list:
        logger.warning("Instruments list empty for get_next_expiry, using fallback.")
        days_to_thursday = (3 - today.weekday() + 7) % 7
        fallback_expiry = today + dt.timedelta(days=days_to_thursday or 7)  # Today or next Thurs
        logger.info(f"Using estimated fallback expiry: {fallback_expiry}")
        return fallback_expiry

    possible_expiries = set()
    for inst in instruments_list:
        if inst.get('name') == symbol and inst.get('segment') == 'NFO':  # Check segment too
            try:
                expiry = dt.datetime.strptime(str(inst.get('expiry')), '%Y-%m-%d').date()
                if expiry >= today:
                    possible_expiries.add(expiry)
            except (ValueError, TypeError):
                continue

    if not possible_expiries:
        logger.warning(f"No valid future expiries found for {symbol}, using fallback.")
        return get_next_expiry(symbol, [])  # Call with empty list for fallback

    # Find the closest expiry date >= today
    valid_expiries = sorted([exp for exp in possible_expiries if exp >= today])

    # Typically, choose the *very* next one for weekly
    if valid_expiries:
        chosen_expiry = valid_expiries[0]
        logger.info(f"Determined next expiry date for {symbol}: {chosen_expiry}")
        return chosen_expiry
    else:  # Should not happen if possible_expiries was populated
        logger.error(f"Could not determine a valid next expiry for {symbol} despite finding candidates.")
        return get_next_expiry(symbol, [])  # Fallback
