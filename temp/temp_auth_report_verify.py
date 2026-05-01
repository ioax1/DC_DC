from app import app

client = app.test_client()
results = []
results.append(f"HOME={client.get('/').status_code}")
results.append(f"WORKSPACE_REDIRECT={client.get('/workspace').status_code}")
results.append(f"ANALYZE_UNAUTH={client.post('/api/v2/analyze', json={'topology':'buck','Vin':48,'Vout':12,'Iout':5,'Fs':100,'ai_mode':'offline'}).status_code}")
register = client.post('/register', json={'username':'功能用户','email':'feature_user@example.com','password':'12345678'})
results.append(f"REGISTER={register.status_code}")
login = client.post('/login', json={'email':'feature_user@example.com','password':'12345678'})
results.append(f"LOGIN={login.status_code}")
results.append(f"QWEN_PING_AUTH={client.post('/api/v2/qwen_ping', json={'prompt':'请仅回复：联通正常'}).status_code}")
report = client.post('/api/v2/report/save_current', json={'topology':'buck','Vin':48,'Vout':12,'Iout':5,'Fs':100,'ai_mode':'offline'})
results.append(f"SAVE_REPORT={report.status_code} {report.get_json()}")
reports = client.get('/api/user/reports')
results.append(f"REPORTS={reports.status_code} {reports.get_json()}")
with open('temp_auth_report_verify.txt', 'w', encoding='utf-8') as f:
    f.write('\n'.join(results))
print('DONE')

