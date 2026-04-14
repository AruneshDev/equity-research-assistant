/* ===================================================================
   KeyStatsCard — horizontal statistics card for key market data.
   =================================================================== */

import type { KeyStatistics } from '../types';
import './KeyStatsCard.css';

interface Props {
  stats: KeyStatistics;
}

function fmt(value: number | null | undefined, prefix = '', suffix = '', decimals = 2): string {
  if (value == null) return 'N/A';
  return `${prefix}${Number(value).toFixed(decimals)}${suffix}`;
}

function fmtInt(value: number | null | undefined): string {
  if (value == null) return 'N/A';
  return Number(value).toLocaleString();
}

export function KeyStatsCard({ stats }: Props) {
  const items = [
    { label: 'Price', value: fmt(stats.price, '$') },
    { label: 'Market Cap', value: stats.market_cap_fmt || 'N/A' },
    { label: 'P/E', value: fmt(stats.pe_ratio, '', 'x') },
    { label: 'P/B', value: fmt(stats.pb_ratio, '', 'x') },
    { label: 'Beta', value: fmt(stats.beta) },
    { label: 'EPS (TTM)', value: fmt(stats.eps_ttm, '$') },
    { label: 'Div Yield', value: stats.dividend_yield != null ? fmt(stats.dividend_yield, '', '%') : 'N/A' },
    { label: '52W Range', value: stats.fifty_two_week_low != null && stats.fifty_two_week_high != null
        ? `$${stats.fifty_two_week_low.toFixed(2)} – $${stats.fifty_two_week_high.toFixed(2)}`
        : 'N/A' },
    { label: 'Avg Volume', value: fmtInt(stats.avg_volume) },
    { label: 'Sector', value: stats.sector || 'N/A' },
  ];

  return (
    <div className="key-stats">
      <div className="key-stats__header">
        <h4>Key Statistics</h4>
        <span className="key-stats__industry">{stats.industry}</span>
      </div>
      <div className="key-stats__grid">
        {items.map((item) => (
          <div key={item.label} className="key-stats__item">
            <span className="key-stats__label">{item.label}</span>
            <span className="key-stats__value">{item.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
