from test_core import s
import tempfile,unittest,copy,json
from pathlib import Path
from verify_pack import validate,taxonomy

class Upgrade(unittest.TestCase):
    def test_additive(self):
        new=copy.deepcopy(s.pack)
        new['version']='next'
        topic=copy.deepcopy(new['nodes'][0]);topic.update(id='g5-demo',scope='五上')
        for i,q in enumerate(topic['questions']):q['id']='g5-q'+str(i)
        new['nodes'].append(topic)
        self.assertEqual(validate(new,s.pack)['nodes'],83)
        new['nodes'][0]['questions'][0]['answer']='123'
        with self.assertRaises(ValueError):validate(new,s.pack)
    def test_mapping(self):
        with tempfile.TemporaryDirectory(dir='.') as t:
            p=Path(t)
            (p/'topics.json').write_text(json.dumps([{'id':i,'name':'same','type':'CONCEPTUAL'} for i in ('a','b')]))
            (p/'dependencies.json').write_text(json.dumps([dict(prerequisiteId='a',topicId='b',strength='hard')]))
            self.assertEqual(taxonomy(p,[['a','b']])['edges'][0]['from'],'a')
            with self.assertRaises(ValueError):taxonomy(p,[['b','a']])
