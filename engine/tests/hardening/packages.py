"""Check the distribution integrity boundary with disposable fixtures."""
import hashlib
from pathlib import Path
import tempfile
from scripts.verify_package import check
from scripts.supply_chain import affected


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("invalid case passed")


with tempfile.TemporaryDirectory() as td:
    base=Path(td)
    root=base/"pkg"
    root.mkdir()
    manifest=root/"SHA256SUMS"
    (root/"a").write_bytes(b"ok")
    h=hashlib.sha256(b"ok").hexdigest()+"  "
    manifest.write_text(h+"a\n")
    assert check(root,True)==1
    (root/"b").write_bytes(b"ok")
    reject(lambda:check(root,True))
    (root/"b").unlink()
    (root/"a").write_bytes(b"no")
    reject(lambda:check(root))
    (root/"a").write_bytes(b"ok")
    for entry in ("","a\n"+h+"a","a\n"+h+"A","../a","/a","x//a","x/./a","C:/a","x\\a","SHA256SUMS"):
        manifest.write_text(h+entry+"\n")
        reject(lambda:check(root))
    (root/"inside").symlink_to(root,target_is_directory=True)
    manifest.write_text(h+"inside/a\n")
    reject(lambda:check(root))
    (root/"inside").unlink()
    (root/"link").symlink_to(root/"a")
    manifest.write_text(h+"link\n")
    reject(lambda:check(root))
    manifest.write_text("")
    reject(lambda:check(root))
    manifest.unlink()
    data=base/"real"
    data.write_text(h+"a\n")
    manifest.symlink_to(data)
    reject(lambda:check(root))
entry={"ranges":[{"type":"SEMVER","events":[{"introduced":"0"},{"fixed":"1.2.3"},
                                                {"introduced":"2.0.0"},{"last_affected":"2.0.1"}]}]}
assert [affected(x,entry) for x in ("1.2.2","1.2.3","2.0.0","2.0.1","2.0.2")]==[True,False,True,True,False]
reject(lambda:affected("1.0.0",{"ranges":[{"type":"GIT","events":[]}]}))
print("PASS inventory integrity and advisory interval boundaries")
