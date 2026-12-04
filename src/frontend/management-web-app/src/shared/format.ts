const nf = new Intl.NumberFormat('en-GB');

/** Integer with Vietnamese grouping; `—` for a missing value. */
export const fmt = (value: number | null | undefined) => (value == null ? '—' : nf.format(value));
