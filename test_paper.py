import unittest
import paper_table as pt
import latex_export as tex
import zipfile
import io


class PaperTests(unittest.TestCase):
    def test_preflight(self):
        cols=[(k,'float','') for k in ['y','x','year']]
        self.assertEqual(pt.commands(pt.MARKER+'\nreg y x i.year, robust',cols),['regress y x i.year, robust'])
        for text in ('reg y x\nclear','reg y x\nreg x y','reg y x x','reg y x\n'*9,'reg y year, save'):
            with self.assertRaises(ValueError):pt.commands(text,cols)

    def test_stars(self):
        self.assertEqual([pt.stars(x) for x in (None,.1,.05,.01,.00999)],['','','*','**','***'])

    def test_comparison(self):
        first=dict(terms={'x':(.01234,.00145,.009)},n=42,r2=.91,adj=.88,factors=[],robust=False)
        second=dict(first,terms={'z':(2.4,.3,.2)},n=38,robust=True,factors=['year','region_id'])
        rows=pt.compare([first,second],'y',[])
        for row in (['x','0.012***',''],['','(0.001)',''],['표준오차','일반','강건'],['관측치','42','38'],['지역 고정효과','없음','포함']):
            self.assertIn(row,rows)

    def test_tex(self):
        rows=[['종속변수 · y','(1)'],['x_1 & 50%','1.000***']]
        fragment=tex.export_tex([('table',rows)],True)[0].decode()
        self.assertIn(r'x\_1 \& 50\%',fragment)
        self.assertNotIn('documentclass',fragment)
        self.assertIn(r'\begin{table}',fragment)
        self.assertNotIn(r'\input',tex.prose(r'$\input{file}$'))
        self.assertIn(r'\(\beta_1\)',tex.prose(r'$\beta_1$'))
        data,mime=tex.export_tex([('table',rows),('image',(b'PNG',2,3))])
        self.assertEqual(mime,'application/zip')
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertIn('figure-1.png',z.namelist())
            self.assertIn(b'figure-1.png',z.read('notebook.tex'))
