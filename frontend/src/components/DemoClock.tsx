import { api } from "../api";
import { formatInstant } from "../format";
import { useAction } from "../state";
import { BROWSER_TIMEZONE } from "./TimezoneInput";

export function DemoClock({ now }: { now: string }) {
  const { busy, run } = useAction();
  const move = (minutes: number | null) =>
    run(async () => {
      await api.moveClock(minutes);
    });
  return (
    <div className="clock-bar">
      <span>
        Demo clock: <strong>{formatInstant(now, BROWSER_TIMEZONE)}</strong>
      </span>
      <div className="actions">
        <button disabled={busy} onClick={() => move(60)}>
          Skip 1 hour
        </button>
        <button disabled={busy} onClick={() => move(60 * 24)}>
          Skip 1 day
        </button>
        <button disabled={busy} onClick={() => move(null)}>
          Use real time
        </button>
      </div>
    </div>
  );
}
