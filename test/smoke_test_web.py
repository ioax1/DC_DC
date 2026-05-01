from app import app


def main():
    client = app.test_client()

    home = client.get('/')
    assert home.status_code == 200
    assert '智能设计'.encode('utf-8') in home.data

    about = client.get('/about')
    assert about.status_code == 200

    manual = client.get('/manual')
    assert manual.status_code == 200

    workspace = client.get('/workspace')
    assert workspace.status_code == 200

    analyze_payload = {
        'topology': 'buck',
        'Vin': 48,
        'Vout': 12,
        'Iout': 5,
        'Fs': 100,
    }

    analyze = client.post('/api/v2/analyze', json=analyze_payload)
    assert analyze.status_code == 200, analyze.data
    analyze_json = analyze.get_json()
    assert analyze_json['status'] == 'success'
    assert 'design_metrics' in analyze_json['data']

    figures = client.get('/api/v2/figures/buck')
    assert figures.status_code == 200
    assert figures.get_json()['status'] == 'success'

    recommend = client.post('/api/v2/recommendations', json={
        'topology': 'buck',
        'Vin': '48',
        'Vout': '12',
        'Iout': '5',
        'Fs': '100',
        'ai_mode': 'offline'
    })
    assert recommend.status_code == 200
    assert recommend.get_json()['status'] == 'success'

    invalid_buck = client.post('/api/v2/analyze', json={
        'topology': 'buck', 'Vin': 12, 'Vout': 24, 'Iout': 5, 'Fs': 100, 'ai_mode': 'offline'
    })
    assert invalid_buck.status_code == 500 or invalid_buck.status_code == 400

    invalid_boost = client.post('/api/v2/analyze', json={
        'topology': 'boost', 'Vin': 48, 'Vout': 12, 'Iout': 5, 'Fs': 100, 'ai_mode': 'offline'
    })
    assert invalid_boost.status_code == 500 or invalid_boost.status_code == 400

    report = client.post('/api/v2/report', json=analyze_payload)
    assert report.status_code == 200
    assert report.get_json()['status'] == 'success'

    optimize = client.post('/optimize')
    assert optimize.status_code == 200
    assert optimize.get_json()['status'] in {'success', 'error'}

    optimize_boost = client.post('/optimize_boost')
    assert optimize_boost.status_code == 200
    assert optimize_boost.get_json()['status'] in {'success', 'error'}

    register = client.post('/register', json={
        'username': '测试用户',
        'email': 'tester_local@example.com',
        'password': '12345678'
    })
    assert register.status_code in {200, 400}

    login = client.post('/login', json={
        'email': 'tester_local@example.com',
        'password': '12345678'
    })
    assert login.status_code in {200, 400}

    auth_status = client.get('/api/auth/status')
    assert auth_status.status_code == 200
    assert auth_status.get_json()['status'] == 'success'

    print('SMOKE_OK')


if __name__ == '__main__':
    main()
