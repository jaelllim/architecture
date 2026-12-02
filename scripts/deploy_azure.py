"""Configure and deploy this project without exposing keys or local auth files."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
CLI = os.environ.get('AZ_CLI','az')
GROUP='rg-erica-campus-guide'
APP='erica-campus-guide-2a151072'
AI='erica-guide-ai-2a151072'
STORAGE='ericaguide2a151072'

def az(*args):
    result=subprocess.run([CLI,*args,'--output','json'],capture_output=True,text=True)
    if result.returncode:
        # No captured provider output is emitted; configuration calls can contain secrets.
        raise RuntimeError('Azure command failed: '+' '.join(args[:3]))
    return json.loads(result.stdout) if result.stdout.strip() else None

account=az('cognitiveservices','account','show','-g',GROUP,'-n',AI)
keys=az('cognitiveservices','account','keys','list','-g',GROUP,'-n',AI)
connection=az('storage','account','show-connection-string','-g',GROUP,'-n',STORAGE)
settings={
 'AZURE_OPENAI_ENDPOINT': account['properties']['endpoint'],
 'AZURE_OPENAI_API_KEY':keys['key1'],
 'AZURE_OPENAI_DEPLOYMENT':'campus-guide-mini',
 'DEMO_USAGE_STORAGE':connection['connectionString'],
 'DEMO_DAILY_LIMIT':'30','DEMO_MONTHLY_LIMIT':'300',
 'PYTHONDONTWRITEBYTECODE':'1',
}
with tempfile.TemporaryDirectory(prefix='erica-deploy-') as temp:
    settings_path=Path(temp)/'settings.json'
    settings_path.write_text(json.dumps(settings));settings_path.chmod(0o600)
    az('functionapp','config','appsettings','set','-g',GROUP,'-n',APP,'--settings','@'+str(settings_path))
    settings_path.unlink()
    print('Server model settings and shared usage limit configured.',flush=True)
    package=Path(temp)/'app.zip'
    with ZipFile(package,'w',ZIP_DEFLATED) as z:
        for name in ('function_app.py','host.json','requirements.txt'):
            z.write(ROOT/name,name)
        for folder in ('src','data','web'):
            for p in sorted((ROOT/folder).rglob('*')):
                if p.is_file() and '__pycache__' not in p.parts and p.suffix in ('.py','.json','.txt','.html','.css','.js'):
                    z.write(p,str(p.relative_to(ROOT)))
    result=az('functionapp','deployment','source','config-zip','-g',GROUP,'-n',APP,'--src',str(package),'--build-remote','true','--timeout','600')
    print('Deployment command completed.',flush=True)
app=az('functionapp','show','-g',GROUP,'-n',APP)
host=app.get('defaultHostName') or app.get('properties',{}).get('defaultHostName')
if not host: raise RuntimeError('Function app hostname was not returned')
print('URL: https://'+host,flush=True)
state={ 'resource_group':GROUP,'function_app':APP,'ai_resource':AI,'storage_account':STORAGE,
        'url':'https://'+host,'deployment':'campus-guide-mini',
        'daily_request_limit':30,'monthly_request_limit':300 }
(ROOT/'deployment-state.json').write_text(json.dumps(state,indent=2)+'\n')
