import os,secrets,json
import cloudinary
import cloudinary.uploader
from io import BytesIO
from PIL import Image, UnidentifiedImageError
from datetime import datetime, timedelta
from functools import wraps
from decimal import Decimal
from flask import Flask,request,jsonify,g
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from werkzeug.security import generate_password_hash,check_password_hash
from sqlalchemy import inspect
app=Flask(__name__)
url=os.getenv('DATABASE_URL','sqlite:///celeststar.db').replace('mysql://','mysql+pymysql://',1)
if os.getenv('RENDER') and not url.startswith('mysql+pymysql://'): raise RuntimeError('Configura DATABASE_URL de MySQL')
app.config.update(SQLALCHEMY_DATABASE_URI=url,SQLALCHEMY_TRACK_MODIFICATIONS=False,SQLALCHEMY_ENGINE_OPTIONS={'pool_pre_ping':True})
db=SQLAlchemy(app); CORS(app,origins=['https://restaurant-frontend-pi-one.vercel.app','http://localhost:8080','http://127.0.0.1:8080'])
class Rol(db.Model):
 __tablename__='roles'; id=db.Column(db.Integer,primary_key=True); nombre=db.Column(db.String(30),unique=True,nullable=False)
class Usuario(db.Model):
 __tablename__='usuarios'; id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(120)); email=db.Column(db.String(150),unique=True,nullable=False); password=db.Column(db.String(256)); role_id=db.Column(db.Integer,db.ForeignKey('roles.id')); rol=db.relationship(Rol); token=db.Column(db.String(100),unique=True); expires=db.Column(db.DateTime)
 @property
 def role(self): return self.rol.nombre
class Categoria(db.Model):
 __tablename__='categorias'; id=db.Column(db.Integer,primary_key=True); nombre=db.Column(db.String(120),unique=True,nullable=False)
class Plato(db.Model):
 __tablename__='platos'; id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(150)); category_id=db.Column(db.Integer,db.ForeignKey('categorias.id')); cat=db.relationship(Categoria); price=db.Column(db.Numeric(10,2)); description=db.Column(db.Text); image=db.Column(db.Text); available=db.Column(db.Boolean,default=True); created=db.Column(db.DateTime,default=datetime.utcnow)
 def out(self): return dict(id=self.id,name=self.name,category=self.cat.nombre,price=float(self.price),description=self.description,image=self.image,available=self.available,created=self.created.isoformat())
class Mesa(db.Model):
 __tablename__='mesas'; id=db.Column(db.Integer,primary_key=True); capacidad=db.Column(db.Integer,default=6); activa=db.Column(db.Boolean,default=True)
class Pedido(db.Model):
 __tablename__='pedidos'; id=db.Column(db.Integer,primary_key=True); owner=db.Column(db.Integer,db.ForeignKey('usuarios.id')); customer=db.Column(db.String(120)); total=db.Column(db.Numeric(10,2)); status=db.Column(db.String(30)); created=db.Column(db.DateTime,default=datetime.utcnow); items=db.relationship('Detalle',cascade='all, delete-orphan')
 def out(self): return dict(id=self.id,customer=self.customer,total=float(self.total),status=self.status,created=self.created.isoformat(),items=[dict(name=i.name,qty=i.qty,price=float(i.price)) for i in self.items])
class Detalle(db.Model):
 __tablename__='detalle_pedidos'; id=db.Column(db.Integer,primary_key=True); pedido_id=db.Column(db.Integer,db.ForeignKey('pedidos.id')); plato_id=db.Column(db.Integer,db.ForeignKey('platos.id'),nullable=True); name=db.Column(db.String(150)); qty=db.Column(db.Integer); price=db.Column(db.Numeric(10,2))
class Reserva(db.Model):
 __tablename__='reservas'; id=db.Column(db.Integer,primary_key=True); owner=db.Column(db.Integer,db.ForeignKey('usuarios.id')); customer=db.Column(db.String(120)); date=db.Column(db.DateTime); people=db.Column(db.Integer); table=db.Column(db.Integer,db.ForeignKey('mesas.id')); status=db.Column(db.String(30)); created=db.Column(db.DateTime,default=datetime.utcnow)
 def out(self): return dict(id=self.id,customer=self.customer,date=self.date.isoformat(),people=self.people,table=self.table,status=self.status,created=self.created.isoformat())
class Pago(db.Model):
 __tablename__='pagos'; id=db.Column(db.Integer,primary_key=True); pedido_id=db.Column(db.Integer,db.ForeignKey('pedidos.id'),unique=True); monto=db.Column(db.Numeric(10,2)); metodo=db.Column(db.String(30)); created=db.Column(db.DateTime,default=datetime.utcnow)
