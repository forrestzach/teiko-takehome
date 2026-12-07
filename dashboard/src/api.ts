import { useEffect, useState } from "react";

type Params = Record<string, string | number>;

// Turn { condition: "melanoma", time: "" } into "?condition=melanoma".
// Empty values are left out, which the server reads as "All".
function toQueryString(params: Params): string {
  const search = new URLSearchParams();
  for (const [name, value] of Object.entries(params)) {
    if (value !== "") search.set(name, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

// Fetch JSON from the dashboard API, and fetch again whenever the parameters change.
//
// Usage:  const { data, error, loading } = useApi<SubsetSummary>("/api/subsets", filters);
//
// While a new request is running, `data` still holds the previous result, so the
// page doesn't flash empty; `loading` is true until the new result arrives.
export function useApi<T>(path: string, params: Params = {}) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const url = path + toQueryString(params);

  useEffect(() => {
    // If the filters change again before this request finishes, `ignore` stops
    // the older (now out-of-date) response from overwriting the newer one.
    let ignore = false;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const response = await fetch(url);
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body.detail ?? `Request failed (HTTP ${response.status})`);
        }
        if (!ignore) setData(body);
      } catch (err) {
        if (!ignore) setError(err instanceof Error ? err.message : String(err));
      } finally {
        if (!ignore) setLoading(false);
      }
    }

    load();
    return () => {
      ignore = true;
    };
  }, [url]); // re-run only when the URL (path + filters) changes

  return { data, error, loading };
}
