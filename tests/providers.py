from bridge.providers import describe,location,protect
import win32crypt,tempfile,os
from unittest.mock import patch
assert 'Image yes' in describe({'models':[{'key':'fixture','capabilities':{'vision':True}}]})
assert 'Image ?' in describe({'models':[{'name':'fixture'}]})
with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,{'LOCALAPPDATA':folder}):
    protect('OpenAI','synthetic-local-fixture')
    blob=location('OpenAI').read_bytes()
    assert b'synthetic-local-fixture' not in blob
    assert win32crypt.CryptUnprotectData(blob,b'OpenAI',None,None,1)[1]==b'synthetic-local-fixture'
print('PASS disposable Windows DPAPI round trip and model metadata parsing')