class Insumo(db.Model):
 __tablename__='inventario'; id=db.Column(db.Integer,primary_key=True); nombre=db.Column(db.String(120),unique=True); cantidad=db.Column(db.Numeric(10,2)); unidad=db.Column(db.String(30))
class Migracion(db.Model):
 __tablename__='migraciones'; id=db.Column(db.String(50),primary_key=True)
def role(n):
 r=Rol.query.filter_by(nombre=n).first()
 if not r: r=Rol(nombre=n); db.session.add(r); db.session.flush()
 return r
def category(n):
 r=Categoria.query.filter_by(nombre=n).first()
 if not r: r=Categoria(nombre=n); db.session.add(r); db.session.flush()
 return r
def body(): return request.get_json(silent=True) or {}
def fail(s): return jsonify(error=s),400
def auth(admin=False):
 def deco(fn):
  @wraps(fn)
  def inner(*a,**kw):
   t=request.headers.get('Authorization','').removeprefix('Bearer '); g.user=Usuario.query.filter_by(token=t).first() if t else None
   if not g.user or not g.user.expires or g.user.expires<datetime.utcnow(): return jsonify(error='Inicia sesión'),401
   if admin and g.user.role!='admin': return jsonify(error='Acceso restringido'),403
   return fn(*a,**kw)
  return inner
 return deco
@app.get('/')
def health(): return jsonify(service='CelestStar API',status='ok',database=db.engine.dialect.name)
@app.post('/api/register')
def register():
 d=body(); n=str(d.get('name','')).strip(); e=str(d.get('email','')).strip().lower(); p=str(d.get('password',''))
 if not n or len(n)>120 or '@' not in e or len(e)>150 or not 8<=len(p)<=128 or Usuario.query.filter_by(email=e).first(): return fail('Datos inválidos o correo registrado')
 db.session.add(Usuario(name=n,email=e,password=generate_password_hash(p),rol=role('cliente'))); db.session.commit(); return jsonify(ok=True),201
@app.post('/api/login')
def login():
 d=body(); u=Usuario.query.filter_by(email=str(d.get('email','')).lower().strip()).first()
 if not u or not check_password_hash(u.password,str(d.get('password',''))) or (d.get('admin') and u.role!='admin'): return jsonify(error='Credenciales incorrectas'),401
 u.token=secrets.token_urlsafe(32); u.expires=datetime.utcnow()+timedelta(hours=8); db.session.commit(); return jsonify(token=u.token,name=u.name,role=u.role)
@app.get('/api/me')
@auth()
def me(): return jsonify(name=g.user.name,role=g.user.role)
@app.post('/api/logout')
@auth()
def logout():
 g.user.token=None; db.session.commit(); return jsonify(ok=True)
@app.post('/api/admin/upload-image')
@auth(True)
def upload_image():
 f=request.files.get('image')
 if not f: return fail('Selecciona una fotografía')
 raw=f.stream.read(5*1024*1024+1)
 if not raw or len(raw)>5*1024*1024: return fail('La imagen debe pesar máximo 5 MB')
 try:
  with Image.open(BytesIO(raw)) as im:
   if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>20000000: return fail('Formato o dimensiones no permitidos')
   im.verify()
 except (OSError,ValueError,Image.DecompressionBombError): return fail('Imagen inválida')
 keys=[os.getenv('CLOUDINARY_'+k) for k in ('CLOUD_NAME','API_KEY','API_SECRET')]
 if not all(keys): return jsonify(error='Cloudinary no está configurado en Render'),503
 try:
  cloudinary.config(cloud_name=keys[0],api_key=keys[1],api_secret=keys[2],secure=True)
  result=cloudinary.uploader.upload(BytesIO(raw),resource_type='image',folder='celeststar/platos',public_id=secrets.token_hex(16),overwrite=False,timeout=60)
  return jsonify(url=result['secure_url']),201
 except Exception:
  app.logger.warning('Error al subir imagen a Cloudinary')
  return jsonify(error='No se pudo subir la fotografía. Intenta nuevamente.'),502
@app.get('/api/menu')
def menu(): return jsonify([p.out() for p in Plato.query.filter_by(available=True).all()])
@app.get('/api/menu-admin')
@auth(True)
def menu_admin(): return jsonify([p.out() for p in Plato.query.all()])
@app.route('/api/menu-admin',methods=['POST'])
@app.route('/api/menu-admin/<int:id>',methods=['PUT','DELETE'])
@auth(True)
def edit_menu(id=None):
 p=db.session.get(Plato,id) if id else Plato()
 if not p: return fail('Plato inexistente')
 if request.method=='DELETE': p.available=False; db.session.commit(); return jsonify(ok=True)
 d=body()
 try:
  n=str(d['name']).strip(); c=str(d['category']).strip(); v=Decimal(str(d['price'])); assert n and c and len(n)<=150 and len(c)<=120 and v.is_finite() and 0<=v<=10000
 except Exception: return fail('Datos del plato inválidos')
 p.name=n;p.cat=category(c);p.price=v;p.description=str(d.get('description',''));p.image=str(d.get('image',''));p.available=bool(d.get('available',True));db.session.add(p);db.session.commit();return jsonify(p.out())
