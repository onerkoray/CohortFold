"""Bounded in-memory analysis only; source and candidate data never written."""
import pyarrow as pa
from zeroleak_release.formats import require, reader, table_path
from zeroleak_release.transform import apply, output_schema
from .spec import MAX_ROWS,MAX_CELLS,MAX_BYTES

def checked_tables(c,directory,fmt,policy=None):
    tables={};rows=cells=bytes_=0
    for t,table in sorted(c["tables"].items()):
        cols={n:v for n,v in table["columns"].items() if policy is None or policy["rules"][t+"."+n]["kind"]!="drop"}
        with reader(table_path(directory,t,fmt),fmt,cols,policy is not None) as (schema,batches):
            result=[]
            for b in batches:
                rows+=b.num_rows;cells+=b.num_rows*b.num_columns;bytes_+=b.nbytes
                require(rows<=MAX_ROWS and cells<=MAX_CELLS and bytes_<=MAX_BYTES,"analysis_resource_limit")
                result.append(pa.RecordBatch.from_arrays(list(b.columns),schema=schema))
            tables[t]=pa.Table.from_batches(result,schema=schema)
    return tables

def transform_tables(c,p,key,source):
    out={};bytes_=0
    for t,table in source.items():
        schema=output_schema(table.schema,t,p["rules"])
        bs=[]
        for batch in table.to_batches(max_chunksize=8192):
            b=apply(batch,schema,t,c,p,key)
            bytes_+=b.nbytes;require(bytes_<=MAX_BYTES,"analysis_resource_limit");bs.append(b)
        out[t]=pa.Table.from_batches(bs,schema=schema)
    return out

class Dataset:
    """Exact typed tuple equality. Independent of Phase 3 hashed SQLite indexing."""
    def __init__(self,c,tables):
        self.contract=c
        self.columns={t:set(table.column_names) for t,table in tables.items()}
        self.rows={t:table.to_pylist() for t,table in tables.items()}
        self.pk={}
        for t,s in c["tables"].items():
            pk=s["primary_key"];idx={}
            if pk:
                require(set(pk)<=self.columns[t],"missing_primary_key")
                for r in self.rows[t]:
                    v=tuple(r[n] for n in pk)
                    require(None not in v,"null_primary_key")
                    require(v not in idx,"duplicate_primary_key");idx[v]=r
            self.pk[t]=idx
        for rel in c["relations"].values():
            a,b=rel["from_table"],rel["to_table"];ac,bc=rel["from_columns"],rel["to_columns"]
            require(set(ac)<=self.columns[a] and set(bc)<=self.columns[b],"missing_foreign_key")
            for x,y in zip(ac,bc):
                require(tables[a].schema.field(x).type==tables[b].schema.field(y).type,"foreign_key_physical_type_mismatch")
            for r in self.rows[a]:
                v=tuple(r[n] for n in ac)
                if all(x is None for x in v):continue
                require(None not in v,"partial_null_foreign_key")
                require(v in self.pk[b],"orphan_foreign_key")
