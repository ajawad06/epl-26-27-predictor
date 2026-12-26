// Two club pickers with a swap button, used by the Predictor and About pages.
import { useState } from "react";
import { ClubSelect, Crest } from "./ui";

/** Remembers a home and an away club, and never lets them be the same. */
export function usePair(first: { home: string; away: string }) {
  const [pair, setPair] = useState({ home: first.home, away: first.away });
  const swap = () => setPair({ home: pair.away, away: pair.home });
  const pick = (side: "home" | "away", team: string) => {
    if (team === pair[side === "home" ? "away" : "home"]) swap(); // picking the other club swaps them
    else setPair({ ...pair, [side]: team });
  };
  return { ...pair, swap, pick };
}

export default function Versus({ home, away, swap, pick }: ReturnType<typeof usePair>) {
  return (
    <div className="wrap versus">
      <span className="versus-club"><Crest team={home} /><ClubSelect label="Home club" value={home} onChange={(v) => pick("home", v)} /></span>
      <button onClick={swap} aria-label="Swap home and away">⇄</button>
      <span className="versus-club"><ClubSelect label="Away club" value={away} onChange={(v) => pick("away", v)} /><Crest team={away} /></span>
    </div>
  );
}
