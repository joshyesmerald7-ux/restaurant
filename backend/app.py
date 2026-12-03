import os, secrets
from flask import Flask, request, jsonify, g
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime, timezone
app=Flask(__name__)
url = os.getenv('DATABASE_URL', 'sqlite:///celeststar.db')

if url.startswith('mysql://'):
    url = url.replace('mysql://', 'mysql+pymysql://', 1)
app.config.update(SQLALCHEMY_DATABASE_URI=url,SQLALCHEMY_TRACK_MODIFICATIONS=False)
CORS(app); db=SQLAlchemy(app)
class User(db.Model):
 id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(120)); email=db.Column(db.String(150),unique=True); password=db.Column(db.String(256)); role=db.Column(db.String(20),default='cliente'); token=db.Column(db.String(100),unique=True)
class Record(db.Model):
 id=db.Column(db.Integer,primary_key=True); kind=db.Column(db.String(20),index=True); owner=db.Column(db.Integer,index=True); data=db.Column(db.JSON); created=db.Column(db.DateTime,default=lambda:datetime.now(timezone.utc))
 def out(self): return {**self.data,'id':self.id,'created':self.created.isoformat()}
def auth(admin=False):
 def deco(fn):
  @wraps(fn)
  def inner(*a,**kw):
   token=request.headers.get('Authorization','').removeprefix('Bearer '); g.user=User.query.filter_by(token=token).first() if token else None
   if not g.user: return jsonify(error='Inicia sesión'),401
   if admin and g.user.role!='admin': return jsonify(error='Acceso restringido'),403
   return fn(*a,**kw)
  return inner
 return deco
def body(): return request.get_json(silent=True) or {}
def fail(msg): return jsonify(error=msg),400
@app.get('/')
def health(): return jsonify(service='CelestStar API',status='ok')
@app.post('/api/register')
def register():
 d=body(); email=str(d.get('email','')).strip().lower(); name=str(d.get('name','')).strip(); pw=str(d.get('password',''))
 if not name or '@' not in email or len(pw)<8: return fail('Nombre, correo y contraseña de 8 caracteres requeridos')
 if User.query.filter_by(email=email).first(): return fail('Correo registrado')
 db.session.add(User(name=name,email=email,password=generate_password_hash(pw),role='cliente')); db.session.commit(); return jsonify(ok=True),201
@app.post('/api/login')
def login():
 d=body(); u=User.query.filter_by(email=str(d.get('email','')).lower().strip()).first()
 if not u or not check_password_hash(u.password,str(d.get('password',''))): return jsonify(error='Credenciales incorrectas'),401
 u.token=secrets.token_urlsafe(32); db.session.commit(); return jsonify(token=u.token,name=u.name,role=u.role)
@app.post('/api/logout')
@auth()
def logout():
 g.user.token=None; db.session.commit(); return jsonify(ok=True)
@app.get('/api/menu')
def menu(): return jsonify([r.out() for r in Record.query.filter_by(kind='menu').all() if r.data.get('available')])
@app.get('/api/<kind>')
@auth()
def listing(kind):
 if kind not in ['orders','reservations','menu-admin']: return fail('Módulo inválido')
 if kind=='menu-admin' and g.user.role!='admin': return jsonify(error='Acceso restringido'),403
 q=Record.query.filter_by(kind='menu' if kind=='menu-admin' else kind)
 if g.user.role!='admin': q=q.filter_by(owner=g.user.id)
 return jsonify([r.out() for r in q.order_by(Record.id.desc()).all()])
@app.post('/api/orders')
@auth()
def order():
 items=[]; total=0
 try:
  for x in body().get('items',[]):
   r=db.session.get(Record,int(x['id'])); qty=int(x['qty'])
   if not r or r.kind!='menu' or not r.data['available'] or not 1<=qty<=50: return fail('Producto inválido')
   p=r.data; total+=round(p['price']*100)*qty; items.append(dict(name=p['name'],qty=qty,price=p['price']))
 except (ValueError,TypeError,KeyError): return fail('Pedido inválido')
 if not items: return fail('Carrito vacío')
 r=Record(kind='orders',owner=g.user.id,data=dict(customer=g.user.name,items=items,total=total/100,status='Pendiente')); db.session.add(r); db.session.commit(); return jsonify(r.out()),201
