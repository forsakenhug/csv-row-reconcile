# CSV Row Reconcile

Detect silent record loss or changed values by comparing a real export to an independent inventory. A well-formed CSV can still be missing records.

```sh
python csv_row_reconcile.py examples/expected.csv examples/exported.csv --key id --field title
```

The sample contains an ASCII control and a title with an emoji. Its exported CSV is valid but omits that second row. Exit 1 includes the missing key. Exit 0 means the selected columns and key set match; exit 2 means the input or schema cannot be compared. Repeat `--field` to check additional columns. Row order and unrelated columns do not matter. The checker accepts UTF-8 with an optional BOM and quoted multiline fields. Values are compared exactly; it doesn't normalize Unicode.

Create the expected inventory independently rather than from a second copy of the same filtered export. Choose **all columns** when the default export doesn't include stable IDs. The tool never edits an export and does not report original field values. Reported keys can still be sensitive; use fictional IDs when sharing results.


## Numeric precision

Use `--decimal-field` for columns that should retain the same numeric value
even if their formatting changes. The checker accepts exact decimal and
exponent notation; `0.0200` and `2e-2` match, but `0.027` and `0` do not.
Trailing percent signs are allowed, and both values must use the same unit.
A blank is different from zero. Other selected columns still compare as text.

```sh
python csv_row_reconcile.py expected.csv exported.csv --key ID \
  --decimal-field 'Duration (s)' --decimal-field 'AI Credits'
```

With the [Waza v0.42.9 exporter](https://github.com/microsoft/waza/blob/1240a175e7caeefc20451eef396fbafc8f8172b6/web/src/lib/export.ts)
and synthetic API values, this detected duration loss without flagging the
unchanged credits. The same check found rounded task and grader scores in
the detail export. A stub captured two identical download names separately;
the CSV reconciler does not check filenames. See [Waza #1547](https://github.com/microsoft/waza/issues/1547).

## Export archives

Audit a CSV inside a ZIP without extracting the archive:

```sh
python csv_row_reconcile.py expected.csv source.zip --zip-member plots/heatmap_plot_data.csv --key row --field S1
```

Provide the member's exact name, a separately assembled expected inventory, and the exported row-label column. Duplicate ZIP names, nonexistent members, encrypted members, and members larger than 32 MiB are rejected. Row order is still ignored; selected columns are compared by key.

For [VizModules #410](https://github.com/j-andrews7/VizModules/issues/410), a synthetic heatmap export with all numeric rows but no label column exits 2; including the expected labels exits 0. The examples do not execute R or VizModules.


## Capped report lists

When an on-screen list deliberately shows just the first N records, compare a
full independent CSV inventory in the intended display order with a CSV
snapshot of the visible rows. Provide the actual total announced on screen:

    python csv_row_reconcile.py all_sales.csv visible_sales.csv --key id --window-limit 200 --reported-total 350

The checker requires the total to match the full inventory and the visible
keys and selected fields to match the first N rows, including order. If no
total is announced, leave that argument out and the command exits 2 rather
than guessing. Use the same filter for the inventory and visible list, without
accidentally removing voided records that the view is intended to include.
This mode checks supplied observations; it does not scrape the UI or test
the formatting or translation of the count label.

The test suite exercises synthetic SQLite rows at 0, 199, 200, 201 and 350
records, with voided sales included in the list, plus missing/reordered
rows and incorrect totals. Inspired by [Rafta #3](https://github.com/hobeser/rafta/issues/3).
The tests are not a run of the PHP application.
