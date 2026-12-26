"""Exercise the real local HTTP server; no external network."""
import os, sys, subprocess, tempfile, time, socket, urllib.request, json, http.cookiejar
from pathlib import Path
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    with socket.socket() as listener:
        listener.bind(('127.0.0.1',0)); port=listener.getsockname()[1]
    env={**os.environ,'SENTINEL_DB':str(Path(tmp)/'smoke.db')}
    proc=subprocess.Popen([sys.executable,'-m','uvicorn','sentinel.app:app','--host','127.0.0.1','--port',str(port)],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    base=f'http://127.0.0.1:{port}'
    try:
        cookiejar=http.cookiejar.CookieJar()
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookiejar))
        for _ in range(60):
            try:
                with opener.open(base+'/',timeout=1) as r:
                    assert r.status==200 and b'Payroll control room' in r.read();break
            except OSError:time.sleep(.15)
        else:raise RuntimeError('Local server did not start')
        for path,signature in [('/static/style.css',b'.layout'),('/static/app.js',b'renderReview')]:
            with opener.open(base+path) as r:assert r.status==200 and signature in r.read()
        def request(path,method='GET',body=None,token=None):
            headers={'Content-Type':'application/json'} if body is not None else {}
            if token:headers['X-CSRF-Token']=token
            req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,method=method,headers=headers)
            with opener.open(req,timeout=30) as response:return json.load(response)
        a=request('/api/demo-login/analyst','POST'); rid=request('/api/runs/demo','POST',token=a['csrf'])['id'];path=f'/api/runs/{rid}'
        dashboard=request(path);assert dashboard['summary']['flags']==122
        flag=next(f for f in dashboard['flags'] if f['employee_id']=='EMP10452')
        p=request(path+'/proposals','POST',{'flag_id':flag['flag_id'],'reason':'Synthetic records reviewed; no outstanding settlement.','confirmed':True,'version':0},a['csrf'])
        assert request(path)['summary']['flags']==122
        r=request('/api/demo-login/reviewer','POST')
        assert request(path+'/proposals/'+str(p['id'])+'/review','POST',{'decision':'approve','reason':'Independent verification of simulated source records.'},r['csrf'])['status']=='approved'
        assert request(path)['summary']['flags']==121
        with opener.open(base+path+'/export',timeout=30) as response:assert response.status==200 and response.read(2)==b'PK'
        print('Local HTTP smoke PASS: index, CSS, JS, two demo identities, 122→121, exported ZIP.')
    finally:
        proc.terminate();proc.wait(timeout=8)