@app.post('/api/reservations')
@auth()
def reserve():
 d=body()
 try:
  date=datetime.fromisoformat(d['date']); people=int(d['people']); table=int(d['table'])
  if date<=datetime.now() or not 1<=people<=6 or not 1<=table<=10: raise ValueError()
 except (ValueError,TypeError,KeyError): return fail('Fecha futura, mesa 1-10 y 1-6 personas requeridas')
 if any(r.data['table']==table and r.data['date']==date.isoformat() and r.data['status']!='Cancelada' for r in Record.query.filter_by(kind='reservations')): return fail('Mesa ocupada en ese horario')
 r=Record(kind='reservations',owner=g.user.id,data=dict(customer=g.user.name,date=date.isoformat(),people=people,table=table,status='Pendiente')); db.session.add(r); db.session.commit(); return jsonify(r.out()),201
@app.route('/api/menu-admin',methods=['POST'])
@app.route('/api/menu-admin/<int:id>',methods=['PUT','DELETE'])
@auth(True)
def edit_menu(id=None):
 r=db.session.get(Record,id) if id else Record(kind='menu')
 if not r or r.kind!='menu': return fail('Plato inexistente')
 if request.method=='DELETE': db.session.delete(r); db.session.commit(); return jsonify(ok=True)
 d=body()
 try:
  price=float(d['price']); name=str(d['name']).strip(); category=str(d['category']).strip()
  if not name or not category or not 0<=price<=10000: raise ValueError()
 except (ValueError,TypeError,KeyError): return fail('Datos del plato inválidos')
 r.data=dict(name=name,category=category,price=round(price,2),description=str(d.get('description','')),image=str(d.get('image','')),available=bool(d.get('available',True))); db.session.add(r); db.session.commit(); return jsonify(r.out())
@app.put('/api/<kind>/<int:id>')
@auth(True)
def status(kind,id):
 allowed={'orders':['Pendiente','Preparando','Listo','Entregado','Cancelado'],'reservations':['Pendiente','Confirmada','Atendida','Cancelada']}
 r=db.session.get(Record,id); s=body().get('status')
 if not r or r.kind!=kind or s not in allowed.get(kind,[]): return fail('Estado inválido')
 r.data={**r.data,'status':s}; db.session.commit(); return jsonify(r.out())
@app.get('/api/dashboard')
@auth(True)
def dashboard():
 orders=[r.out() for r in Record.query.filter_by(kind='orders')]; reservations=[r.out() for r in Record.query.filter_by(kind='reservations')]; sold=[r for r in orders if r['status']=='Entregado']; sales=round(sum(r['total'] for r in sold),2); hours=[0]*24
 for r in sold: hours[datetime.fromisoformat(r['created']).hour]+=r['total']
 return jsonify(sales=sales,average=round(sales/len(sold),2) if sold else 0,pending=sum(r['status'] in ['Pendiente','Preparando'] for r in orders),reservations=sum(r['status'] in ['Pendiente','Confirmada'] for r in reservations),customers=User.query.filter_by(role='cliente').count(),hours=hours)
with app.app_context():
 db.create_all(); email=os.getenv('ADMIN_EMAIL','admin@celeststar.pe'); pw=os.getenv('ADMIN_PASSWORD')
 if pw and not User.query.filter_by(email=email).first(): db.session.add(User(name='Administrador',email=email,password=generate_password_hash(pw),role='admin'))
 if not Record.query.filter_by(kind='menu').first():
  for name,cat,price in [('Ceviche especial','Entradas',32),('Lomo saltado','Fondos',29.9),('Ají de gallina','Fondos',24),('Arroz con mariscos','Fondos',35),('Chicha morada','Bebidas',8),('Maracuyá','Bebidas',7),('Suspiro limeño','Postres',12),('Causa limeña','Entradas',15)]: db.session.add(Record(kind='menu',data=dict(name=name,category=cat,price=price,description='Especialidad de la casa',image='',available=True)))
 db.session.commit()
if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.getenv('PORT',8000)))
