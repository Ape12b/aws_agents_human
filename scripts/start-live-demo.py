import json,subprocess
creds=json.loads(subprocess.check_output(['aws','configure','export-credentials','--profile','signflow','--format','process']))
env={'AWS_ACCESS_KEY_ID':creds['AccessKeyId'],'AWS_SECRET_ACCESS_KEY':creds['SecretAccessKey'],'AWS_SESSION_TOKEN':creds.get('SessionToken',''),'AWS_REGION':'us-east-1','AWS_DEFAULT_REGION':'us-east-1','APP_ENV':'rehearsal','ANALYZER_MODE':'bedrock','BEDROCK_MODEL_ID':'us.amazon.nova-lite-v1:0','DATABASE_BACKEND':'sqlite','SQLITE_PATH':'/tmp/signflow-20-demo.db'}
code='import os,signal\nos.environ.update('+repr(env)+')\nopen("/tmp/signflow-20-demo.pid","w").write(str(os.getpid()))\nsignal.alarm(3600)\nimport uvicorn\nuvicorn.run("app.main:app",host="0.0.0.0",port=8081,log_level="info")'
subprocess.run(['docker','exec','-i','-e','PYTHONPATH=/build','signflow-sheet-api','python','-u','-'],input=code,text=True,check=True)
