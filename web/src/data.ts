// Types for the JSON files written by `python -m src.export_web`,
// and a hook that loads them once for the whole app.
import { createContext, useContext, type CSSProperties } from "react";

export type Probs = [number, number, number]; // home win, draw, away win

export interface Team {
  name: string;
  short: string;
  played: number;
  points: number;
  gd: number;
  gf: number;
  elo: number;
  squad_value: number; // average market value of the top 15 players, in € millions
  rel_value: number; // log squad value minus the league average
  promoted: boolean;
  form: number[]; // points from each of the last five games, oldest first
}

export interface ForecastRow {
  team: string;
  pred_position: number;
  exp_points: number;
  p10: number;
  p90: number;
  avg_position: number;
  p_title: number;
  p_top4: number;
  p_relegation: number;
  positions: number[]; // chance of finishing 1st .. 20th
}

export interface Fixture {
  home: string;
  away: string;
  date: string;
  round: number;
  kickoff: string;
  stadium: string;
  p: Probs;
}

export interface Played {
  home: string;
  away: string;
  date: string;
  round: number | null;
  hg: number;
  ag: number;
}

export interface SeasonData {
  season: string;
  data_up_to: string;
  played_count: number;
  remaining_count: number;
  matchweek: number;
  model: string;
  n_sims: number;
  teams: Team[];
  forecast: ForecastRow[];
  played: Played[];
  fixtures: Fixture[];
  elo_history: Record<string, [string, number][]>;
  champions: { season: string; team: string }[]; // past winners, oldest first
  about: AboutData;
}

// The numbers behind the about page
export interface AboutData {
  // Two letters per game, home then away. "a" is the first club in season.teams, "." is a club not in the league now
  seasons: { season: string; games: string }[];
  matches: number;
  trained_on: number;
  features: number;
  test_matches: number;
  test_seasons: string[];
  accuracy: { guess: number; model: number; bookmaker: number };
  season_test: { seasons: number; champions: number; top4: number; relegated: number };
}

export type FeatureSide = Record<
  "elo" | "value" | "form_pts" | "form_gf" | "form_ga" | "form_sot" | "form_sota" | "venue_pts",
  number | null
>;

export interface PredictorData {
  pairs: Record<string, { p: Probs; home: FeatureSide; away: FeatureSide }>;
}

export interface Player {
  name: string;
  position: string | null;
  role: string | null;
  nation: string | null;
  age: number | null;
  value: number;
  valued_on: string;
}

export interface SquadsData {
  as_of: string;
  core_squad: number;
  clubs: Record<
    string,
    {
      players: Player[];
      info: { stadium?: string; seats?: number | null };
      value_history: [number, number, number][]; // season, € millions, relative value
    }
  >;
}

export interface AppData {
  season: SeasonData;
  predictor: PredictorData;
  squads: SquadsData;
  team: (name: string) => Team;
}

export async function loadData(): Promise<AppData> {
  const get = (name: string) =>
    fetch(`${import.meta.env.BASE_URL}data/${name}.json`).then((r) => {
      if (!r.ok) throw new Error(`data/${name}.json is missing. Run python -m src.export_web first.`);
      return r.json();
    });
  const [season, predictor, squads] = await Promise.all(
    ["season", "predictor", "squads"].map(get),
  );
  const byName = new Map<string, Team>((season as SeasonData).teams.map((t) => [t.name, t]));
  return { season, predictor, squads, team: (n) => byName.get(n)! };
}

export const DataContext = createContext<AppData | null>(null);

export function useData(): AppData {
  const d = useContext(DataContext);
  if (!d) throw new Error("useData must be used inside DataContext");
  return d;
}

// Formatting helpers
export const pct = (p: number) => {
  if (p === 0) return "0%";
  if (p < 0.005) return "<1%";
  if (p > 0.995 && p < 1) return ">99%";
  return `${Math.round(p * 100)}%`;
};

export const ordinal = (n: number) => {
  const s = ["th", "st", "nd", "rd"];
  const v = n % 100;
  return n + (s[(v - 20) % 10] || s[v] || s[0]);
};

export const shortDate = (iso: string) =>
  new Date(iso + (iso.length === 10 ? "T12:00:00" : "")).toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });

export const longDate = (iso: string) =>
  new Date(iso + "T12:00:00").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });

const FULL_NAME: Record<string, string> = {
  "Man City": "Manchester City", "Man United": "Manchester United", "Nott'm Forest": "Nottingham Forest",
};

/** The club's full name, as engraved on the trophy. */
export const clubName = (team: string) => FULL_NAME[team] ?? team;

export const CLUB_COLOUR: Record<string, string> = {
  Arsenal: "#d4051c", "Aston Villa": "#7a1436", Bournemouth: "#c8102e", Brentford: "#d20000", Brighton: "#0057b8",
  Chelsea: "#0a3f9c", Coventry: "#5fb4e5", "Crystal Palace": "#1b458f", Everton: "#0a3a9c", Fulham: "#111111",
  Hull: "#f18a00", Ipswich: "#1f4aa8", Leeds: "#1d428a", Liverpool: "#c8102e", "Man City": "#6cabdd",
  "Man United": "#da1a22", Newcastle: "#1a1a1a", "Nott'm Forest": "#d3100f", Sunderland: "#d8131f", Tottenham: "#132257",
};

// These colours are too light for white text
const LIGHT = new Set(["Coventry", "Hull", "Man City"]);

/** Whether two clubs' colours are too close to tell apart in a small drawing. */
export function coloursClash(a: string, b: string) {
  const rgb = (team: string) => [1, 3, 5].map((i) => parseInt(CLUB_COLOUR[team].slice(i, i + 2), 16));
  const [x, y] = [rgb(a), rgb(b)];
  return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]) < 100;
}

/** CSS variables for a club: its colour, and a text colour that reads on it. */
export const clubStyle = (team: string): CSSProperties =>
  ({ "--club": CLUB_COLOUR[team], "--on-club": LIGHT.has(team) ? "#15181a" : "#fff" });
