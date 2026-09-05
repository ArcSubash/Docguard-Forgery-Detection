import requests
import json

url = 'http://localhost:8001/analyze'
pdf_path = r'E:\Projects\Document Forgery Detection\docguard\backend\uploads\1b4dba3f-136e-4886-a0d9-aa8f56a5d2de.pdf'

providers = [
    {
        "name": "cisco_netacad",
        "trustedDomains": ["netacad.com", "www.netacad.com"],
        "providerClass": "cisco_netacad",
        "active": True,
    }
]

with open(pdf_path, 'rb') as f:
    files = {'file': ('Networking_Basics_Cisco.pdf', f, 'application/pdf')}
    data = {
        'document_id': 'test-123',
        'file_type': 'pdf',
        'providers': json.dumps(providers),
    }
    resp = requests.post(url, files=files, data=data)

print('HTTP Status:', resp.status_code)
res = resp.json()
print('Verdict:', res.get('verdict'))
print('Score:', res.get('riskScore'))
print('Official Data:', res.get('officialData'))
print('OCR Fields:', res.get('ocrResults', {}).get('fields'))
print('Comparison:', res.get('comparison'))
print('Evidence:')
for ev in res.get('evidence', []):
    print('  *', ev.get('result'), '|', ev.get('check'), '=>', ev.get('description'))
