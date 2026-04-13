/* ===================================================================
   TickerSearch — autocomplete ticker input.
   Searches SEC EDGAR's CIKS/company-tickers JSON (free, no API key)
   and shows matching tickers + company names in a dropdown.
   =================================================================== */

import { useState, useRef, useEffect, useCallback } from 'react';
import './TickerSearch.css';

/* ------------------------------------------------------------------ */
/*  Types                                                              */
/* ------------------------------------------------------------------ */

interface TickerEntry {
  ticker: string;
  name: string;
}

interface Props {
  value: string;
  onChange: (ticker: string) => void;
  onSubmit?: () => void;
  disabled?: boolean;
  placeholder?: string;
}

/* ------------------------------------------------------------------ */
/*  Static ticker cache — loaded once from SEC EDGAR                  */
/* ------------------------------------------------------------------ */

let tickerCache: TickerEntry[] | null = null;
let cachePromise: Promise<TickerEntry[]> | null = null;

async function loadTickers(): Promise<TickerEntry[]> {
  if (tickerCache) return tickerCache;
  if (cachePromise) return cachePromise;

  cachePromise = fetch('https://www.sec.gov/files/company_tickers.json', {
    headers: { 'Accept': 'application/json' },
  })
    .then((r) => r.json())
    .then((data: Record<string, { cik_str: number; ticker: string; title: string }>) => {
      const entries = Object.values(data).map((d) => ({
        ticker: d.ticker.toUpperCase(),
        name: titleCase(d.title),
      }));
      // Sort by ticker length (shorter = more common), then alphabetically
      entries.sort((a, b) => a.ticker.length - b.ticker.length || a.ticker.localeCompare(b.ticker));
      tickerCache = entries;
      return entries;
    })
    .catch(() => {
      // Fallback: popular tickers so the feature still works offline
      const fallback: TickerEntry[] = [
        { ticker: 'AAPL', name: 'Apple Inc' },
        { ticker: 'MSFT', name: 'Microsoft Corp' },
        { ticker: 'GOOGL', name: 'Alphabet Inc' },
        { ticker: 'AMZN', name: 'Amazon.com Inc' },
        { ticker: 'NVDA', name: 'Nvidia Corp' },
        { ticker: 'META', name: 'Meta Platforms Inc' },
        { ticker: 'TSLA', name: 'Tesla Inc' },
        { ticker: 'JPM', name: 'JPMorgan Chase & Co' },
        { ticker: 'V', name: 'Visa Inc' },
        { ticker: 'UNH', name: 'UnitedHealth Group Inc' },
      ];
      tickerCache = fallback;
      return fallback;
    });

  return cachePromise;
}

function titleCase(s: string): string {
  return s
    .toLowerCase()
    .replace(/(?:^|\s|[-/])\w/g, (m) => m.toUpperCase());
}

/* ------------------------------------------------------------------ */
/*  Component                                                          */
/* ------------------------------------------------------------------ */

