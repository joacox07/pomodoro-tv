import io
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import portable_app as app


class PortableTests(unittest.TestCase):
    def setUp(self):
        self.client=app.app.test_client()
        self.headers={'X-Timer-Token':app.TOKEN}
        self.base=dict(mode='pomodoro',focus=3,rest=2,rounds=1,res='720',quotes_enabled=True)
        with app.lock:
            app.state.update(status='idle',video=None,variants=[],devices={},renderer=None,cast=None,port=12345,media_token=None,media_files={})

    def test_private_link_and_api(self):
        self.assertEqual(self.client.get('/').status_code,403)
        self.assertEqual(self.client.get('/?token='+app.TOKEN).status_code,200)
        self.assertEqual(self.client.get('/api/status').status_code,403)
        self.assertEqual(self.client.get('/api/status',headers=self.headers).status_code,200)
        self.assertEqual(self.client.post('/api/preview',json=dict(self.base,focus=0),headers=self.headers).status_code,400)

    def test_variants_and_preview(self):
        self.assertEqual(self.client.post('/api/variant',json=self.base,headers=self.headers).status_code,200)
        with app.lock: previous=list(app.state['variants'])
        response=self.client.post('/api/preview',json=dict(self.base,where='start'),headers=self.headers)
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.data.startswith(bytes.fromhex('89504e47')))
        with app.lock: self.assertEqual(previous,app.state['variants'])
        response=self.client.post('/api/preview',json=dict(self.base,mode='classic',h=0,m=0,s=3,end_msg='FIN'),headers=self.headers)
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.data.startswith(bytes.fromhex('89504e47')))

    def test_range_and_mock_cast_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'video.mp4';path.write_bytes(b'0123456789')
            fake=MagicMock();fake.host='192.168.0.50';fake.uuid='123';fake.name='TV'
            with app.lock: app.state.update(video=path,devices={'123':fake},media_token='private-test-token',media_files={'private-test-token':path})
            self.assertEqual(self.client.get('/media/wrong.mp4').status_code,404)
            media=self.client.get('/media/private-test-token.mp4',headers={'Range':'bytes=2-5'})
            self.assertEqual(media.status_code,206);self.assertEqual(media.data,b'2345');media.close()
            with patch.object(app,'get_host_for',return_value='192.168.0.20'):
                response=self.client.post('/api/cast',json={'device':'123'},headers=self.headers)
            self.assertEqual(response.status_code,200)
            url=fake.media_controller.play_media.call_args.args[0]
            self.assertTrue(url.startswith('http://192.168.0.20:12345/media/'))
            self.assertEqual(self.client.post('/api/control',json={'action':'pause'},headers=self.headers).status_code,200)
            fake.media_controller.pause.assert_called_once()

    def test_classic_generation(self):
        cfg=dict(self.base,mode='classic',h=0,m=0,s=3,title='',end_msg='FIN',sound='none')
        self.assertEqual(self.client.post('/api/render',json=cfg,headers=self.headers).status_code,200)
        until=time.monotonic()+45
        while time.monotonic()<until:
            data=self.client.get('/api/status',headers=self.headers).get_json()
            if data['status'] not in ('rendering','casting'): break
            time.sleep(.1)
        self.assertEqual(data['status'],'ready',data['message'])
        self.assertTrue(data['media_url'])
        response=self.client.get(data['media_url'],headers={'Range':'bytes=0-31'});self.assertEqual(response.status_code,206);response.close()


if __name__=='__main__': unittest.main()
