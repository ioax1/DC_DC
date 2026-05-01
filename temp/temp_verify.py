from app import app

client = app.test_client()

recommend = client.post('/api/v2/recommendations', json={
    'topology': 'buck',
    'Vin': '48',
    'Vout': '12',
    'Iout': '5',
    'Fs': '100',
    'ai_mode': 'offline'
}).get_json()
print('RECOMMEND=', recommend)

boost = client.post('/api/v2/analyze', json={
    'topology': 'boost',
    'Vin': 12,
    'Vout': 48,
    'Iout': 2,
    'Fs': 100,
    'ai_mode': 'offline'
}).get_json()
print('BOOST_EFF=', boost['data']['design_metrics']['efficiency'])

bad_buck = client.post('/api/v2/analyze', json={
    'topology': 'buck',
    'Vin': 12,
    'Vout': 24,
    'Iout': 5,
    'Fs': 100,
    'ai_mode': 'offline'
}).get_json()
print('BAD_BUCK=', bad_buck)

mode = client.post('/api/v2/model_mode', json={'mode': 'qwen'}).get_json()
print('MODE_SET=', mode)

