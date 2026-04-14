/* ===================================================================
   Topbar — V2 design: logo + centered search/run + provider pill + theme
   =================================================================== */

import type { Provider } from '../types';
import { useTheme, type ThemeMode } from '../hooks/useTheme';
import { TickerSearch } from './TickerSearch';
import './Topbar.css';

const PROVIDERS: { value: Provider; label: string }[] = [
  { value: 'bedrock', label: 'Claude (AWS Bedrock)' },
  { value: 'anthropic', label: 'Claude (Anthropic)' },
  { value: 'openai', label: 'GPT-4o (OpenAI)' },
  { value: 'groq', label: 'Llama 3.3 (Groq)' },
];

const THEME_LABELS: Record<ThemeMode, string> = { light: 'Light', dark: 'Dark', system: 'System' };

interface Props {
  ticker: string;
  companyName: string;
  provider: Provider;
  isLoading: boolean;
  onTickerChange: (t: string) => void;
  onCompanyChange: (c: string) => void;
  onProviderChange: (p: Provider) => void;
  onRun: () => void;
  onStop: () => void;
}

export function Topbar({
  ticker, companyName, provider, isLoading,
  onTickerChange, onCompanyChange, onProviderChange, onRun, onStop,
}: Props) {
  const { theme, cycleTheme } = useTheme();

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !isLoading && ticker.trim()) onRun();
  };

  return (
    <header className="topbar">
      <div className="topbar__logo">
        <div className="topbar__logo-dot" />
        <span>Research Signal Agent</span>
      </div>

      <div className="topbar__center">
        <TickerSearch
          value={ticker}
          onChange={onTickerChange}
          onSubmit={onRun}
          disabled={isLoading}
          placeholder="TICKER"
        />
        <input
          className="topbar__company"
          type="text"
          placeholder="Company name"
          value={companyName}
          onChange={(e) => onCompanyChange(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={isLoading}
        />
        {isLoading ? (
          <button className="topbar__stop-btn" onClick={onStop}>
            <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor"><rect x="4" y="4" width="16" height="16" rx="2" /></svg>
            Stop
          </button>
        ) : (
          <button
            className="topbar__run-btn"
            onClick={onRun}
            disabled={!ticker.trim()}
          >
            Run Research
          </button>
        )}
      </div>

      <div className="topbar__right">
        <div className="topbar__provider-pill">
          <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><path d="M12 8v4l3 3" /></svg>
          <select
            value={provider}
            onChange={(e) => onProviderChange(e.target.value as Provider)}
          >
            {PROVIDERS.map((p) => (
              <option key={p.value} value={p.value}>{p.label}</option>
            ))}
          </select>
        </div>

        <button
          className="topbar__icon-btn"
          onClick={cycleTheme}
          title={`Theme: ${THEME_LABELS[theme]}`}
          aria-label={`Theme: ${THEME_LABELS[theme]}`}
        >
          {theme === 'light' ? (
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="5" /><line x1="12" y1="1" x2="12" y2="3" /><line x1="12" y1="21" x2="12" y2="23" /><line x1="4.22" y1="4.22" x2="5.64" y2="5.64" /><line x1="18.36" y1="18.36" x2="19.78" y2="19.78" /><line x1="1" y1="12" x2="3" y2="12" /><line x1="21" y1="12" x2="23" y2="12" /><line x1="4.22" y1="19.78" x2="5.64" y2="18.36" /><line x1="18.36" y1="5.64" x2="19.78" y2="4.22" /></svg>
          ) : theme === 'dark' ? (
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" /></svg>
          ) : (
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="2" y="3" width="20" height="14" rx="2" /><line x1="8" y1="21" x2="16" y2="21" /><line x1="12" y1="17" x2="12" y2="21" /></svg>
          )}
        </button>
      </div>
    </header>
  );
}
