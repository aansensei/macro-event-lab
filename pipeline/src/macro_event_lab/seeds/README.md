# Seeds

Small hand-checked reference tables for published schedules.

## fomc_meetings.csv

FOMC meetings 2021 to 2027 from the Federal Reserve's calendar page,
https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm (retrieved 2026-10-26).

- `statement_date`: for held meetings, the date in the statement's URL (`monetaryYYYYMMDDa.htm`); for future meetings, the last day of the meeting.
- `meeting_type`: `scheduled_meeting` or `notation_vote` (no meeting; not used for the release calendar because no release time is published for it).
- `has_sep`: the meeting comes with a Summary of Economic Projections (asterisk on the Fed page).
- `status`: `held` (statement published), `scheduled`, or `tentative` (the Fed marks next year's dates tentative until confirmed at the preceding meeting).

Statements of scheduled meetings are released at 2:00 p.m. Eastern (checked on the September 16, 2026 statement). Re-check the page after each meeting and when the next year's calendar is confirmed.

## release_dates_2027.csv

The 36 official 2027 release dates for the Employment Situation, CPI and GDP,
checked on 2026-12-12 against the BLS and BEA schedules:

- https://www.bls.gov/schedule/news_release/empsit.htm
- https://www.bls.gov/schedule/news_release/cpi.htm
- https://www.bea.gov/news/schedule/next-year

`release` identifies the release, `release_date` is its publication date and
`source_url` records the official schedule. All releases occur at 8:30 a.m.
in New York and are stored in UTC with daylight saving time applied.

These rows use `source=seed:release_dates_2027.csv`. A seed row is used only
when FRED has no date for that release in the same calendar year and month.
