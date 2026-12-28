"""Negative controls for the private file and release boundaries."""
from argparse import Namespace
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from zeroleak_release.control import read_key, read_json, same_json
from zeroleak_release.formats import Rejected
from zeroleak_release import __main__ as adapter
from zeroleak_vault import read_private
import test_release as fixtures


class Boundaries(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name)/"value"
        self.p.write_bytes(os.urandom(32))
        self.p.chmod(0o600)

    def test_hardlinks(self):
        os.link(self.p,self.p.with_name("alias"))
        with self.assertRaisesRegex(Rejected,"key_links"):
            read_key(self.p)
        with self.assertRaisesRegex(Rejected,"key_links"):
            read_private(self.p,32,True)

    def test_link(self):
        link=self.p.with_name("alias")
        link.symlink_to(self.p)
        with self.assertRaises(Rejected):
            read_key(link)

    def test_bounded(self):
        for length in (0,1,31,33,1024):
            self.p.write_bytes(b"x"*length)
            with self.assertRaisesRegex(Rejected,"key_length"):
                read_key(self.p)

    def test_special_file(self):
        if hasattr(os,"mkfifo"):
            fifo=self.p.with_name("fifo")
            os.mkfifo(fifo)
            with self.assertRaises(Rejected):
                read_json(fifo)

    def test_size(self):
        with self.p.open("wb") as f:
            f.truncate(4*1024**2+1)
        with self.assertRaisesRegex(Rejected,"metadata_limit"):
            read_json(self.p)

    def test_numbers(self):
        for value in ["NaN","Infinity","-Infinity","1e10000"]:
            self.p.write_text('{"x":'+value+'}')
            with self.assertRaisesRegex(Rejected,"nonfinite_number"):
                read_json(self.p)
        self.p.write_text('{"x":1,"x":2}')
        with self.assertRaisesRegex(Rejected,"duplicate_json"):
            read_json(self.p)

    def test_types(self):
        self.assertFalse(same_json({"x":[1]}, {"x":[True]}))
        self.assertFalse(same_json({"x":[1]}, {"x":[1.0]}))
        self.assertTrue(same_json(dict(a=1,b=True), dict(b=True,a=1)))

    def fixture(self):
        f=fixtures.Release()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.write()
        return f

    def test_destination_link(self):
        f=self.fixture()
        target=f.base/"uncreated"
        f.dst.symlink_to(target,target_is_directory=True)
        f.exec(ok=False,code="directory_link")
        self.assertFalse(target.exists())

    def test_source_link(self):
        f=self.fixture()
        link=f.base/"alias"
        link.symlink_to(f.src,target_is_directory=True)
        f.src=link
        f.exec(ok=False,code="directory_link")
        self.assertFalse(f.dst.exists())

    def test_changed_key_aborts_publication(self):
        f=self.fixture()
        args=Namespace(command="transform",planner=fixtures.EXE,contract=f.c,policy=f.p,
                       key=f.key,source=f.src,destination=f.dst,input_format="parquet",output_format="arrow")
        with patch.object(adapter,"read_key",side_effect=[read_key(f.key),os.urandom(32)]):
            with self.assertRaisesRegex(Rejected,"key_changed"):
                adapter.run(args)
        self.assertFalse(f.dst.exists())
        self.assertFalse(list(f.base.glob(".zeroleak-stage-*")))

    def test_manifest_types(self):
        f=self.fixture()
        f.exec()
        path=f.dst/"private-manifest.json"
        report=json.loads(path.read_text())
        for replacement in (True,1.0):
            report["schema_version"]=replacement
            path.write_text(json.dumps(report))
            f.exec("verify",ok=False,code="manifest_mismatch")
