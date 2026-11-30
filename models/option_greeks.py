"""
Option Greeks Calculator using Black-Scholes model.
"""
import numpy as np
from scipy.stats import norm
import logging

logger = logging.getLogger("OptionsAI")

class OptionGreeksCalculator:
    """Class to calculate option greeks using Black-Scholes model."""

    @staticmethod
    def d1(S, K, T, r, sigma):
        """Calculate d1 component of Black-Scholes formula."""
        try:
            # Handle all edge cases at the start
            if any(val <= 0 for val in [S, K, T, sigma]):
                return np.nan
            return (np.log(S/K) + (r + 0.5 * sigma**2) * T) / (sigma * np.sqrt(T))
        except (ValueError, ZeroDivisionError):
            return np.nan

    @staticmethod
    def d2(S, K, T, r, sigma):
        """Calculate d2 component of Black-Scholes formula."""
        if T <= 0: T = 1e-9
        if sigma <= 0: sigma = 1e-9
        d1_val = OptionGreeksCalculator.d1(S, K, T, r, sigma)
        if np.isnan(d1_val): return np.nan
        try:
             return d1_val - sigma * np.sqrt(T)
        except ValueError:
             return np.nan

    @staticmethod
    def calculate_call_delta(S, K, T, r, sigma):
        """Calculate delta for call option."""
        if S <= 0 or K <= 0: return np.nan
        if T <= 0: return 1.0 if S > K else 0.0
        d1_val = OptionGreeksCalculator.d1(S, K, T, r, sigma)
        if np.isnan(d1_val): return np.nan
        return norm.cdf(d1_val)

    @staticmethod
    def calculate_put_delta(S, K, T, r, sigma):
        """Calculate delta for put option."""
        if S <= 0 or K <= 0: return np.nan
        if T <= 0: return -1.0 if S < K else 0.0
        d1_val = OptionGreeksCalculator.d1(S, K, T, r, sigma)
        if np.isnan(d1_val): return np.nan
        return -norm.cdf(-d1_val) # Equivalent to norm.cdf(d1) - 1

    @staticmethod
    def calculate_gamma(S, K, T, r, sigma):
        """Calculate gamma for option."""
        if S <= 0 or K <= 0: return np.nan
        if T <= 0 or sigma <= 0: return 0.0
        d1_val = OptionGreeksCalculator.d1(S, K, T, r, sigma)
        if np.isnan(d1_val): return np.nan
        try:
            denominator = S * sigma * np.sqrt(T)
            if denominator == 0: return 0.0
            return norm.pdf(d1_val) / denominator
        except (ValueError, ZeroDivisionError):
            return np.nan

    @staticmethod
    def calculate_vega(S, K, T, r, sigma):
        """Calculate vega for option (per 1% change in IV)."""
        if S <= 0 or K <= 0: return np.nan
        if T <= 0 or sigma <= 0: return 0.0
        d1_val = OptionGreeksCalculator.d1(S, K, T, r, sigma)
        if np.isnan(d1_val): return np.nan
        try:
            return 0.01 * S * np.sqrt(T) * norm.pdf(d1_val)
        except ValueError:
            return np.nan

    @staticmethod
    def calculate_call_theta(S, K, T, r, sigma):
        """Calculate theta for call option (per day)."""
        if S <= 0 or K <= 0: return np.nan
        if T <= 0 or sigma <= 0: return 0.0
        d1_val = OptionGreeksCalculator.d1(S, K, T, r, sigma)
        d2_val = OptionGreeksCalculator.d2(S, K, T, r, sigma)
        if np.isnan(d1_val) or np.isnan(d2_val): return np.nan
        try:
            term1 = -(S * norm.pdf(d1_val) * sigma) / (2 * np.sqrt(T)) if T > 0 else 0
            term2 = r * K * np.exp(-r * T) * norm.cdf(d2_val)
            theta_annual = term1 - term2
            return theta_annual / 365
        except (ValueError, ZeroDivisionError, OverflowError):
            return np.nan

    @staticmethod
    def calculate_put_theta(S, K, T, r, sigma):
        """Calculate theta for put option (per day)."""
        if S <= 0 or K <= 0: return np.nan
        if T <= 0 or sigma <= 0: return 0.0
        d1_val = OptionGreeksCalculator.d1(S, K, T, r, sigma)
        d2_val = OptionGreeksCalculator.d2(S, K, T, r, sigma)
        if np.isnan(d1_val) or np.isnan(d2_val): return np.nan
        try:
            term1 = -(S * norm.pdf(d1_val) * sigma) / (2 * np.sqrt(T)) if T > 0 else 0
            term2 = -r * K * np.exp(-r * T) * norm.cdf(-d2_val)
            theta_annual = term1 + term2
            return theta_annual / 365
        except (ValueError, ZeroDivisionError, OverflowError):
            return np.nan

    @staticmethod
    def calculate_call_price(S, K, T, r, sigma):
        """Calculate theoretical price for call option using Black-Scholes."""
        if S <= 0 or K <= 0: return np.nan
        if T <= 0: return max(0.0, S - K)
        d1_val = OptionGreeksCalculator.d1(S, K, T, r, sigma)
        d2_val = OptionGreeksCalculator.d2(S, K, T, r, sigma)
        if np.isnan(d1_val) or np.isnan(d2_val): return np.nan
        try:
            price = S * norm.cdf(d1_val) - K * np.exp(-r * T) * norm.cdf(d2_val)
            return max(0.0, price) # Price cannot be negative
        except (ValueError, OverflowError):
            return np.nan

    @staticmethod
    def calculate_put_price(S, K, T, r, sigma):
        """Calculate theoretical price for put option using Black-Scholes."""
        if S <= 0 or K <= 0: return np.nan
        if T <= 0: return max(0.0, K - S)
        d1_val = OptionGreeksCalculator.d1(S, K, T, r, sigma)
        d2_val = OptionGreeksCalculator.d2(S, K, T, r, sigma)
        if np.isnan(d1_val) or np.isnan(d2_val): return np.nan
        try:
            price = K * np.exp(-r * T) * norm.cdf(-d2_val) - S * norm.cdf(-d1_val)
            return max(0.0, price)  # Price cannot be negative
        except (ValueError, OverflowError):
            return np.nan

    @staticmethod
    def calculate_implied_volatility(option_price, S, K, T, r, option_type='call', max_iterations=100, precision=0.0001):
        """Calculate implied volatility using Newton-Raphson method."""
        if T <= 0: return 0.0
        if option_price <= 0 or S <= 0 or K <= 0: return 0.0 # Cannot calculate IV for zero/negative inputs

        sigma = 0.5  # Initial guess
        for i in range(max_iterations):
            try:
                if option_type.lower() == 'call':
                    price = OptionGreeksCalculator.calculate_call_price(S, K, T, r, sigma)
                else:
                    price = OptionGreeksCalculator.calculate_put_price(S, K, T, r, sigma)

                # Check if price calculation failed
                if np.isnan(price):
                    logger.debug(f"BS Price calculation returned NaN for sigma={sigma}. Trying different sigma.")
                    # Adjust sigma slightly and retry, or return NaN if it persists
                    sigma = sigma * 0.9 if sigma > 0.1 else 0.1 # Try lower sigma
                    if i > max_iterations // 2: # Avoid infinite loop if always NaN
                         logger.warning(f"IV calc: BS Price consistently NaN for S={S}, K={K}, T={T:.4f}. Returning NaN.")
                         return np.nan
                    continue

                vega_perc = OptionGreeksCalculator.calculate_vega(S, K, T, r, sigma) # Vega per 1%
                if np.isnan(vega_perc):
                     logger.warning(f"IV calc: Vega calculation NaN for S={S}, K={K}, T={T:.4f}, sigma={sigma:.4f}. Returning current guess.")
                     return max(0.0, sigma)

                vega = vega_perc * 100 # Vega per 1 unit change

                price_diff = option_price - price

                if abs(price_diff) < precision:
                    return max(0.0001, sigma) # Return non-zero sigma

                if abs(vega) < 1e-8: # Vega too small, IV calculation unstable
                    logger.debug(f"IV calc: Vega too small ({vega:.2e}) for S={S}, K={K}, T={T:.4f}, sigma={sigma:.4f}. Returning current guess.")
                    # If price_diff is also small, current sigma might be okay
                    # Otherwise, IV is likely very high or very low, difficult to pinpoint
                    return max(0.0001, sigma)

                # Newton-Raphson step
                sigma = sigma + price_diff / vega

                # Keep sigma within reasonable bounds (e.g., 0.1% to 500%)
                sigma = max(0.001, min(sigma, 5.0))

            except (OverflowError, ValueError) as e:
                 logger.warning(f"IV calc: Error ({e}) during iteration for S={S}, K={K}, T={T:.4f}. Returning current guess {sigma:.4f}.")
                 return max(0.0001, sigma) # Return best guess before error

        logger.warning(f"IV calculation did not converge within {max_iterations} iterations for S={S}, K={K}, T={T:.4f}. Final guess: {sigma:.4f}")
        return max(0.0001, sigma)
