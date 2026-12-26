export const BROWSER_TIMEZONE = Intl.DateTimeFormat().resolvedOptions().timeZone;
const TIMEZONES = Intl.supportedValuesOf("timeZone");

export function TimezoneInput({
  value,
  onChange,
}: {
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <>
      <input
        required
        list="timezones"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
      <datalist id="timezones">
        {TIMEZONES.map((name) => (
          <option key={name} value={name} />
        ))}
      </datalist>
    </>
  );
}
