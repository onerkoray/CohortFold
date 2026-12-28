"""Create only synthetic Arrow/Parquet demo inputs, without overwriting files."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from benchmarks.relational_benchmark import gen
def main():
    p=argparse.ArgumentParser()
    p.add_argument("directory",type=Path)
    p.add_argument("--format",choices=["arrow","parquet"],default="parquet")
    a=p.parse_args()
    a.directory.mkdir(mode=0o700)
    gen(a.directory,a.format,10,100)
    print("Created 10 synthetic customers and 100 orders.")
if __name__=="__main__":main()
