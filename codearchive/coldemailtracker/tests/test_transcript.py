import os, json, unittest
from pathlib import Path
from flask import Flask
from werkzeug.security import generate_password_hash
from transcript import register_transcript, blank, VaultError
class FakeStore:
 def __init__(self):self.item={'record':blank(),'revision':0,'updated_at':None}
 def get(self):return self.item
 def save(self,record,revision):
  if revision!=self.item['revision']:raise VaultError('Concurrent change detected. Reload before saving.')
  self.item={'record':record,'revision':revision+1,'updated_at':None};return self.item
class TestVault(unittest.TestCase):
 def setUp(self):
  os.environ['TRANSCRIPT_PASSWORD_HASH']=generate_password_hash('testing-password');os.environ['TRANSCRIPT_PATH']='/records-vault'
  self.app=Flask(__name__,template_folder=str(Path(__file__).resolve().parents[1]/'templates'),static_folder=str(Path(__file__).resolve().parents[1]/'static'));self.app.secret_key='test-only';register_transcript(self.app,FakeStore());self.client=self.app.test_client();self.path='/records-vault'
 def csrf(self):
  with self.client.session_transaction() as s:return s['csrf']
 def login(self):
  self.client.get(self.path+'/login');r=self.client.post(self.path+'/login',data={'csrf_token':self.csrf(),'password':'testing-password'});self.assertEqual(r.status_code,302)
 def test_gate(self):
  self.assertEqual(self.client.get(self.path+'/data').status_code,401);self.assertEqual(self.client.get(self.path+'/pdf').status_code,302);self.assertEqual(self.client.get(self.path).status_code,302)
 def test_save_pdf_logout(self):
  self.login();self.assertEqual(self.client.get(self.path).status_code,200);d=blank();d['profile']['name']='Test';r=self.client.post(self.path+'/save',data={'csrf_token':self.csrf(),'record':json.dumps(d),'revision':0});self.assertEqual(r.status_code,200);self.assertEqual(r.json['revision'],1);self.assertEqual(self.client.post(self.path+'/save',data={'csrf_token':self.csrf(),'record':json.dumps(d),'revision':0}).status_code,409);self.assertEqual(self.client.post(self.path+'/save',data={'record':json.dumps(d),'revision':1}).status_code,400);self.assertTrue(self.client.get(self.path+'/pdf').data.startswith(b'%PDF'));self.client.post(self.path+'/logout',data={'csrf_token':self.csrf()});self.assertEqual(self.client.get(self.path+'/data').status_code,401)
 def test_password_version(self):
  self.login();os.environ['TRANSCRIPT_PASSWORD_HASH']=generate_password_hash('new-password');self.assertEqual(self.client.get(self.path+'/data').status_code,401)
if __name__=='__main__':unittest.main()
