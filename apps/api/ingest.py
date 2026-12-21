import csv
from io import BytesIO, StringIO
from zipfile import ZipFile
import pandas as pd
import pyarrow.parquet as pq
import pyarrow as pa
import openpyxl

MAX = 4 * 1024**2
ROWS = 20000
COLS = 60


def check(ok):
    if not ok:
        raise ValueError("Invalid file or resource limit")


def from_rows(rows):
    names = next(rows)
    check(
        0 < len(names) <= COLS
        and all(isinstance(k, str) and k.strip() and len(k) <= 80 for k in names)
    )
    check(len(set(names)) == len(names))
    data = []
    for row in rows:
        check(len(row) == len(names) and len(data) < ROWS)
        data.append(row)
    return pd.DataFrame(data, columns=names)


def bounded_workbook(stream, limit=24 * 1024**2):
    # Never give the original archive to the XML reader. Repack as stored
    # entries, with a shared byte budget and CRC verification on every read.
    out = BytesIO()
    with ZipFile(stream) as source, ZipFile(out, "w") as target:
        entries = source.infolist()
        check(
            len(entries) <= 180
            and len({i.filename.casefold() for i in entries}) == len(entries)
        )
        for item in entries:
            name = item.filename.lower()
            check(
                not name.startswith("/")
                and ".." not in name
                and chr(92) not in name
                and not name.endswith((".bin", ".xlsm"))
                and "externallinks" not in name
                and not item.flag_bits & 1
                and item.compress_type in (0, 8)
            )
            check(item.file_size <= min(limit, max(1024, 150 * item.compress_size)))
            with source.open(item) as reader, target.open(item.filename, "w") as writer:
                total = 0
                while block := reader.read(min(65536, limit + 1)):
                    limit -= len(block)
                    total += len(block)
                    check(limit >= 0 and total <= item.file_size)
                    writer.write(block)
                check(total == item.file_size)
    out.seek(0)
    return out


def parse(raw, ext, text_columns=()):
    check(0 < len(raw) <= MAX)
    stream = BytesIO(raw)
    if ext == "csv":
        s = raw.decode("utf-8-sig")
        check("\x00" not in s)
        d = from_rows(csv.reader(StringIO(s, newline=""), strict=True))
        d = d.replace("", None)
    elif ext == "xlsx":
        stream = bounded_workbook(stream)
        wb = openpyxl.load_workbook(
            stream, read_only=True, data_only=False, keep_links=False
        )
        ws = wb.worksheets[0]
        check((ws.max_row or 0) <= ROWS + 1 and (ws.max_column or 0) <= COLS)

        def rows():
            for row in ws.rows:
                check(all(cell.data_type not in ("f", "e") for cell in row))
                yield [cell.value for cell in row]

        try:
            d = from_rows(rows())
        finally:
            wb.close()
    elif ext == "parquet":
        pf = pq.ParquetFile(
            stream,
            thrift_string_size_limit=1000000,
            thrift_container_size_limit=20000,
            arrow_extensions_enabled=False,
        )
        md = pf.metadata
        check(
            md.num_rows <= ROWS and md.num_columns <= COLS and md.num_row_groups <= 1000
        )
        check(
            sum(md.row_group(i).total_byte_size for i in range(md.num_row_groups))
            <= 24 * 1024**2
        )
        check(
            all(
                pa.types.is_string(f.type)
                or pa.types.is_integer(f.type)
                or pa.types.is_floating(f.type)
                or pa.types.is_boolean(f.type)
                or pa.types.is_temporal(f.type)
                for f in pf.schema_arrow
            )
        )
        d = (
            pf.read(use_threads=False)
            .replace_schema_metadata(None)
            .to_pandas(ignore_metadata=True)
        )
    else:
        raise ValueError("Unsupported format")
    check(0 < len(d) <= ROWS and 0 < len(d.columns) <= COLS and d.columns.is_unique)
    check(d.memory_usage(deep=True).sum() <= 48 * 1024**2)
    for k, s in d.items():
        check(
            isinstance(k, str)
            and 0 < len(k) <= 80
            and k.isprintable()
            and k.strip() == k
        )
        if pd.api.types.is_datetime64_any_dtype(s) or pd.api.types.is_timedelta64_dtype(
            s
        ):
            s = s.astype("string")
        if not pd.api.types.is_numeric_dtype(s):
            s = s.map(lambda v: None if pd.isna(v) or not str(v).strip() else str(v))
            check(all(len(v) <= 256 and v.isprintable() for v in s.dropna()))
            v = pd.to_numeric(s, errors="coerce")
            if (
                k not in text_columns
                and s.count()
                and v.count() == s.count()
                and not s.dropna().str.match(r"^0\d").any()
            ):
                s = v
        if pd.api.types.is_numeric_dtype(s):
            check((s.dropna().astype(float).abs() <= 1e50).all())
            if pd.api.types.is_bool_dtype(s):
                s = s.astype(int)
        d[k] = s
    return d
