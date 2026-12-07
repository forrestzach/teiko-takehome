// Colours and shared Plotly settings for every chart.
//
// The responder/non-responder pair was checked for colour-blind safety.
// Charts also label every group by name, so colour is never the only cue.
export const COLORS = {
  brand: "#FF3534", // Loblaw Bio accent
  responders: "#FF3534",
  nonResponders: "#2F6DB5",
  text: "#1D2129",
  mutedText: "#5F6672",
  grid: "#ECEEF1",
};

export const CHART_FONT = {
  family: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
  color: COLORS.mutedText,
  size: 12,
};

// Hide Plotly's toolbar; charts resize with the page.
export const CHART_CONFIG = { displayModeBar: false, responsive: true };
