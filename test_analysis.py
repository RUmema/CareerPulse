import unittest, sqlite3, json, tempfile, shutil
from pathlib import Path
from analysis import ROOT,CONFIG,clean,aggregate,forecast,run,KIND

class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=run();cls.rows,cls.rejects=clean(ROOT/'data/raw.csv')
    def test_quality(self):
        self.assertEqual(len(self.rejects),2)
        self.assertEqual(len(self.rows),len({r['id'] for r in self.rows}))
        self.assertEqual(self.report['audit']['input'],len(self.rows)+2)
    def test_sql_matches_python(self):
        with sqlite3.connect(ROOT/'outputs/analysis.sqlite') as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM observations').fetchone()[0],len(self.rows))
            self.assertEqual(db.execute('SELECT SUM(record_count) FROM monthly_summary').fetchone()[0],len(self.rows))
            main=CONFIG['main']
            if KIND in ('finance','supply','mobility'):
                sql=db.execute(f'SELECT SUM({main}) FROM observations').fetchone()[0]
                self.assertAlmostEqual(sql,self.report['kpis'][main],places=5)
            if KIND=='workforce':
                sql=db.execute("SELECT SUM(employment) FROM observations WHERE month='2025-12'").fetchone()[0]
                self.assertEqual(sql,self.report['kpis'][main])
            if KIND=='health':
                sql=db.execute('SELECT 100.0*SUM(readmissions)/SUM(discharges) FROM observations').fetchone()[0]
                self.assertAlmostEqual(sql,self.report['kpis'][main])
            if KIND=='customer':
                self.assertEqual(self.report['kpis'][main],len(self.rows))
    def test_forecast(self):
        f,mae=forecast(self.rows)
        self.assertEqual(len(f),3);self.assertGreaterEqual(mae,0)
        self.assertTrue(all(x['predicted']>=0 for x in f))
    def test_outputs(self):
        for p in ['dashboard.html','data/clean.csv','outputs/report.json','outputs/group_analysis.csv','outputs/forecast.csv','outputs/sql_monthly_summary.csv']:
            self.assertTrue((ROOT/p).stat().st_size>0,p)
        self.assertTrue(self.report['synthetic'])
        self.assertEqual(len(self.report['views']),(len(CONFIG['labels'])+1)*13)
    def test_domain(self):
        a=aggregate(self.rows)
        if KIND=='finance':self.assertAlmostEqual(a['profit'],a['revenue']-a['expense'])
        elif KIND=='workforce':self.assertTrue(0<=a['unemployment']<=100)
        elif KIND=='customer':
            self.assertGreater(self.report['model']['train_rows'],self.report['model']['test_rows'])
            self.assertTrue(0<=a['churn_rate']<=100)
        elif KIND=='health':self.assertTrue(0<=a['readmission']<=100 and 0<=a['satisfaction']<=100)
        elif KIND=='supply':self.assertTrue(0<=a['concentration']<=100)
        else:self.assertTrue(0<=a['peak']<=100)
if __name__=='__main__':unittest.main()
