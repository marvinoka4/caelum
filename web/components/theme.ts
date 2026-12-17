/** Design token values for chart code. Keep in sync with app/globals.css. */
export const COLORS = {
  canvas: "#FFFFFF",
  surface: "#F3F5F8",
  line: "#E6EAF0",
  ink: "#151B2E",
  muted: "#7B8499",
  accent: "#EC135A",
  positive: "#10C98F",
  gold: "#F7C65E",
  hydro: "#3B82F6",
  biomass: "#6366F1",
} as const;

export const AXIS_TICK = { fontSize: 11, fill: COLORS.muted } as const;
export const GRID_DASH = "4 4";
