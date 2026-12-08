// The shapes of the JSON the API returns (see api/main.py).

// Filter choices, by filter name. An empty string means "All".
export type Filters = Record<string, string>;

// ---- /api/options and /api/summary ------------------------------------------
export type Options = {
  project: string[];
  condition: string[];
  treatment: string[];
  sex: string[];
  response: string[];
  sample_type: string[];
  time: number[];
  population: string[];
};

export type FilterName = keyof Options;

export type Summary = {
  projects: number;
  subjects: number;
  samples: number;
  cells: number;
};

// ---- Part 2: /api/frequencies -------------------------------------------------
export type FrequencyRow = {
  sample: string;
  total_count: number;
  population: string;
  count: number;
  percentage: number;
};

export type FrequencyPage = {
  total: number;
  page: number;
  page_size: number;
  rows: FrequencyRow[];
};

// ---- Part 3: /api/response-comparison -----------------------------------------
export type StatsRow = {
  population: string;
  n_responders: number;
  n_non_responders: number;
  median_responders: number;
  median_non_responders: number;
  median_difference: number;
  u_statistic: number;
  effect_size: number;
  p_value: number;
  p_adjusted: number;
  significant: boolean;
};

// The same statistics for a single time point (e.g. time 0 = before treatment).
export type TimeStatsRow = StatsRow & { time: number };

export type BoxplotData = {
  population: string;
  responders: number[];
  non_responders: number[];
};

export type ModelResult = {
  n_samples: number;
  n_subjects: number;
  cv_folds: number;
  auc_scores: number[];
  auc_mean: number;
  auc_std: number;
  coefficients: { population: string; coefficient: number }[];
};

export type ResponseComparison = {
  alpha: number;
  n_samples: number;
  n_subjects: number;
  n_responder_samples: number;
  n_non_responder_samples: number;
  message: string | null; // set when the filters leave nothing to compare
  boxplot: BoxplotData[];
  sample_level: StatsRow[];
  subject_level: StatsRow[];
  by_time: TimeStatsRow[]; // one row per (time point, population)
  model: ModelResult | null; // null when there are too few patients to cross-validate
};

// ---- Part 4: /api/subsets -------------------------------------------------------
export type SubsetSample = {
  sample: string;
  subject: string;
  project: string;
  response: string | null;
  sex: string;
  sample_type: string;
  time: number;
};

export type SubsetSummary = {
  n_samples: number;
  samples: SubsetSample[];
  samples_per_project: { project: string; n_samples: number }[];
  subjects_per_response: { response: string; n_subjects: number }[];
  subjects_per_sex: { sex: string; n_subjects: number }[];
};
