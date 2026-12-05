import argparse
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import MaxNLocator

# ---------------------------------------------------------------------------
# Canonical labels from the codebook. Spelling variants seen in the pilot
# sheets are mapped onto these. Edit here if the codebook changes.
# ---------------------------------------------------------------------------
PRIMARY = [
    "Accepted and Applied",
    "Rejected or Rebutted",
    "Questioned or Discussed",
    "Tested or Verified",
    "Disclosure Requested",
    "No Engagement",
]
SECONDARY = [
    "AI Reviewer",
    "AI Assisted - Disclosed",
    "AI Assisted - Disclosed Later",
]
SIGNALS = ["ai_bot", "ai_keyword", "assisted_by_tag", "linked_commit_only"]

PRIMARY_ALIASES = {
    "accepted and applies": "Accepted and Applied",
}


def _key(s):
    """Lowercase, trim, and unify separators so variants compare equal."""
    return " ".join(str(s).strip().lower().replace(",", " -").replace(" - -", " -").split())


PRIMARY_LOOKUP = {_key(p): p for p in PRIMARY} | {_key(k): v for k, v in PRIMARY_ALIASES.items()}
SECONDARY_LOOKUP = {_key(s): s for s in SECONDARY}


def read_labels(path):
    """Read a labels CSV tolerantly: extra trailing empty fields are dropped."""
    csv.field_size_limit(10**9)
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    header = [h.strip() for h in rows[0]]
    needed = {"thread_number", "primary_category", "secondary_category", "not_genai_flag"}
    missing = needed - set(header)
    if missing:
        raise SystemExit(f"ERROR: {path} doesn't look like the labels file (missing columns: "
                         f"{', '.join(sorted(missing))}). Check that --labels points to the final labeled dataset.")
    n = len(header)
    fixed, warnings = [], []
    for line_no, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        if len(row) > n:
            extra = row[n:]
            if any(cell.strip() for cell in extra):
                warnings.append(f"line {line_no}: {len(row)} fields, expected {n}; extras kept in notes")
                row = row[: n - 1] + [",".join(row[n - 1 :])]
            else:
                row = row[:n]
        row = row + [""] * (n - len(row))
        fixed.append(row)
    return pd.DataFrame(fixed, columns=header).fillna(""), warnings


def normalize(df):
    """Map labels onto codebook names and collect anything unrecognized."""
    problems = []
    df = df.copy()
    df["thread_number"] = df["thread_number"].str.strip()
    df["is_not_genai"] = df["not_genai_flag"].str.strip().str.lower().isin(["yes", "y", "true", "1"])

    def map_label(value, lookup, column, thread):
        if not str(value).strip():
            return ""
        out = lookup.get(_key(value))
        if out is None:
            problems.append(f"thread {thread}: unrecognized {column} '{value}'")
            return "UNRECOGNIZED"
        return out

    df["primary"] = [map_label(v, PRIMARY_LOOKUP, "primary_category", t)
                     for v, t in zip(df["primary_category"], df["thread_number"])]
    df["secondary"] = [map_label(v, SECONDARY_LOOKUP, "secondary_category", t)
                       for v, t in zip(df["secondary_category"], df["thread_number"])]

    for _, r in df.iterrows():
        if not r["is_not_genai"] and (not r["primary"] or not r["secondary"]):
            problems.append(f"thread {r['thread_number']}: GenAI thread missing a primary or secondary label")
        if r["is_not_genai"] and r["primary"]:
            problems.append(f"thread {r['thread_number']}: flagged Not-GenAI but has a primary label")
    dupes = df["thread_number"][df["thread_number"].duplicated()].unique()
    for t in dupes:
        problems.append(f"thread {t}: appears more than once")
    return df, problems


def attach_signals(df, signals_path):
    """Add strongest_signal from a separate file (e.g. zephyr_derived.csv).

    The file can be large; only its thread-number column and strongest_signal
    are read. The thread-number column may be named thread_number or number;
    otherwise the first column is used.
    """
    if signals_path:
        header = pd.read_csv(signals_path, nrows=0).columns
        if "strongest_signal" not in header:
            raise SystemExit(f"ERROR: {signals_path} has no strongest_signal column")
        id_col = next((c for c in ("thread_number", "number") if c in header), header[0])
        sig = pd.read_csv(signals_path, usecols=[id_col, "strongest_signal"], dtype=str).fillna("")
        sig = sig.rename(columns={id_col: "thread_number"})
        sig["thread_number"] = sig["thread_number"].str.strip()
        sig = sig.drop_duplicates("thread_number")
        df = df.drop(columns=["strongest_signal"], errors="ignore").merge(sig, on="thread_number", how="left")
    if "strongest_signal" not in df.columns:
        return df, False
    df["strongest_signal"] = df["strongest_signal"].fillna("").str.strip().str.lower()
    return df, True