@app.get('/api/<kind>')
@auth()
def listing(kind):
 model={'orders':Pedido,'reservations':Reserva}.get(kind)
 if not model: return fail('Módulo inválido')
 q=model.query if g.user.role=='admin' else model.query.filter_by(owner=g.user.id)
 return jsonify([r.out() for r in q.order_by(model.id.desc()).all()])
@app.post('/api/orders')
@auth()
def order():
 p=Pedido(owner=g.user.id,customer=g.user.name,total=0,status='Pendiente'); total=Decimal(0)
 try:
  for x in body().get('items',[]):
   dish=db.session.get(Plato,int(x['id'])); q=int(x['qty']); assert dish and dish.available and 1<=q<=50
   p.items.append(Detalle(plato_id=dish.id,name=dish.name,qty=q,price=dish.price));total+=dish.price*q
  assert p.items
 except Exception: return fail('Pedido inválido')
 p.total=total;db.session.add(p);db.session.commit();return jsonify(p.out()),201
@app.post('/api/reservations')
@auth()
def reserve():
 d=body()
 try:
  date=datetime.fromisoformat(d['date']); people=int(d['people']); table=int(d['table']); m=db.session.get(Mesa,table); assert m and m.activa and 1<=people<=m.capacidad and date>datetime.utcnow()-timedelta(hours=5)
 except Exception: return fail('Fecha futura y mesa válida requeridas')
 if Reserva.query.filter(Reserva.table==table,Reserva.date==date,Reserva.status!='Cancelada').first(): return fail('Mesa ocupada en ese horario')
 r=Reserva(owner=g.user.id,customer=g.user.name,date=date,people=people,table=table,status='Pendiente');db.session.add(r);db.session.commit();return jsonify(r.out()),201
@app.put('/api/<kind>/<int:id>')
@auth(True)
def status(kind,id):
 models={'orders':(Pedido,['Pendiente','Preparando','Listo','Entregado','Cancelado']),'reservations':(Reserva,['Pendiente','Confirmada','Atendida','Cancelada'])}; m,allowed=models.get(kind,(None,[])); s=body().get('status');r=db.session.get(m,id) if m else None
 if not r or s not in allowed:return fail('Estado inválido')
 r.status=s;db.session.commit();return jsonify(r.out())
@app.get('/api/dashboard')
@auth(True)
def dashboard():
 a=Pedido.query.all(); sold=[p for p in a if p.status=='Entregado']; sales=sum(float(p.total) for p in sold); hours=[0]*24
 for p in sold: hours[p.created.hour]+=float(p.total)
 return jsonify(sales=sales,average=round(sales/len(sold),2) if sold else 0,pending=sum(p.status in ['Pendiente','Preparando'] for p in a),reservations=Reserva.query.filter(Reserva.status.in_(['Pendiente','Confirmada'])).count(),customers=Usuario.query.join(Rol).filter(Rol.nombre=='cliente').count(),hours=hours)
@app.get('/api/admin/<module>')
@auth(True)
def admin_list(module):
 if module=='usuarios': return jsonify([dict(id=u.id,nombre=u.name,correo=u.email,rol=u.role) for u in Usuario.query.all()])
 if module=='categorias': return jsonify([dict(id=x.id,nombre=x.nombre) for x in Categoria.query.all()])
 if module=='mesas': return jsonify([dict(id=x.id,capacidad=x.capacidad,activa=x.activa) for x in Mesa.query.all()])
 if module=='inventario': return jsonify([dict(id=x.id,nombre=x.nombre,cantidad=float(x.cantidad),unidad=x.unidad) for x in Insumo.query.all()])
 if module=='pagos': return jsonify([dict(id=x.id,pedido=x.pedido_id,monto=float(x.monto),metodo=x.metodo) for x in Pago.query.all()])
 return fail('Módulo inválido')
