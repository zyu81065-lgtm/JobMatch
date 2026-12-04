"""Start the JobMatch local application with python3 app.py."""
import argparse
import json
import logging
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import resumes
import service

ROOT = Path(__file__).resolve().parent
ASSETS = {'/':'index.html','/app.css':'app.css','/app.js':'app.js','/labels.js':'labels.js','/sample.txt':'sample.txt'}


class Handler(BaseHTTPRequestHandler):
    def send(self,status,body,kind):
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self,status,value):
        self.send(status,json.dumps(value,ensure_ascii=False).encode(),'application/json; charset=utf-8')

    def log_message(self,fmt,*args):
        # Do not log profile capabilities or uploaded text.
        pass

    def body(self,maximum):
        try:
            length=int(self.headers.get('Content-Length','0'))
        except ValueError:
            raise ValueError('Invalid request length.')
        if not 0<length<=maximum:
            raise ValueError('The request is empty or too large.')
        return self.rfile.read(length)

    def payload(self):
        if self.headers.get_content_type()!='application/json':
            raise ValueError('Send the request as JSON.')
        data=json.loads(self.body(700000))
        if not isinstance(data,dict):
            raise ValueError('The request must be a JSON object.')
        return data

    def dispatch(self):
        url=urlsplit(self.path)
        p={k:v[-1] for k,v in parse_qs(url.query, max_num_fields=30).items()}
        method, path=self.command,url.path
        if method=='GET' and path in ASSETS:
            folder='examples' if path=='/sample.txt' else 'web'
            name=ASSETS[path]
            mime={'js':'application/javascript','css':'text/css','html':'text/html','txt':'text/plain'}[name.split('.')[-1]]
            self.send(200,(ROOT/folder/name).read_bytes(),mime+'; charset=utf-8')
            return
        if method!='GET':
            origin=self.headers.get('Origin')
            if origin and origin!='http://'+self.headers.get('Host',''):
                self.send_json(403,{'error':'Open the local JobMatch page to continue.'})
                return
        token=self.headers.get('Authorization','').removeprefix('Bearer ')
        with closing(service.connect(self.server.database)) as db:
            if (method,path)==('GET','/api/meta'):
                result=service.meta(db)
            elif (method,path)==('GET','/api/jobs'):
                result=service.search(db,p)
            elif (method,path)==('GET','/api/job'):
                result=service.detail(db,p.get('id',''))
            elif (method,path)==('GET','/api/employers'):
                result=service.employers(db,p)
            elif method=='POST' and path in ('/api/parse','/api/text'):
                if path=='/api/parse':
                    if self.headers.get_content_type()!='application/octet-stream':
                        raise ValueError('Choose a resume file.')
                    text=resumes.extract(self.body(resumes.LIMIT),p.get('format','').lower())
                else:
                    text=self.payload().get('text')
                    if not isinstance(text,str) or not text.strip() or len(text)>150000:
                        raise ValueError('Enter between 1 and 150,000 characters of resume text.')
                skills=[r[0] for r in db.execute('SELECT name FROM skill ORDER BY skill_id')]
                levels=[r[0] for r in db.execute('SELECT name FROM education_level ORDER BY rank')]
                result=resumes.suggest(text,skills,levels)
            elif (method,path)==('POST','/api/matches'):
                result=service.create_run(db,self.payload())
            elif (method,path)==('GET','/api/matches'):
                result=service.matches(db,token,p)
            elif (method,path)==('DELETE','/api/matches'):
                result=service.forget(db,token)
            elif (method,path)==('PUT','/api/feedback'):
                result=service.feedback(db,token,self.payload())
            else:
                raise LookupError('Resource not found.')
        self.send_json(200,result)

    def handle_request(self):
        try:
            self.dispatch()
        except (BrokenPipeError,ConnectionResetError):
            return
        except LookupError as error:
            self.send_json(404,{'error':str(error)})
        except (ValueError,UnicodeError,TypeError) as error:
            self.send_json(400,{'error':str(error)})
        except sqlite3.OperationalError as error:
            logging.exception('Database operation failed')
            self.send_json(503,{'error':'The database is temporarily unavailable. Try again shortly.'})
        except Exception:
            logging.exception('Request failed')
            self.send_json(500,{'error':'Something went wrong. See the server terminal for details.'})

    do_GET = do_POST = do_DELETE = do_PUT = handle_request


def serve(database,port,open_browser=False):
    with closing(service.connect(database)) as db:
        db.execute('SELECT 1 FROM match_run LIMIT 1')
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.database=database
    print(f'JobMatch ready  http://127.0.0.1:{server.server_port}   Press Ctrl+C to stop',flush=True)
    try:
        if open_browser:
            import webbrowser
            webbrowser.open(f'http://127.0.0.1:{server.server_port}/')
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--database',type=Path,default=ROOT/'data/jobmatch.sqlite3')
    parser.add_argument('--open',action='store_true',help='Open the default browser on startup')
    args=parser.parse_args()
    try:
        serve(args.database,args.port,args.open)
    except (OSError,sqlite3.Error) as err:
        parser.exit(1,f'Could not start JobMatch: {err}\nExtract the entire project to a writable directory. If the port is in use, try --port 8766.\n')
