// explains the impossible payroll forecasts for May 2020 next to the places that show them
export function PandemicNote({ target, period }: { target: string; period?: string }) {
  if (target !== "payrolls" || (period !== undefined && !period.startsWith("2020-05"))) return null;
  return (
    <p className="t-micro muted pandemic-note">
      <strong>About May 2020:</strong> the forecasts near minus 114 million jobs come mostly from the COVID shock. April 2020 first reported a loss of 20.5 million jobs, far outside anything in the training data, and the linear models multiplied it into an impossible number. May then added 2.5 million as businesses reopened, which was not in their inputs.
    </p>
  );
}
