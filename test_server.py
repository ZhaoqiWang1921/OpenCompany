import unittest
from server import draft

class Bridge(unittest.TestCase):
    def test_caps(self):
        def mock(body):
            self.assertEqual(body['model'],'gpt-4.1-mini')
            self.assertEqual(body['max_output_tokens'],1024)
            self.assertFalse(body['store'])
            return {'status':'completed','output':[{'content':[{'type':'output_text','text':'sample'}]}],'usage':{'input_tokens':1,'output_tokens':3}}
        self.assertEqual(draft('mini',1024,mock)['text'],'sample')

    def test_invalid(self):
        for tier,salary in [('x',1024),('pro',10000),('mini',0)]:
            with self.assertRaises(ValueError):
                draft(tier,salary,lambda body:self.fail('Unexpected API call'))

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            draft('pro',4096,lambda body:{'status':'incomplete'})

if __name__=='__main__': unittest.main()