@app.post('/api/admin/<module>')
@auth(True)
def admin_save(module):
 d=body()
 try:
  if module=='usuarios':
   n=str(d.get('name','')).strip(); e=str(d.get('email','')).strip().lower(); p=str(d.get('password','')); r=d.get('role')
   if not n or len(n)>120 or '@' not in e or len(e)>150 or not 12<=len(p)<=128 or r not in ('admin','empleado','cliente'): return fail('Datos inválidos: contraseña de 12 a 128 caracteres y rol válido')
   if Usuario.query.filter_by(email=e).first(): return jsonify(error='Correo ya registrado'),409
   db.session.add(Usuario(name=n,email=e,password=generate_password_hash(p),rol=role(r)))
  elif module=='categorias': category(str(d['nombre']).strip())
  elif module=='mesas':
   i=int(d['id']);cap=int(d['capacidad']);assert i>0 and 1<=cap<=100; x=db.session.get(Mesa,i) or Mesa(id=i);x.capacidad=cap;x.activa=d.get('activa') in (True,'true');db.session.add(x)
  elif module=='inventario':
   n=str(d['nombre']).strip();v=Decimal(str(d['cantidad']));assert n and v.is_finite() and v>=0;x=Insumo.query.filter_by(nombre=n).first() or Insumo(nombre=n);x.cantidad=v;x.unidad=str(d['unidad']);db.session.add(x)
  elif module=='pagos':
   p=db.session.get(Pedido,int(d['pedido']));assert p and p.status!='Cancelado' and not Pago.query.filter_by(pedido_id=p.id).first();assert d['metodo'] in ['Efectivo','Tarjeta','Yape','Plin'];db.session.add(Pago(pedido_id=p.id,monto=p.total,metodo=d['metodo']))
  else:return fail('Módulo inválido')
  db.session.commit();return jsonify(ok=True)
 except Exception: db.session.rollback();return fail('Datos inválidos o registro duplicado')
def initialize():
 db.create_all()
 for n in ['admin','cliente','empleado']: role(n)
 for i in range(1,11):
  if not db.session.get(Mesa,i): db.session.add(Mesa(id=i,capacidad=6,activa=True))
 db.session.flush()
 if not db.session.get(Migracion,'legacy-v1'):
  from sqlalchemy import Table,MetaData,select
  meta=MetaData(); tables=inspect(db.engine).get_table_names()
  if 'user' in tables:
   t=Table('user',meta,autoload_with=db.engine)
   for u in db.session.execute(select(t)).mappings():
    db.session.add(Usuario(id=u['id'],name=u['name'],email=u['email'],password=u['password'],rol=role(u['role'])))
  db.session.flush()
  if 'record' in tables:
   t=Table('record',meta,autoload_with=db.engine)
   records=list(db.session.execute(select(t)).mappings())
   for r in records:
    d=r['data']; d=json.loads(d) if isinstance(d,str) else d; k=r['kind']; common=dict(id=r['id'],created=r['created'])
    if k=='menu': db.session.add(Plato(**common,name=d['name'],cat=category(d['category']),price=d['price'],description=d.get('description',''),image=d.get('image',''),available=d.get('available',True)))
    elif k=='orders':
     p=Pedido(**common,owner=r['owner'],customer=d['customer'],total=d['total'],status=d['status']);p.items=[Detalle(name=i['name'],qty=i['qty'],price=i['price']) for i in d['items']];db.session.add(p)
    elif k=='reservations': db.session.add(Reserva(**common,owner=r['owner'],customer=d['customer'],date=datetime.fromisoformat(d['date']),people=d['people'],table=d['table'],status=d['status']))
  db.session.add(Migracion(id='legacy-v1'))
 db.session.flush()
 email=os.getenv('ADMIN_EMAIL','admin@celeststar.pe').strip().lower();pw=os.getenv('ADMIN_PASSWORD')
 if pw and not Usuario.query.filter_by(email=email).first():
  if len(pw)<12 and os.getenv('RENDER'): raise RuntimeError('ADMIN_PASSWORD debe tener al menos 12 caracteres')
  db.session.add(Usuario(name='Administrador',email=email,password=generate_password_hash(pw),rol=role('admin')))
 db.session.flush()
 if pw and os.getenv('RESET_ADMIN_PASSWORD')=='1':
  u=Usuario.query.filter_by(email=email).first()
  if not u or u.role!='admin' or len(pw)<12: raise RuntimeError('No se puede restablecer el administrador')
  u.password=generate_password_hash(pw);u.token=None
 if not Plato.query.first():
  for n,c,p in [('Ceviche especial','Entradas',32),('Lomo saltado','Fondos',29.9),('Ají de gallina','Fondos',24),('Arroz con mariscos','Fondos',35),('Chicha morada','Bebidas',8),('Maracuyá','Bebidas',7),('Suspiro limeño','Postres',12),('Causa limeña','Entradas',15)]: db.session.add(Plato(name=n,cat=category(c),price=p,description='Especialidad de la casa',image='',available=True))
 db.session.commit()
with app.app_context(): initialize()
if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.getenv('PORT',8000)))