export function TickerSearch({
  value,
  onChange,
  onSubmit,
  disabled = false,
  placeholder = 'Search ticker or company…',
}: Props) {
  const [suggestions, setSuggestions] = useState<TickerEntry[]>([]);
  const [isOpen, setIsOpen] = useState(false);
  const [highlightIdx, setHighlightIdx] = useState(-1);
  const wrapperRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);

  /* Load ticker data eagerly on mount */
  useEffect(() => {
    loadTickers();
  }, []);

  /* Close dropdown when clicking outside */
  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, []);

  /* Search logic — runs on every keystroke */
  const search = useCallback(async (query: string) => {
    if (query.length < 1) {
      setSuggestions([]);
      setIsOpen(false);
      return;
    }

    const tickers = await loadTickers();
    const q = query.toUpperCase();

    const results: TickerEntry[] = [];
    const seen = new Set<string>();

    // 1) Exact ticker prefix matches first (highest priority)
    for (const entry of tickers) {
      if (entry.ticker.startsWith(q) && !seen.has(entry.ticker)) {
        results.push(entry);
        seen.add(entry.ticker);
        if (results.length >= 8) break;
      }
    }

    // 2) Then company name matches
    if (results.length < 8) {
      const qLower = query.toLowerCase();
      for (const entry of tickers) {
        if (seen.has(entry.ticker)) continue;
        if (entry.name.toLowerCase().includes(qLower)) {
          results.push(entry);
          seen.add(entry.ticker);
          if (results.length >= 8) break;
        }
      }
    }

    setSuggestions(results);
    setHighlightIdx(-1);
    setIsOpen(results.length > 0);
  }, []);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const v = e.target.value.toUpperCase();
    onChange(v);
    search(v);
  };

  const selectTicker = (ticker: string) => {
    onChange(ticker);
    setIsOpen(false);
    setSuggestions([]);
    inputRef.current?.focus();
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (!isOpen || suggestions.length === 0) {
      if (e.key === 'Enter') {
        onSubmit?.();
      }
      return;
    }

    switch (e.key) {
      case 'ArrowDown':
        e.preventDefault();
        setHighlightIdx((prev) => {
          const next = prev < suggestions.length - 1 ? prev + 1 : 0;
          scrollIntoView(next);
          return next;
        });
        break;
      case 'ArrowUp':
        e.preventDefault();
        setHighlightIdx((prev) => {
          const next = prev > 0 ? prev - 1 : suggestions.length - 1;
          scrollIntoView(next);
          return next;
        });
        break;
      case 'Enter':
        e.preventDefault();
        if (highlightIdx >= 0 && highlightIdx < suggestions.length) {
          selectTicker(suggestions[highlightIdx].ticker);
        }
        // If nothing highlighted, let the form submit via onSubmit
        if (highlightIdx < 0) {
          setIsOpen(false);
          onSubmit?.();
        }
        break;
      case 'Escape':
        setIsOpen(false);
        break;
      case 'Tab':
        setIsOpen(false);
        break;
    }
  };

  const scrollIntoView = (idx: number) => {
    const items = listRef.current?.children;
    if (items && items[idx]) {
      (items[idx] as HTMLElement).scrollIntoView({ block: 'nearest' });
    }
  };

  /* Highlight the matching portion in text */
  const highlight = (text: string, query: string) => {
    if (!query) return text;
    const idx = text.toLowerCase().indexOf(query.toLowerCase());
    if (idx < 0) return text;
    return (
      <>
        {text.slice(0, idx)}
        <mark className="ticker-search__match">{text.slice(idx, idx + query.length)}</mark>
        {text.slice(idx + query.length)}
      </>
    );
  };

  return (
    <div className="ticker-search" ref={wrapperRef}>
      <input
        ref={inputRef}
        className="ticker-search__input"
        type="text"
        value={value}
        onChange={handleInputChange}
        onKeyDown={handleKeyDown}
        onFocus={() => value.length >= 1 && search(value)}
        placeholder={placeholder}
        disabled={disabled}
        maxLength={10}
        autoComplete="off"
        spellCheck={false}
        role="combobox"
        aria-expanded={isOpen}
        aria-autocomplete="list"
        aria-controls="ticker-suggestions"
      />

      {isOpen && suggestions.length > 0 && (
        <ul
          id="ticker-suggestions"
          ref={listRef}
          className="ticker-search__dropdown"
          role="listbox"
        >
          {suggestions.map((entry, idx) => (
            <li
              key={entry.ticker}
              className={`ticker-search__item ${
                idx === highlightIdx ? 'ticker-search__item--active' : ''
              }`}
              role="option"
              aria-selected={idx === highlightIdx}
              onMouseDown={(e) => {
                e.preventDefault(); // Prevent input blur
                selectTicker(entry.ticker);
              }}
              onMouseEnter={() => setHighlightIdx(idx)}
            >
              <span className="ticker-search__item-ticker">
                {highlight(entry.ticker, value)}
              </span>
              <span className="ticker-search__item-name">
                {highlight(entry.name, value)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
