import type { ReactNode } from "react";
import { optionLabel } from "../format";
import type { FilterName, Filters, Options } from "../types";

const LABELS: Record<FilterName, string> = {
  project: "Project",
  condition: "Condition",
  treatment: "Treatment",
  sample_type: "Sample type",
  time: "Time point",
  sex: "Sex",
  response: "Response",
  population: "Population",
};

type Props = {
  fields: FilterName[]; // which dropdowns to show, in order
  options: Options; // the choices for each dropdown, from /api/options
  values: Filters; // the current choice for each dropdown ("" = All)
  onChange: (values: Filters) => void;
  onReset?: () => void; // optional "Reset" button
  children?: ReactNode; // extra controls, e.g. a search box
};

// A row of dropdowns. Every choice comes from the database, plus "All".
export default function FilterBar({ fields, options, values, onChange, onReset, children }: Props) {
  return (
    <div className="filter-bar">
      {children}
      {fields.map((field) => (
        <label key={field} className="field">
          <span>{LABELS[field]}</span>
          <select
            value={values[field] ?? ""}
            onChange={(e) => onChange({ ...values, [field]: e.target.value })}
          >
            <option value="">All</option>
            {options[field].map((value) => (
              <option key={value} value={value}>
                {optionLabel(field, value)}
              </option>
            ))}
          </select>
        </label>
      ))}
      {onReset && (
        <button className="button-secondary" onClick={onReset}>
          Reset to assignment defaults
        </button>
      )}
    </div>
  );
}
