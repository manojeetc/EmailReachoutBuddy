"""Separate password-protected transcript workspace. No database keys in browser."""
import os, re, time, json, hmac, secrets, threading, hashlib
from collections import defaultdict, deque
from datetime import datetime, timezone
from urllib.parse import urlsplit
from io import BytesIO
import requests
from flask import Blueprint, request, session, redirect, url_for, render_template, abort, jsonify, send_file
from werkzeug.security import check_password_hash
from transcript_pdf import build_pdf

class VaultError(Exception): pass

def blank():
    return dict(profile=dict(academy='OMSCHOOL Academy',name='',period='',dob='',address='',school_years='',target_entry='',target_school='',purpose='',grading_policy='',certification=''),guardians=[],courses=[],tests=[],awards=[],evidence=[],review_notes=[])

def validate(data):
    if not isinstance(data,dict): raise ValueError('Record must be an object')
    def strings(item, keys):
        if not isinstance(item,dict): raise ValueError('Invalid record item')
        return {k: item.get(k,'') if isinstance(item.get(k,''),str) else (_ for _ in ()).throw(ValueError('Expected text in '+k)) for k in keys}
    def arr(v):
        if not isinstance(v,list) or len(v)>500: raise ValueError('Invalid or oversized list')
        return v
    def safe_url(v):
        if v and (urlsplit(v).scheme not in ('http','https') or not urlsplit(v).hostname or any(ord(c)<32 for c in v)):raise ValueError('Evidence URLs must be HTTP or HTTPS')
        return v
    def row(v,keys):
        r=strings(v,keys)
        for k in ('url','additional_url'):
            if k in r:safe_url(r[k])
        return r
    def evidence(items):return [row(x,['title','url','description']) for x in arr(items)]
    result=blank();result['profile']=strings(data.get('profile',{}),result['profile'].keys())
    result['guardians']=[strings(x,['name','relation','email','phone']) for x in arr(data.get('guardians',[]))]
    ids=set()
    for v in arr(data.get('courses',[])):
        c=strings(v,'id title grade_level year school credit grade status subject provider instructor level honors requested_credit request_status credit_basis placement overview materials hours accreditation'.split())
        if not re.fullmatch('[a-zA-Z0-9_-]{1,64}',c['id']) or c['id'] in ids:raise ValueError('Invalid or duplicate course ID')
        ids.add(c['id']);c['hs_request']=v.get('hs_request') is True
        for k in ('credit','requested_credit'):
            if c[k] and not re.fullmatch(r'(?:\d+(?:\.\d+)?|\.\d+)',c[k]):raise ValueError('Credits must be numeric or blank')
        c['assessments']=[strings(x,['name','details','weight','grade']) for x in arr(v.get('assessments',[]))];c['evidence']=evidence(v.get('evidence',[]));result['courses'].append(c)
    result['tests']=[row(x,'category date grade_level year title result proctored url'.split()) for x in arr(data.get('tests',[]))]
    result['awards']=[row(x,'category title date result notes url additional_url'.split()) for x in arr(data.get('awards',[]))]
    result['evidence']=evidence(data.get('evidence',[]));result['review_notes']=[str(x) for x in arr(data.get('review_notes',[]))]
    if len(json.dumps(result).encode())>1_000_000:raise ValueError('Record exceeds 1 MB')
    return result

class Store:
    def call(self,method,params=None,payload=None):
        url=os.getenv('SUPABASE_URL','').rstrip('/');key=os.getenv('SUPABASE_SECRET_KEY','') or os.getenv('SUPABASE_SERVICE_ROLE_KEY','')
        if not url or not key:raise VaultError('Configure SUPABASE_URL and SUPABASE_SECRET_KEY on the server.')
        headers={'apikey':key,'Prefer':'return=representation','Content-Type':'application/json'}
        if not key.startswith('sb_'):headers['Authorization']='Bearer '+key
        try:r=requests.request(method,url+'/rest/v1/academic_transcript_vault',headers=headers,params=params,json=payload,timeout=15)
        except requests.RequestException:raise VaultError('Supabase connection failed.') from None
        if not r.ok:
            if r.status_code==409:raise VaultError('Concurrent change detected. Reload before saving.')
            raise VaultError(f'Supabase returned HTTP {r.status_code}. Check configuration, table and grants.')
        return r.json()
    def get(self):
        rows=self.call('GET',{'id':'eq.primary','select':'record,revision,updated_at'})
        return rows[0] if rows else dict(record=blank(),revision=0,updated_at=None)
    def save(self,record,revision):
        payload=dict(record=record,revision=revision+1,updated_at=datetime.now(timezone.utc).isoformat())
        if revision==0:rows=self.call('POST',payload=dict(id='primary',**payload))
        else:rows=self.call('PATCH',{'id':'eq.primary','revision':f'eq.{revision}'},payload)
        if not rows:raise VaultError('Concurrent change detected. Reload before saving.')
        return rows[0]