def freq_table(series, order, denom):
    counts = series.value_counts().reindex(order, fill_value=0)
    extra = series[~series.isin(order)].value_counts()
    counts = pd.concat([counts, extra])
    table = pd.DataFrame({"n": counts, "percent": (counts / denom * 100).round(1)})
    table.loc["Total"] = [table["n"].sum(), round(table["n"].sum() / denom * 100, 1)]
    table["n"] = table["n"].astype(int)
    table.index.name = "category"
    return table


def bar_chart(table, title, path):
    data = table.drop(index="Total")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bars = ax.barh(data.index[::-1], data["n"][::-1], color="#4C72B0")
    ax.bar_label(bars, labels=[f"{n} ({p}%)" for n, p in zip(data["n"][::-1], data["percent"][::-1])], padding=3)
    ax.set_xlabel("Threads")
    ax.set_title(title)
    ax.set_xlim(0, max(data["n"].max() * 1.3, 1))
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def by_signal(df, column, order):
    ct = pd.crosstab(df[column], df["strongest_signal"])
    ct = ct.reindex(index=[c for c in order if c in ct.index] + [c for c in ct.index if c not in order],
                    columns=[s for s in SIGNALS if s in ct.columns] + [s for s in ct.columns if s not in SIGNALS],
                    fill_value=0)
    ct.loc["Total"] = ct.sum()
    ct["Total"] = ct.sum(axis=1)
    return ct


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--labels", required=True, help="labeled dataset CSV")
    ap.add_argument("--signals", help="optional CSV with a thread number column and strongest_signal, e.g. final_dataset.csv")
    ap.add_argument("--out", default="results", help="output folder")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    raw, read_warnings = read_labels(args.labels)
    df, problems = normalize(raw)
    problems = read_warnings + problems
    df, has_signal = attach_signals(df, args.signals)

    total = len(df)
    excluded = int(df["is_not_genai"].sum())
    genai = df[~df["is_not_genai"]].copy()
    genai[["primary", "secondary"]] = genai[["primary", "secondary"]].replace("", "(missing label)")
    denom = len(genai)

    lines = [
        f"Input: {args.labels}",
        f"Threads in file: {total}",
        f"Excluded as Not-GenAI: {excluded}",
        f"Denominator (GenAI threads analyzed): N = {denom}",
        "",
    ]

    t1 = freq_table(genai["primary"], PRIMARY, denom)
    t2 = freq_table(genai["secondary"], SECONDARY, denom)
    t3 = pd.crosstab(genai["primary"], genai["secondary"], margins=True, margins_name="Total")
    def _order(labels, canon):
        return [c for c in canon if c in labels] + [c for c in labels if c not in canon + ["Total"]] + ["Total"]
    t3 = t3.reindex(index=_order(list(t3.index), PRIMARY), columns=_order(list(t3.columns), SECONDARY))

    t1.to_csv(out / "T1_primary_frequencies.csv")
    t2.to_csv(out / "T2_secondary_frequencies.csv")
    t3.to_csv(out / "T3_primary_by_secondary.csv")
    bar_chart(t1, f"Primary category (N = {denom} GenAI threads)", out / "F1_primary_frequencies.png")
    bar_chart(t2, f"Secondary category (N = {denom} GenAI threads)", out / "F2_secondary_frequencies.png")

    lines += [f"T1 Primary category frequencies (N = {denom})", t1.to_string(), "",
              f"T2 Secondary category frequencies (N = {denom})", t2.to_string(), "",
              f"T3 Primary x secondary (N = {denom})", t3.to_string(), ""]

    if has_signal:
        missing = genai[genai["strongest_signal"] == ""]["thread_number"].tolist()
        if missing:
            problems.append(f"{len(missing)} GenAI threads have no strongest_signal: {', '.join(missing)}")
        t4 = by_signal(genai, "primary", PRIMARY)
        t5 = by_signal(genai, "secondary", SECONDARY)
        t4.to_csv(out / "T4_primary_by_signal.csv")
        t5.to_csv(out / "T5_secondary_by_signal.csv")

        plot = t4.drop(index="Total", columns="Total")
        fig, ax = plt.subplots(figsize=(9, 5))
        plot.plot(kind="bar", ax=ax, width=0.8)
        ax.set_ylabel("Threads")
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        ax.set_xlabel("")
        ax.set_title(f"Primary category by strongest signal (N = {denom} GenAI threads)")
        ax.legend(title="Strongest signal")
        plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
        fig.tight_layout()
        fig.savefig(out / "F3_primary_by_signal.png", dpi=200)
        plt.close(fig)

        lines += [f"T4 Primary category by strongest signal (N = {denom})", t4.to_string(), "",
                  f"T5 Secondary category by strongest signal (N = {denom})", t5.to_string(), ""]
    else:
        lines += ["T4, T5, F3 skipped: no strongest_signal column and no --signals file given.", ""]

    lines += ["Data checks:"] + ([f"  - {p}" for p in problems] or ["  none"])
    report = "\n".join(lines)
    (out / "report.txt").write_text(report + "\n", encoding="utf-8")
    print(f"results saved to {out}/")
    for p in problems:
        print(f"DATA CHECK: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
