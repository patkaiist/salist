import pandas as pd
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent

PROTOKHM_SLNOS = [
    395, 84, 384, 72, 57, 373, 201, 339, 377, 111, 61, 329, 355, 152, 333, 620,
    43, 278, 143, 467, 28, 11, 45, 73, 188, 484, 394, 29, 471, 2673, 335, 8,
    337, 287, 13, 2839, 5, 70, 97, 177, 18, 16, 55, 51, 428, 208, 363, 22, 19,
    121, 203, 79, 95, 67, 300, 2237, 227, 36, 499, 42, 1444, 279, 477, 219, 160,
]


def _parse_int_column(series: pd.Series, col_name: str) -> tuple[pd.Series, bool]:
    stripped = series.str.strip()
    non_empty = stripped != ''
    numeric = pd.to_numeric(stripped.where(non_empty), errors='coerce')
    invalid_mask = non_empty & (numeric.isna() | (numeric % 1 != 0))
    has_error = False
    if invalid_mask.any():
        has_error = True
        bad_rows = ', '.join(
            f"row {i + 2} ({stripped.iloc[i]!r})" for i in stripped[invalid_mask].index
        )
        print(f"Error: non-integer {col_name} at {bad_rows}", file=sys.stderr)
        return pd.Series(pd.NA, index=series.index, dtype='Int64'), has_error
    return numeric.astype('Int64'), has_error


def process_concepts():
    input_path = BASE_DIR / 'concepts.tsv'
    df = pd.read_csv(input_path, sep='\t', dtype=str, keep_default_na=False)

    has_errors = False

    for col in ('slno', 'stage', 'concepticon_id'):
        if col in df.columns:
            df[col], parse_err = _parse_int_column(df[col], col)
            has_errors = has_errors or parse_err

    for col in ('slno', 'stage'):
        if col in df.columns:
            missing_idx = df.index[df[col].isna()]
            if len(missing_idx) > 0:
                has_errors = True
                rows = ', '.join(str(i + 2) for i in missing_idx)
                print(f"Error: missing {col} at rows: {rows}", file=sys.stderr)

    if 'concept_id' in df.columns:
        cid_series = df['concept_id'].str.strip()
        missing_cids = df.index[cid_series == '']
        if len(missing_cids) > 0:
            has_errors = True
            rows = ', '.join(str(i + 2) for i in missing_cids)
            print(f"Error: missing concept_id at rows: {rows}", file=sys.stderr)

        non_empty = cid_series[cid_series != '']
        dup_cids = non_empty[non_empty.duplicated(keep=False)]
        for cid, group in dup_cids.groupby(dup_cids, sort=False):
            has_errors = True
            if 'slno' in df.columns:
                slnos = ', '.join(str(v) for v in df.loc[group.index, 'slno'])
                print(f"Error: duplicate concept_id '{cid}' at slno: {slnos}", file=sys.stderr)
            else:
                rows = ', '.join(str(i + 2) for i in group.index)
                print(f"Error: duplicate concept_id '{cid}' at rows: {rows}", file=sys.stderr)

    if 'slno' in df.columns:
        non_null_slno = df['slno'].dropna()
        dup_slnos = non_null_slno[non_null_slno.duplicated(keep=False)]
        for slno, group in dup_slnos.groupby(dup_slnos, sort=False):
            has_errors = True
            if 'concept_id' in df.columns:
                cids = ', '.join(str(v) for v in df.loc[group.index, 'concept_id'])
                print(f"Error: duplicate slno {slno} (concept_id: {cids})", file=sys.stderr)
            else:
                rows = ', '.join(str(i + 2) for i in group.index)
                print(f"Error: duplicate slno {slno} at rows: {rows}", file=sys.stderr)

        seen_proto: set[int] = set()
        dup_proto = [s for s in PROTOKHM_SLNOS if s in seen_proto or seen_proto.add(s)]
        if dup_proto:
            has_errors = True
            print(f"Error: duplicate slno in PROTOKHM_SLNOS: {', '.join(map(str, dup_proto))}", file=sys.stderr)

        present_slnos = set(non_null_slno.tolist())
        missing_proto = [s for s in PROTOKHM_SLNOS if s not in present_slnos]
        if missing_proto:
            has_errors = True
            print(f"Error: PROTOKHM_SLNOS missing from concepts.tsv: {', '.join(map(str, missing_proto))}", file=sys.stderr)

    if has_errors:
        print("Aborting: fix validation errors before exporting.", file=sys.stderr)
        sys.exit(1)

    columns_to_drop = []
    for col in ['ok', 'inc', 'se-tone', 'old', 'Wolam.1', 'Lainong.1', 'Lainong.2', 'Lainong.3', 'Unnamed: 41', 'Unnamed: 42', 'Unnamed: 43', 'Unnamed: 44', 'Muishaung', 'Wolam', 'Wolam', 'Thang', 'Patsho', 'Peshu', 'Nokhu', 'Pasaung', 'Kingphu', 'mak-maky1236-khalai1', 'mak-maky1236-khalai2', 'mak-maky1236-santong1', 'mak-maky1236-santong2', 'Kuku', 'Lainong', 'Lainong', 'Lainong', 'Lainong', 'Lainong (Khamti)', 'Lainong (Lahe)', 'Lainong (Long Kyan Nok Kone)', 'Lainong (Anbaw)', 'Lainong (Hwi Thaik)', 'Lainong (Wan Ton Tha Mai)', 'Lainong (Nok Nyo Kha Shang)', 'Ponyo (Ponyo Nok Inn)', 'Ponyo (Lang Kheng)', 'Gongwan (Solo Nok Kone)', 'Khiamniungan (Pasaung)', 'Makyam (Makyam)', 'Makyam (Khale)', 'Makyam (Santhong)', 'Makyam (Kuku Nokkone)']:
        if col in df.columns:
            columns_to_drop.append(col)

    for col in df.columns:
        if col.endswith('_r'):
            columns_to_drop.append(col)

    df = df.drop(columns=columns_to_drop, errors='ignore')

    lists_dir = BASE_DIR / 'lists'
    lists_dir.mkdir(exist_ok=True)
    written_files: set[Path] = set()

    for max_stage in (0, 1, 2, 3, 4, 5, None):
        if max_stage is None:
            filtered_df = df
        elif max_stage == 0:
            filtered_df = df[df['stage'] == 0]
        else:
            filtered_df = df[df['stage'] <= max_stage]

        row_count = len(filtered_df)
        if row_count == 0:
            continue

        if max_stage is None:
            out_path = lists_dir / 'salist_full.tsv'
        else:
            out_path = lists_dir / f"salist_{row_count}.tsv"

        filtered_df.to_csv(out_path, sep='\t', index=False)
        written_files.add(out_path)
        print(f"Wrote {out_path.relative_to(BASE_DIR)} ({row_count} rows)")

    order = {slno: i for i, slno in enumerate(PROTOKHM_SLNOS)}
    protokhm_df = df[df['slno'].isin(order)].sort_values(
        'slno', key=lambda s: s.map(order)
    )
    protokhm_path = lists_dir / 'salist_protokhm.tsv'
    protokhm_df.to_csv(protokhm_path, sep='\t', index=False)
    written_files.add(protokhm_path)
    print(f"Wrote {protokhm_path.relative_to(BASE_DIR)} ({len(protokhm_df)} rows)")

    for existing in sorted(lists_dir.glob('salist_*.tsv')):
        if existing not in written_files:
            existing.unlink()
            print(f"Removed stale file {existing.relative_to(BASE_DIR)}")


if __name__ == "__main__":
    process_concepts()
