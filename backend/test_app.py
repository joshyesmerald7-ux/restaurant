import os, unittest
os.environ['DATABASE_URL']='sqlite:///:memory:'
os.environ['ADMIN_PASSWORD']='Prueba12345'
from app import app
class Flow(unittest.TestCase):
 def test_flow(self):
  c=app.test_client(); self.assertEqual(c.get('/').status_code,200)
  menu=c.get('/api/menu').json; self.assertTrue(menu)
  self.assertEqual(c.post('/api/register',json=dict(name='Cliente',email='cliente@test.pe',password='Prueba12345')).status_code,201)
  t=c.post('/api/login',json=dict(email='cliente@test.pe',password='Prueba12345')).json['token']; h={'Authorization':'Bearer '+t}
  self.assertEqual(c.get('/api/dashboard',headers=h).status_code,403)
  r=c.post('/api/orders',headers=h,json={'items':[{'id':menu[0]['id'],'qty':2}]}); self.assertEqual(r.status_code,201)
  a=c.post('/api/login',json=dict(email='admin@celeststar.pe',password='Prueba12345')).json['token']; ah={'Authorization':'Bearer '+a}
  self.assertEqual(c.put('/api/orders/'+str(r.json['id']),headers=ah,json={'status':'Entregado'}).status_code,200)
  self.assertGreater(c.get('/api/dashboard',headers=ah).json['sales'],0)
