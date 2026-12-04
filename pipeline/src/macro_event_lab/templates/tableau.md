# Macro Event Lab: Tableau starter

This is a set of public CSV tables and a recipe, not a Tableau workbook or a published dashboard. It contains historical replay results, not the prospective forecast ledger. Results are preliminary and name no winner.

The four CSV files are unchanged copies of the public exports. manifest.json records their columns, row counts, byte sizes, SHA-256 hashes and the arena information date. The ZIP member dates are fixed for reproducibility; they are not data freshness dates.

## Import

1. Extract the archive to one folder. In Tableau, choose the Text File connection and open arena_scores.csv. The separator is a comma, the text qualifier is a double quote and text is UTF-8. Decimal values use a period. Check the field types before creating an extract.
2. Keep target, contestant_id, contestant, window and kind as text dimensions. Set period, made_on, start and end to Date. Counts are whole numbers; errors, forecasts and coverage are decimal measures. Empty numeric cells mean unavailable and must remain null. For settled and flagged, check whether Tableau inferred text or Boolean before using them as filters.
3. Add the other CSV files as separate data sources when needed. Do not join the four files into one physical table: forecast, score, revision and rolling window rows have different grains, so joins can multiply counts and errors. Do not union the files.

## View 1: accuracy with its sample

Use arena_scores.csv. Filter target to exactly one series and window to exactly one of all or clean. Put contestant on Rows and AVG(rmse) on Columns. Add n, mae and window to the tooltip. Keep an alphabetical display order and say that contestants can cover different periods. Never sum RMSE or average it across targets or evaluation windows. A displayed summary score cannot be recomputed by averaging the summary rows.

GDP errors are in annualized percentage points, CPI errors in monthly percentage points and payroll errors in thousands of jobs. The clean foundation window uses a repository date proxy, not proof of no pretraining overlap, and has short samples. This view is descriptive, not a ranking on matched samples.

## View 2: one forecast history

Use arena_forecasts.csv. Filter target and contestant_id to one value each. Put period on Columns as a continuous exact date, and AVG(forecast) and AVG(first_print) on Rows as separate lines. Leave missing cells as gaps. Add made_on to the tooltip. If adding interval bounds, keep them from the same contestant and period. Do not mix monthly observations with quarterly GDP.

## View 3: rolling coverage

Use monitoring.csv. Filter target and contestant to one value each and kind to coverage. Put end on Columns as a continuous exact date and AVG(coverage_90) on Rows, formatted as a percentage. Add a constant reference line at 0.90. Add n, start, coverage_90_lo and coverage_90_hi to the tooltip. GDP windows contain 20 quarters; the monthly targets use 36 months. The flag uses the unrounded Wilson upper bound. The exported bounds are rounded, so preserve the exported flag rather than recreating it at the rounding boundary. Overlapping windows and multiple comparisons make this descriptive, not a statistical test.

For revisions.csv, the employment series uses jobs rather than the thousands of jobs used by the arena. Keep series and unit filters visible. Do not combine its values with arena payroll values without an explicit unit conversion.

## Refresh and publication

Get a new archive after a public site rebuild, replace the CSV files together and refresh their data sources. Compare manifest.json and the site's Data status page before calling the data current. Downloaded files are a snapshot and do not auto refresh from this archive. No Tableau account, workbook upload or publication is performed by the pipeline.

Sources: ALFRED and FRED of the Federal Reserve Bank of St. Louis, and the Federal Reserve Bank of Philadelphia, Survey of Professional Forecasters (SPF). Used for non-commercial education and research. This project is independent and is not endorsed or certified by either institution.

Official Tableau instructions: [Text File connection](https://help.tableau.com/current/pro/desktop/en-us/examples_text.htm) and [Data Types](https://help.tableau.com/current/pro/desktop/en-us/datafields_typesandroles_datatypes.htm).
