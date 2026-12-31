import { type CSSProperties, useState } from "react";

const SIZES = [14, 16, 18, 21, 24, 28];
const SPACINGS = { Tight: 1.4, Normal: 1.65, Wide: 2 };
type Spacing = keyof typeof SPACINGS;

interface TypeSettings {
  size: number;
  spacing: Spacing;
}

const KEY = "readsphere_type";

function saved(): TypeSettings {
  try {
    const { size, spacing } = JSON.parse(localStorage.getItem(KEY) ?? "{}");
    return { size: SIZES.includes(size) ? size : 18, spacing: Object.keys(SPACINGS).includes(spacing) ? spacing : "Normal" };
  } catch {
    return { size: 18, spacing: "Normal" };
  }
}

/** Text size and line spacing, remembered on this device. Sizes are in rem, so the browser's own setting still counts. */
export function useTypeSettings() {
  const [settings, setSettings] = useState(saved);
  const change = (next: Partial<TypeSettings>) => {
    const now = { ...settings, ...next };
    setSettings(now);
    localStorage.setItem(KEY, JSON.stringify(now));
  };
  const style: CSSProperties = { fontSize: `${settings.size / 16}rem`, lineHeight: SPACINGS[settings.spacing] };
  return { settings, change, style };
}

const button = "flex min-h-11 min-w-11 items-center justify-center rounded px-2 text-sm";

export function TypeControls({ settings, change }: Pick<ReturnType<typeof useTypeSettings>, "settings" | "change">) {
  const at = SIZES.indexOf(settings.size);
  const step = (by: 1 | -1, label: string, glyph: string) => {
    const next = SIZES[at + by];
    return (
      <button
        type="button"
        aria-label={label}
        aria-disabled={next === undefined}
        onClick={() => next !== undefined && change({ size: next })}
        className={`${button} text-slate-200 hover:bg-slate-800 aria-disabled:text-slate-500 aria-disabled:hover:bg-transparent`}
      >
        <span aria-hidden="true" className={glyph}>
          A
        </span>
      </button>
    );
  };
  return (
    <div className="flex flex-wrap items-center gap-x-4">
      <div role="group" aria-label="Text size" className="flex items-center">
        {step(-1, "Smaller text", "text-sm")}
        <span role="status" className="w-6 text-center text-sm tabular-nums text-slate-300">
          <span className="sr-only">Text size </span>
          {settings.size}
        </span>
        {step(1, "Larger text", "text-xl")}
      </div>
      <div role="group" aria-label="Line spacing" className="flex items-center gap-1">
        {(Object.keys(SPACINGS) as Spacing[]).map((name) => (
          <button
            key={name}
            type="button"
            aria-pressed={settings.spacing === name}
            onClick={() => change({ spacing: name })}
            className={`${button} ${settings.spacing === name ? "bg-slate-700 text-white" : "text-slate-300 hover:bg-slate-800"}`}
          >
            {name}
          </button>
        ))}
      </div>
    </div>
  );
}
