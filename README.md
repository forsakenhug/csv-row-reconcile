# CSV Row Reconcile

Detect silent record loss or changed values by comparing a real export to an independent inventory. A well-formed CSV can still be missing records.

```sh
python csv_row_reconcile.py examples/expected.csv examples/exported.csv --key id --field title
```

The sample contains an ASCII control and a title with an emoji. Its exported CSV is valid but omits that second row. Exit 1 includes the missing key. Exit 0 means the selected columns and key set match; exit 2 means the input or schema cannot be compared. Repeat `--field` to check additional columns. Row order and unrelated columns do not matter. The checker accepts UTF-8 with an optional BOM and quoted multiline fields. Values are compared exactly; it doesn't normalize Unicode.

Create the expected inventory independently rather than from a second copy of the same filtered export. Choose **all columns** when the default export doesn't include stable IDs. The tool never edits an export and does not report original field values. Reported keys can still be sensitive; use fictional IDs when sharing results.
