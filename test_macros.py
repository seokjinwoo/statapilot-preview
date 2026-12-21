import unittest
from notebook_macros import compile_block
V=[(n,'float','') for n in ['price','mpg','weight','foreign']]
class MacroReview(unittest.TestCase):
    def test_nested(self):
        code="""local vars "price mpg"
global sp_controls "weight"
foreach x of local vars {
 forvalues g = 1(-1)0 {
  regress `x' ${sp_controls} if foreign == `g', robust
 }
}"""
        _,cmds,names=compile_block(code,V)
        self.assertEqual(names,['sp_controls'])
        self.assertEqual(cmds,[f'regress {x} weight if foreign == {g}, robust' for x in ['price','mpg'] for g in [1,0]])
    def test_rejected(self):
        for code in ['local a price\nsum $outside','local a price\ndrop `a\'','forvalues i = 1/200 {\ncount\n}', 'foreach x in price mpg {\nsum `x\'', 'local a "price"\nsum `a\'\nclear','global F1 price\nsum price']:
            with self.subTest(code=code),self.assertRaises(ValueError):compile_block(code,V)
if __name__=='__main__':unittest.main()