def register_transcript(app,store=None):
    app.config['MAX_FORM_MEMORY_SIZE']=2*1024*1024
    store=store or Store();path=os.getenv('TRANSCRIPT_PATH','/records-vault').rstrip('/')
    if not re.fullmatch(r'/[A-Za-z0-9_-]+',path) or path in ('/login','/logout','/import','/static','/connect','/callback'):raise RuntimeError('Invalid TRANSCRIPT_PATH')
    bp=Blueprint('transcript',__name__,url_prefix=path)
    attempts=defaultdict(deque);lock=threading.Lock()
    @bp.before_request
    def protect():
        if not session.get('csrf'):session['csrf']=secrets.token_urlsafe(32)
        if request.method=='POST' and not hmac.compare_digest(request.form.get('csrf_token',''),session['csrf']):abort(400)
        if request.endpoint!='transcript.login' and (not os.getenv('TRANSCRIPT_PASSWORD_HASH') or session.get('transcript_until',0)<time.time() or session.get('transcript_version')!=hashlib.sha256(os.getenv('TRANSCRIPT_PASSWORD_HASH','').encode()).hexdigest()):
            if request.endpoint in ('transcript.save','transcript.load'):return jsonify(error='Session expired. Sign in again.'),401
            return redirect(url_for('transcript.login'))
    @bp.after_request
    def headers(r):
        r.headers.update({'Cache-Control':'no-store, private','X-Robots-Tag':'noindex, nofollow, noarchive','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"});return r
    @bp.route('/login',methods=['GET','POST'])
    def login():
        configured=os.getenv('TRANSCRIPT_PASSWORD_HASH','');error=''
        if request.method=='POST':
            if not configured:error='Transcript password is not configured.'
            else:
                ip=request.remote_addr or 'unknown';now=time.time()
                with lock:
                    for k in list(attempts):
                        while attempts[k] and attempts[k][0]<now-900:attempts[k].popleft()
                        if not attempts[k]:del attempts[k]
                    blocked=len(attempts[ip])>=5
                    if not blocked:attempts[ip].append(now)
                if blocked:error='Too many attempts. Try again in 15 minutes.'
                elif check_password_hash(configured,request.form.get('password','')):
                    with lock:attempts.pop(ip,None)
                    session['transcript_until']=now+3600;session['transcript_version']=hashlib.sha256(configured.encode()).hexdigest();session['csrf']=secrets.token_urlsafe(32);return redirect(url_for('transcript.index'))
                else:error='Incorrect password.'
        return render_template('transcript_login.html',error=error,configured=bool(configured),csrf_token=session['csrf'])
    @bp.route('/logout',methods=['POST'])
    def logout():session.pop('transcript_until',None);session.pop('transcript_version',None);return redirect(url_for('transcript.login'))
    @bp.route('')
    @bp.route('/')
    def index():return render_template('transcript.html',csrf_token=session['csrf'])
    @bp.route('/data')
    def load():
        try:return jsonify(store.get())
        except VaultError as e:return jsonify(error=str(e)),503
    @bp.route('/save',methods=['POST'])
    def save():
        try:
            record=validate(json.loads(request.form['record']));revision=int(request.form['revision'])
            if revision<0:raise ValueError('Invalid revision')
            return jsonify(store.save(record,revision))
        except (ValueError,KeyError,TypeError) as e:return jsonify(error=str(e)),400
        except VaultError as e:return jsonify(error=str(e)),409 if 'Concurrent' in str(e) else 503
    @bp.route('/pdf')
    def pdf():
        try:
            item=store.get();data=item['record']
            return send_file(BytesIO(build_pdf(data,summary=request.args.get('mode')=='summary',private=request.args.get('private')=='1')),mimetype='application/pdf',as_attachment=request.args.get('download')=='1',download_name='Academic-Transcript.pdf')
        except VaultError as e:return str(e),503
    app.register_blueprint(bp)
