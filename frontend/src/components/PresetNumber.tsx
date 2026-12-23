import { useId } from "react";
import { formatSatsPreset } from "../lib/policy.ts";

export function PresetNumber({
  label,
  value,
  onChange,
  min,
  max,
  presets,
  formatPreset = String,
}: {
  label: string;
  value: number;
  onChange: (next: number) => void;
  min: number;
  max: number;
  presets: readonly number[];
  formatPreset?: (value: number) => string;
}) {
  const id = useId();
  return (
    <div className="grid gap-1 text-sm">
      <label htmlFor={id}>{label}</label>
      <div className="flex flex-wrap gap-1.5">
        {presets.map((preset) => (
          <button
            key={preset}
            type="button"
            className={value === preset ? "chip chip-on" : "chip"}
            onClick={() => onChange(preset)}
          >
            {formatPreset(preset)}
          </button>
        ))}
      </div>
      <input
        id={id}
        className="field"
        type="number"
        min={min}
        max={max}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </div>
  );
}

export function SatsPresetNumber({
  label,
  value,
  onChange,
}: {
  label: string;
  value: number;
  onChange: (next: number) => void;
}) {
  return (
    <PresetNumber
      label={label}
      value={value}
      onChange={onChange}
      min={1}
      max={10_000_000}
      presets={[1000, 10_000, 100_000]}
      formatPreset={formatSatsPreset}
    />
  );
}

export function WaitPresetNumber({
  label,
  value,
  onChange,
}: {
  label: string;
  value: number;
  onChange: (next: number) => void;
}) {
  return (
    <PresetNumber
      label={label}
      value={value}
      onChange={onChange}
      min={10}
      max={600}
      presets={[30, 60, 120, 300]}
    />
  );
}
