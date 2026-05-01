from app import app

client = app.test_client()
response = client.post('/api/v2/analyze', json={
    'topology': 'buck',
    'Vin': 48,
    'Vout': 12,
    'Iout': 5,
    'Fs': 100,
    'ai_mode': 'qwen'
})
print('STATUS=', response.status_code)
print('JSON=', response.get_json())

