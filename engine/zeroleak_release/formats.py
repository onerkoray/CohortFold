"""Strict, local Arrow IPC file and Parquet adapters; no dataset discovery."""
from contextlib import contextmanager
from pathlib import Path
import stat
import pyarrow as pa
import pyarrow.parquet as pq

BATCH = 8192
MAX_FILE = 8 * 1024**3
MAX_ROWS = 10_000_000
MAX_BATCH = 128 * 1024**2
MAX_GROUP = 256 * 1024**2
MAX_CELL = 1024**2
EXT = {"parquet": ".parquet", "arrow": ".arrow"}

class Rejected(Exception):
    pass

def require(condition, code):
    if not condition:
        raise Rejected(code)

def regular(path):
    path = Path(path)
    require(not path.is_symlink() and stat.S_ISREG(path.stat().st_mode), "not_regular_file")
    require(path.stat().st_size <= MAX_FILE, "file_limit")
    return path

def table_path(directory, name, fmt):
    return Path(directory) / (name + EXT[fmt])

def check_schema(schema, columns):
    require(len(schema.names) == len(set(schema.names)) and set(schema.names) == set(columns), "schema_columns")
    for name, spec in columns.items():
        t = schema.field(name).type
        kind = spec["data_type"]
        ok = (kind == "text" and t == pa.string() or
              kind == "integer" and t == pa.int64() or
              kind == "boolean" and t == pa.bool_() or
              kind == "date" and t == pa.date32() or
              kind == "decimal" and pa.types.is_decimal128(t))
        require(ok, "schema_type")
    # No field or schema metadata is propagated.
    return pa.schema([pa.field(n, schema.field(n).type, nullable=columns[n]["nullable"]) for n in sorted(columns)])

@contextmanager
def reader(path, fmt, columns, clean_required=False):
    path = regular(path)
    with pa.OSFile(str(path), "rb") as source:
        if fmt == "parquet":
            r = pq.ParquetFile(source, pre_buffer=False, thrift_string_size_limit=8*1024**2,
                               thrift_container_size_limit=1000000, page_checksum_verification=True,
                               arrow_extensions_enabled=False)
            require(r.metadata.num_rows <= MAX_ROWS and r.metadata.num_row_groups <= 100000, "parquet_metadata_limit")
            for i in range(r.metadata.num_row_groups):
                require(r.metadata.row_group(i).total_byte_size <= MAX_GROUP, "row_group_limit")
            raw = r.iter_batches(batch_size=BATCH, use_threads=False)
            schema = r.schema_arrow
        else:
            r = pa.ipc.open_file(source)
            require(r.num_record_batches <= 100000, "ipc_batch_count")
            raw = (r.get_batch(i) for i in range(r.num_record_batches))
            schema = r.schema
        clean = check_schema(schema, columns)
        if clean_required:
            require(schema.equals(clean, check_metadata=True), "output_schema_metadata")
            if fmt == "parquet":
                require(set(r.metadata.metadata or {}) <= {b"ARROW:schema"}, "output_file_metadata")
        def batches():
            count = 0
            for b in raw:
                require(b.nbytes <= MAX_BATCH and b.num_rows <= MAX_ROWS, "decoded_batch_limit")
                b = b.select(clean.names)
                for name in clean.names:
                    a = b.column(clean.get_field_index(name))
                    require(columns[name]["nullable"] or a.null_count == 0, "nonnull_violation")
                    if pa.types.is_string(a.type):
                        # Arrow kernels avoid per-cell Python string materialization for limits.
                        import pyarrow.compute as pc
                        m = pc.max(pc.binary_length(a)).as_py()
                        require(m is None or m <= MAX_CELL, "cell_limit")
                count += b.num_rows
                require(count <= MAX_ROWS, "row_limit")
                for offset in range(0, b.num_rows, BATCH):
                    yield b.slice(offset, BATCH)
        yield clean, batches()

@contextmanager
def writer(path, fmt, schema):
    if fmt == "parquet":
        with pq.ParquetWriter(path, schema, compression="zstd", write_statistics=False,
                              write_page_checksum=True, store_schema=True) as w:
            yield lambda b: w.write_batch(b, row_group_size=BATCH)
    else:
        with pa.OSFile(str(path), "wb") as sink:
            with pa.ipc.new_file(sink, schema) as w:
                yield w.write_batch
