/* ===================================================================
   ProviderSelector — provider swap dropdown.
   No external component libraries.
   =================================================================== */

import type { Provider } from '../types';
import './ProviderSelector.css';

const PROVIDERS: { value: Provider; label: string }[] = [
  { value: 'anthropic', label: 'Claude (Anthropic)' },
  { value: 'openai', label: 'GPT-4o (OpenAI)' },
  { value: 'groq', label: 'Llama 3.3 70B (Groq)' },
  { value: 'bedrock', label: 'Claude (AWS Bedrock)' },
];

interface Props {
  value: Provider;
  onChange: (provider: Provider) => void;
  disabled?: boolean;
}

export function ProviderSelector({ value, onChange, disabled }: Props) {
  return (
    <select
      className="provider-selector"
      value={value}
      onChange={(e) => onChange(e.target.value as Provider)}
      disabled={disabled}
    >
      {PROVIDERS.map((p) => (
        <option key={p.value} value={p.value}>
          {p.label}
        </option>
      ))}
    </select>
  );
}
