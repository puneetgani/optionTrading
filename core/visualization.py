"""
Visualization functions for option trading data.
"""
import numpy as np
import matplotlib.pyplot as plt
from typing import Dict, List
import pandas as pd
from ..utils.logging_setup import logger
from ..utils.helpers import image_title_list

def plot_positions(positions_df: pd.DataFrame):
    """Plot position PnL and greeks."""
    try:
        if positions_df.empty:
            return
            
        df_plot = positions_df.fillna(0)
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10))
        fig.suptitle('Individual Position Analysis', fontsize=16)
        positions = df_plot['Position'].values
        x = np.arange(len(positions))
        bar_width = 0.35

        # PnL Plot
        bars1 = ax1.bar(x - bar_width/2, df_plot['PnL'], bar_width, label='PnL (₹)', color='royalblue')
        ax1.set_ylabel('PnL Amount (₹)', color='royalblue')
        ax1.tick_params(axis='y', labelcolor='royalblue')
        ax1.set_title('Position PnL')
        ax1.set_xticks(x)
        ax1.set_xticklabels(positions, rotation=45, ha='right')
        ax1.grid(True, axis='y', linestyle='--', alpha=0.6)
        ax1.axhline(0, color='black', lw=0.5)
        
        ax1_right = ax1.twinx()
        bars2 = ax1_right.bar(x + bar_width/2, df_plot['PnL %'], bar_width, color='darkorange', label='PnL (%)')
        ax1_right.set_ylabel('PnL Percentage (%)', color='darkorange')
        ax1_right.tick_params(axis='y', labelcolor='darkorange')
        ax1_right.axhline(0, color='black', lw=0.5, ls=':')
        ax1.legend(handles=[bars1, bars2], loc='upper left')

        # Greeks Plot
        ax2.bar(x - bar_width*1.5, df_plot['Delta'], bar_width, label='Delta', color='forestgreen')
        ax2.bar(x - bar_width/2, df_plot['Gamma']*100, bar_width, label='Gamma * 100', color='firebrick')  # Scale Gamma
        ax2.bar(x + bar_width/2, df_plot['Theta'], bar_width, label='Theta (Daily)', color='purple')
        ax2.bar(x + bar_width*1.5, df_plot['Vega'], bar_width, label='Vega (per 1% IV)', color='goldenrod')
        ax2.set_xlabel('Positions')
        ax2.set_ylabel('Greek Values')
        ax2.set_title('Option Greeks by Position')
        ax2.set_xticks(x)
        ax2.set_xticklabels(positions, rotation=45, ha='right')
        ax2.legend(loc='upper left')
        ax2.grid(True, axis='y', linestyle='--', alpha=0.6)
        ax2.axhline(0, color='black', lw=0.5)

        plt.tight_layout(rect=[0, 0.03, 1, 0.95])
        plot_title = "Individual Option Positions Analysis (PnL & Greeks)"
        image_title_list.append(plot_title)
        logger.info(f"Generated plot: {plot_title}")
        plt.show()
    except Exception as e:
        logger.error(f"Error plotting positions: {e}", exc_info=True)

def plot_portfolio_risk(risk_by_symbol: Dict):
    """Plot portfolio risk metrics aggregated by underlying symbol."""
    try:
        symbols = list(risk_by_symbol.keys())
        if not symbols:
            return

        fig, axs = plt.subplots(2, 2, figsize=(12, 10))
        fig.suptitle('Portfolio Net Greeks Exposure by Underlying', fontsize=16)
        metrics = ['delta', 'gamma', 'theta', 'vega']
        titles = ['Net Delta', 'Net Gamma', 'Net Theta (Daily)', 'Net Vega (per 1% IV)']
        colors = ['blue', 'green', 'red', 'purple']
        x = np.arange(len(symbols))

        def add_labels(ax, bars):
            for bar in bars:
                h = bar.get_height()
                ax.annotate(f'{h:,.2f}', xy=(bar.get_x()+bar.get_width()/2, h), xytext=(0, 3 if h>=0 else -12),
                            textcoords="offset points", ha='center', va='bottom' if h>=0 else 'top', fontsize=8)

        for i, (metric, title, color) in enumerate(zip(metrics, titles, colors)):
            ax = axs[i//2, i%2]
            values = [risk_by_symbol[s][metric] for s in symbols]
            bars = ax.bar(x, values, 0.5, color=color, label=title)
            ax.set_ylabel(title)
            ax.set_title(title)
            ax.set_xticks(x)
            ax.set_xticklabels(symbols)
            ax.grid(True, axis='y', linestyle='--', alpha=0.6)
            ax.axhline(0, color='black', lw=0.5)
            add_labels(ax, bars)

        plt.tight_layout(rect=[0, 0.03, 1, 0.95])
        plot_title = "Portfolio Net Greeks Exposure by Underlying"
        image_title_list.append(plot_title)
        logger.info(f"Generated plot: {plot_title}")
        plt.show()

    except Exception as e:
        logger.error(f"Error plotting portfolio risk: {e}", exc_info=True)
