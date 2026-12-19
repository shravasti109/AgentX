import os, sqlite3, uuid, difflib, requests
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
load_dotenv()
BASE=os.path.dirname(os.path.abspath(__file__)); DB=os.path.join(BASE,'civicresolve.db'); UP=os.path.join(BASE,'uploads'); os.makedirs(UP,exist_ok=True)
app=Flask(__name__); app.secret_key=os.getenv('FLASK_SECRET_KEY','change-this-demo-secret'); app.config['MAX_CONTENT_LENGTH']=8*1024*1024
DEPTS={'water':'Water Supply Department','drainage':'Drainage Department','garbage':'Sanitation Department','pothole':'Public Works Department','streetlight':'Electrical Department','other':'Municipal General Department'}
def connect():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def stamp(): return datetime.now().strftime('%Y-%m-%d %H:%M')
def init_db():
 with connect() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT,email TEXT UNIQUE,password TEXT,role TEXT);
  CREATE TABLE IF NOT EXISTS complaints(id INTEGER PRIMARY KEY,user_id INTEGER,title TEXT,description TEXT,category TEXT,location TEXT,lat TEXT,lon TEXT,citizen_image TEXT,work_image TEXT,department TEXT,priority TEXT,status TEXT,ai_note TEXT,created TEXT,updated TEXT,feedback TEXT,dispute_note TEXT,official_note TEXT);
  CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY,complaint_id INTEGER,actor TEXT,action TEXT,note TEXT,created TEXT);''')
  if not c.execute('SELECT COUNT(*) FROM users').fetchone()[0]:
   c.executemany('INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)',[(n,e,generate_password_hash(p),r) for n,e,p,r in [('Demo Citizen','citizen@demo.com','Citizen123!','citizen'),('Demo Supervisor','supervisor@demo.com','Officer123!','supervisor'),('Demo Official','admin@demo.com','Admin123!','admin')]])
def user():
 if not session.get('uid'): return None
 with connect() as c: return c.execute('SELECT id,name,email,role FROM users WHERE id=?',(session['uid'],)).fetchone()
@app.context_processor
def ctx(): return {'me':user()}
def roles(*allowed):
 def deco(fn):
  @wraps(fn)
  def w(*a,**k):
   u=user()
   if not u: return redirect(url_for('login'))
   if u['role'] not in allowed: flash('You do not have permission.','error'); return redirect(url_for('home'))
   return fn(*a,**k)
  return w
 return deco
def log(cid,actor,action,note=''):
 with connect() as c: c.execute('INSERT INTO history(complaint_id,actor,action,note,created) VALUES(?,?,?,?,?)',(cid,actor,action,note,stamp()))
def upload(f):
 if not f or not f.filename:return None
 ext=f.filename.rsplit('.',1)[-1].lower() if '.' in f.filename else ''
 if ext not in {'png','jpg','jpeg','webp'}: raise ValueError('Use PNG, JPG or WEBP images only.')
 name=uuid.uuid4().hex+'_'+secure_filename(f.filename); f.save(os.path.join(UP,name)); return name
def route_ai(title,desc,cat):
 t=(title+' '+desc+' '+cat).lower(); rules=[(['water','leak','pipe','tap'],'water'),(['drain','sewage','waterlog','flood'],'drainage'),(['garbage','waste','trash','dustbin'],'garbage'),(['pothole','road','crater'],'pothole'),(['streetlight','street light','lamp'],'streetlight')]
 for words,key in rules:
  if any(x in t for x in words): return DEPTS[key],('High' if any(x in t for x in ['school','hospital','danger','flood']) else 'Normal')
 return DEPTS['other'],'Normal'
def similar(title,desc,loc):
 with connect() as c: rows=c.execute("SELECT id,title,description,location,status FROM complaints WHERE status!='Resolved' ORDER BY id DESC LIMIT 100").fetchall()
 out=[]; text=(title+' '+desc).lower()
 for r in rows:
  score=difflib.SequenceMatcher(None,text,(r['title']+' '+r['description']).lower()).ratio()+(0.18 if loc.lower().strip()==r['location'].lower().strip() else 0)
  if score>=.48: out.append({'id':r['id'],'title':r['title'],'location':r['location'],'score':round(min(score,.99),2)})
 return sorted(out,key=lambda x:x['score'],reverse=True)[:3]
def olostep(q):
 key=os.getenv('OLOSTEP_API_KEY','').strip()
 if not key:return {'message':'Add OLOSTEP_API_KEY to .env to enable Olostep.','links':[]}
 try:
  r=requests.post('https://api.olostep.com/v1/searches',headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'query':q,'limit':5},timeout=35); r.raise_for_status(); return {'message':'Live search results from Olostep.','links':r.json().get('result',{}).get('links',[])[:5]}
 except requests.RequestException as e:return {'message':'Olostep request error: '+str(e),'links':[]}
@app.route('/')
def home(): return render_template('home.html')
@app.route('/register',methods=['GET','POST'])
def register():
 if request.method=='POST':
  n=request.form.get('name','').strip(); e=request.form.get('email','').strip().lower(); p=request.form.get('password','')
  if not n or not e or len(p)<8: flash('Enter all details and use at least 8 password characters.','error')
  else:
   try:
    with connect() as c:c.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,'citizen')",(n,e,generate_password_hash(p)))
    flash('Account created. Please sign in.','ok'); return redirect(url_for('login'))
   except sqlite3.IntegrityError:flash('Email already registered.','error')
 return render_template('auth.html',register=True)
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  with connect() as c:u=c.execute('SELECT * FROM users WHERE email=?',(request.form.get('email','').lower().strip(),)).fetchone()
  if u and check_password_hash(u['password'],request.form.get('password','')):
   session.clear();session['uid']=u['id'];return redirect(url_for({'citizen':'citizen','supervisor':'supervisor','admin':'official'}[u['role']]))
  flash('Invalid email or password.','error')
 return render_template('auth.html',register=False)
@app.route('/logout')
def logout():session.clear();return redirect(url_for('home'))
@app.route('/citizen')
@roles('citizen')
def citizen():
 with connect() as c:cs=c.execute('SELECT * FROM complaints WHERE user_id=? ORDER BY id DESC',(user()['id'],)).fetchall()
 stats={'total':len(cs),'pending':sum(x['status'] not in ('Resolved',) for x in cs),'resolved':sum(x['status']=='Resolved' for x in cs),'disputed':sum(x['status']=='Disputed' for x in cs)}
 return render_template('citizen.html',cases=cs,stats=stats)
@app.route('/complaint/new',methods=['GET','POST'])
@roles('citizen')
def new():
 if request.method=='POST':
  f=request.files.get('image')
  try: img=upload(f)
  except ValueError as e:flash(str(e),'error');return redirect(url_for('new'))
  title=request.form.get('title','').strip();desc=request.form.get('description','').strip();loc=request.form.get('location','').strip();cat=request.form.get('category','other')
  if not title or not desc or not loc:flash('Title, description and location are required.','error');return redirect(url_for('new'))
  dept,priority=route_ai(title,desc,cat); matches=similar(title,desc,loc); note=f'Suggested owner: {dept}. Priority: {priority}. Possible related cases: {len(matches)}. AI suggestion only; supervisor must review.'; t=stamp()
  with connect() as c:cur=c.execute("INSERT INTO complaints(user_id,title,description,category,location,lat,lon,citizen_image,department,priority,status,ai_note,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?,'Submitted',?,?,?)",(user()['id'],title,desc,cat,loc,request.form.get('lat'),request.form.get('lon'),img,dept,priority,note,t,t));cid=cur.lastrowid
  log(cid,user()['name'],'Citizen submitted complaint','Original citizen report and image saved.');log(cid,'CivicResolve AI','Suggested department',note);flash('Complaint submitted.','ok');return redirect(url_for('detail',cid=cid))
 return render_template('new.html')
@app.route('/supervisor')
@roles('supervisor','admin')
def supervisor():
 with connect() as c:cs=c.execute('SELECT complaints.*,users.name citizen FROM complaints JOIN users ON users.id=complaints.user_id ORDER BY CASE status WHEN "Disputed" THEN 0 ELSE 1 END,id DESC').fetchall()
 stats={'total':len(cs),'pending':sum(x['status'] not in ('Resolved',) for x in cs),'resolved':sum(x['status']=='Resolved' for x in cs),'disputed':sum(x['status']=='Disputed' for x in cs)}
 return render_template('supervisor.html',cases=cs,stats=stats)
@app.route('/complaint/<int:cid>')
@roles('citizen','supervisor','admin')
def detail(cid):
 with connect() as c:
  x=c.execute('SELECT complaints.*,users.name citizen FROM complaints JOIN users ON users.id=complaints.user_id WHERE complaints.id=?',(cid,)).fetchone();hist=c.execute('SELECT * FROM history WHERE complaint_id=? ORDER BY id DESC',(cid,)).fetchall()
 if not x:return 'Not found',404
 if user()['role']=='citizen' and x['user_id']!=user()['id']:return 'Forbidden',403
 return render_template('detail.html',c=x,hist=hist,similar=similar(x['title'],x['description'],x['location']))
@app.route('/complaint/<int:cid>/work',methods=['POST'])
@roles('supervisor','admin')
def work(cid):
 try:img=upload(request.files.get('image'))
 except ValueError as e:flash(str(e),'error');return redirect(url_for('detail',cid=cid))
 if not img:flash('Please upload the after-work image.','error');return redirect(url_for('detail',cid=cid))
 note=request.form.get('note','').strip()
 with connect() as c:c.execute("UPDATE complaints SET work_image=?,status='Awaiting Citizen Verification',updated=? WHERE id=?",(img,stamp(),cid))
 log(cid,user()['name'],'Supervisor uploaded work evidence',note);flash('Evidence sent for citizen verification.','ok');return redirect(url_for('detail',cid=cid))
@app.route('/complaint/<int:cid>/feedback',methods=['POST'])
@roles('citizen')
def feedback(cid):
 choice=request.form.get('choice');note=request.form.get('note','').strip();img=None
 if choice=='dispute':
  try:img=upload(request.files.get('image'))
  except ValueError as e:flash(str(e),'error');return redirect(url_for('detail',cid=cid))
 with connect() as c:
  x=c.execute('SELECT * FROM complaints WHERE id=?',(cid,)).fetchone()
  if not x or x['user_id']!=user()['id']:return 'Forbidden',403
  if choice=='accept':c.execute("UPDATE complaints SET feedback='Accepted',status='Awaiting Official Decision',updated=? WHERE id=?",(stamp(),cid));action='Citizen accepted proposed resolution'
  else:c.execute("UPDATE complaints SET feedback='Disputed',dispute_note=?,citizen_image=COALESCE(?,citizen_image),status='Disputed',updated=? WHERE id=?",(note,img,stamp(),cid));action='Citizen disputed closure'
 log(cid,user()['name'],action,note);flash('Your response has been saved.','ok');return redirect(url_for('detail',cid=cid))
@app.route('/official')
@roles('admin')
def official():
 with connect() as c:cs=c.execute('SELECT complaints.*,users.name citizen FROM complaints JOIN users ON users.id=complaints.user_id ORDER BY id DESC').fetchall()
 return render_template('official.html',cases=cs)
@app.route('/complaint/<int:cid>/decision',methods=['POST'])
@roles('admin')
def decision(cid):
 status=request.form.get('decision');note=request.form.get('note','').strip()
 if status not in ['Resolved','Reopened','Escalated']:return 'Invalid decision',400
 with connect() as c:c.execute('UPDATE complaints SET status=?,official_note=?,updated=? WHERE id=?',(status,note,stamp(),cid))
 log(cid,user()['name'],'Authorised official decision: '+status,note);flash('Official decision recorded.','ok');return redirect(url_for('official'))
@app.route('/research',methods=['GET','POST'])
@roles('supervisor','admin')
def research():
 result=None;q=''
 if request.method=='POST':q=request.form.get('query','').strip();result=olostep(q) if q else None
 return render_template('research.html',result=result,q=q)
@app.route('/weather')
@roles('supervisor','admin')
def weather():
 lat=request.args.get('lat','21.1458');lon=request.args.get('lon','79.0882');data=None;err=None
 try:
  r=requests.get('https://api.open-meteo.com/v1/forecast',params={'latitude':lat,'longitude':lon,'current':'temperature_2m,relative_humidity_2m,precipitation,rain,wind_speed_10m','daily':'precipitation_sum','timezone':'auto'},timeout=15);r.raise_for_status();data=r.json()
 except requests.RequestException as e:err=str(e)
 return render_template('weather.html',data=data,err=err,lat=lat,lon=lon)
@app.route('/uploads/<path:name>')
@roles('citizen','supervisor','admin')
def files(name):return send_from_directory(UP,name)
@app.errorhandler(413)
def too_big(e):flash('Image exceeds 8 MB limit.','error');return redirect(request.referrer or url_for('home'))
if __name__=='__main__':init_db();app.run(debug=True)
