"""End-to-end HTTP checks against an isolated copy of the packaged database."""
import io
import json
import shutil
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import Handler, ThreadingHTTPServer
import service


def pdf_fixture():
    content=b'BT /F1 14 Tf 20 50 Td (Python SQL) Tj ET'
    objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
        b'<< /Length '+str(len(content)).encode()+b' >>\nstream\n'+content+b'\nendstream']
    out=bytearray(b'%PDF-1.4\n'); offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(out));out.extend(f'{i} 0 obj\n'.encode()+obj+b'\nendobj\n')
    start=len(out)
    out.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:out.extend(f'{offset:010} 00000 n \n'.encode())
    out.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF'.encode())
    return bytes(out)


class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.db=Path(cls.tmp.name)/'test.sqlite3'
        shutil.copyfile(ROOT/'data/jobmatch.sqlite3',cls.db)
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        cls.server.database=cls.db
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base='http://127.0.0.1:'+str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join();cls.tmp.cleanup()

    def req(self,path,method='GET',body=None,token=None,code=200):
        headers={}
        if isinstance(body,dict):
            headers['Content-Type']='application/json';body=json.dumps(body).encode()
        elif isinstance(body,bytes):
            headers['Content-Type']='application/octet-stream'
        if token:headers['Authorization']='Bearer '+token
        req=Request(self.base+path,data=body,method=method,headers=headers)
        try: resp=urlopen(req,timeout=15)
        except HTTPError as err: resp=err
        with resp:
            result=resp.read()
            self.assertEqual(resp.status,code,result[:500])
            return json.loads(result) if resp.headers.get_content_type()=='application/json' else result

    def test_catalog(self):
        self.assertIn(b'<html lang="en">', self.req('/'))
        self.assertIn(b'Dalian', self.req('/labels.js'))
        self.assertEqual(self.req('/api/meta')['jobs'],66349)
        self.assertEqual(self.req('/api/jobs?history=1')['total'],66349)
        def jobs(**params):return self.req('/api/jobs?'+urlencode(params))
        titles=jobs(q='会计',history=1)
        self.assertGreater(titles['total'],0)
        self.assertTrue(all('会计' in job['title'] for job in titles['items']))
        self.assertEqual(jobs(q='001001',history=1)['total'],0)
        self.assertGreater(jobs(q='教师',org='教育局',history=1)['total'],0)
        a=jobs(city='大连',history=1)
        b=jobs(city='大连',loose=1,history=1)
        self.assertEqual((a['total'],b['total']),(36,2904))
        additional=jobs(city='大连',loose=1,history=1,page=4)['items']
        self.assertTrue(all(r['priority']==1 and r['affiliation_city']=='大连' and not r['work_city']
                            and not r['work_location'] for r in additional))
        second=jobs(city='大连',page=2,history=1)
        self.assertTrue({r['job_id'] for r in a['items']}.isdisjoint(r['job_id'] for r in second['items']))
        paid=jobs(currency='HKD',period='月',label='常规薪资',floor=10000,history=1)
        self.assertGreaterEqual(paid['total'],41)
        detail=self.req('/api/job?'+urlencode({'id':paid['items'][0]['job_id']}))
        self.assertTrue(any(s['role']=='岗位原记录' and s['fetch_url'] for s in detail['sources']))
        self.assertTrue(all(r['amount']>=10000 for r in paid['items']))
        e=self.req('/api/employers')['items'][0]
        self.assertEqual(jobs(employer_id=e['employer_id'],history=1)['total'],e['posts'])
        self.assertEqual(jobs(q="O'Reilly，不存在")['total'],0)
        self.req('/api/job?id=missing',code=404)
        self.req('/api/jobs?floor=nan',code=400)

    def test_file_formats(self):
        txt=(ROOT/'examples/sample.txt').read_bytes()
        suggestions=self.req('/api/parse?format=txt','POST',txt)
        self.assertEqual((suggestions['education'],suggestions['years']),('本科',2))
        self.assertEqual(set(suggestions['skills']),{'SQL','Python','数据分析'})
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as doc:
            doc.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>SQL Excel</w:t></w:r></w:p></w:body></w:document>')
        self.assertEqual(self.req('/api/parse?format=docx','POST',data.getvalue())['skills'],['SQL','Excel'])
        self.assertEqual(set(self.req('/api/parse?format=pdf','POST',pdf_fixture())['skills']),{'SQL','Python'})
        self.req('/api/parse?format=pdf','POST',b'invalid file',code=400)
        self.req('/api/parse?format=txt','POST',b'   ',code=400)
        self.assertEqual(self.req('/api/text','POST',{'text':'JavaScript，非数据库方向。'})['skills'],[])

    def test_match_lifecycle(self):
        args=dict(education='本科',years=2,skills=['SQL','Python','数据分析','SQL'])
        self.req('/api/matches','POST',dict(args,years=-1),code=400)
        token=self.req('/api/matches','POST',args)['token']
        self.req('/api/matches',token='x'*43,code=404)
        found=self.req('/api/matches',token=token)
        self.assertGreater(found['total'],0)
        first=found['items'][0]
        self.assertEqual(first['score'],len(first['evidence']))
        self.assertGreaterEqual(first['score'],found['items'][-1]['score'])
        self.req('/api/feedback','PUT',dict(job_id='unknown',verdict='合适'),token,404)
        for verdict in ('不合适','合适'):
            self.req('/api/feedback','PUT',dict(job_id=first['job_id'],verdict=verdict,note='验证'),token)
        self.assertEqual(self.req('/api/matches',token=token)['items'][0]['verdict'],'合适')
        self.req('/api/matches','DELETE',token=token)
        self.req('/api/matches',token=token,code=404)
        db=service.connect(self.db)
        try:
            for table in ('resume','resume_skill','match_run','match_item','feedback'):
                self.assertEqual(db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
            self.assertEqual(list(db.execute('PRAGMA foreign_key_check')),[])
        finally:db.close()


if __name__=='__main__':unittest.main(verbosity=2)
