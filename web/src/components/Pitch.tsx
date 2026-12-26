// A club's most valuable player in each position, set out on a pitch.
import { clubStyle, type Player } from "../data";

// Each spot: how far across and down the pitch (%), the roles that fit it, and who can fill in
const SPOTS: { x: number; y: number; roles: string[]; cover?: string[] }[] = [
  { x: 50, y: 13, roles: ["Centre-Forward"] },
  { x: 17, y: 22, roles: ["Left Winger", "Left Midfield"], cover: ["Right Winger", "Right Midfield"] },
  { x: 83, y: 22, roles: ["Right Winger", "Right Midfield"], cover: ["Left Winger", "Left Midfield"] },
  { x: 50, y: 37, roles: ["Attacking Midfield", "Central Midfield"] },
  { x: 27, y: 48, roles: ["Central Midfield", "Defensive Midfield", "Attacking Midfield"] },
  { x: 73, y: 48, roles: ["Defensive Midfield", "Central Midfield", "Attacking Midfield"] },
  { x: 13, y: 67, roles: ["Left-Back"] },
  { x: 37, y: 71, roles: ["Centre-Back"] },
  { x: 63, y: 71, roles: ["Centre-Back"] },
  { x: 87, y: 67, roles: ["Right-Back"] },
  { x: 50, y: 88, roles: ["Goalkeeper"] },
];

/** Put players on the pitch, most valuable first. Spots nobody fits stay empty. */
function eleven(players: Player[]) {
  const spots: (Player | undefined)[] = SPOTS.map(() => undefined);
  const byValue = [...players].sort((a, b) => b.value - a.value);

  // Everyone's own position first, then spare wingers can switch sides
  for (const list of ["roles", "cover"] as const) {
    for (const p of byValue) {
      if (spots.includes(p)) continue;
      const rank = (i: number) => (SPOTS[i][list] ?? []).indexOf(p.role ?? "");
      const free = SPOTS.map((_, i) => i).filter((i) => !spots[i] && rank(i) >= 0).sort((a, b) => rank(a) - rank(b));
      if (free.length) spots[free[0]] = p;
    }
  }
  return spots;
}

export default function Pitch({ team, players }: { team: string; players: Player[] }) {
  return (
    <ul className="pitch" style={clubStyle(team)} aria-label="Most valuable player in each position">
      {eleven(players).map((p, i) => (
        <li key={i} aria-hidden={!p} style={{ left: `${SPOTS[i].x}%`, top: `${SPOTS[i].y}%` }}>
          {p ? <><b>€{Math.round(p.value)}m</b><span>{p.name}</span></> : <b className="empty" />}
        </li>
      ))}
    </ul>
  );
}
