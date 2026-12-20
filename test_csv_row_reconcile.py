import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

CLI=Path(__file__).with_name("csv_row_reconcile.py")


class CsvRowReconcileTest(unittest.TestCase):
    def pair(self,left,right,*extra):
        with TemporaryDirectory() as path:
            root=Path(path)
            for name,body in [("expected",left),("out",right)]:
                (root/name).write_bytes(body.encode("utf-8"))
            return subprocess.run([sys.executable,str(CLI),str(root/"expected"),str(root/"out"),
                                   "--key","id","--field","title",*extra],capture_output=True,text=True)

    def test_lost_unicode_row(self):
        result=self.pair("id,title\na,Plain\nb,Ship 🎉\n","id,title\na,Plain\n")
        self.assertEqual(result.returncode,1)
        self.assertEqual(json.loads(result.stdout)["missing"],["b"])

    def test_reordered_columns_and_rows_bom_and_quotes(self):
        good='id,title\na,"New\nline, ""quoted"""\nb,é\n'
        reordered='\ufefftitle,id\nbad,unused\né,b\n"New\nline, ""quoted""",a\n'
        r=self.pair(good,reordered)
        self.assertEqual(json.loads(r.stdout)["unexpected"],["unused"])
        self.assertEqual(self.pair(good,reordered.replace("bad,unused\n","")).returncode,0)

    def test_field_difference_reports_no_field_value(self):
        r=self.pair("id,title\na,Lançar 🎉\n","id,title\na,Lancar\n")
        self.assertEqual(r.returncode,1)
        self.assertEqual(json.loads(r.stdout)["changed"],[{"key":"a","field":"title"}])
        self.assertNotIn("Lancar",r.stdout)

    def test_different_keys_same_count(self):
        r=self.pair("id,title\na,x\n","id,title\nb,x\n")
        self.assertEqual(r.returncode,1)
        self.assertEqual(json.loads(r.stdout)["missing"],["a"])
        self.assertEqual(json.loads(r.stdout)["unexpected"],["b"])

    def test_bad_contracts(self):
        for bad in ["id,title,id\na,x,a\n","id\na\n","id,title\na,x\na,x\n",
                    'id,title\na,"unfinished\n',"id,title\na\n","id,title\n ,empty\n"]:
            self.assertEqual(self.pair("id,title\na,x\n",bad).returncode,2,bad)

    def test_decimal_precision_ignores_representation_not_rounding(self):
        columns = "id,title,time,score\n"
        left = columns + "a,run,0.0200,33.5%\n"
        args = ("--decimal-field","time","--decimal-field","score")
        self.assertEqual(self.pair(left, columns + "a,run,2e-2,33.50%\n", *args).returncode, 0)
        r = self.pair(left, columns + "a,run,0,34%\n", *args)
        self.assertEqual(r.returncode, 1)
        self.assertEqual([x["field"] for x in json.loads(r.stdout)["changed"]], ["time","score"])
        self.assertEqual(self.pair(left, columns + "a,run,0.02,33.5\n", *args).returncode, 1)

    def test_blank_is_not_zero_and_invalid_decimals_are_errors(self):
        columns = "id,title,time\n"
        args = ("--decimal-field","time")
        self.assertEqual(self.pair(columns + "a,run,\n", columns + "a,run,0\n", *args).returncode, 1)
        self.assertEqual(self.pair(columns + "a,run,0\n", columns + "a,run,NaN\n", *args).returncode, 2)


if __name__=="__main__":
    unittest.main()
