from app import app

client = app.test_client()
response = client.get('/about')
html = response.get_data(as_text=True)
checks = {
    'status_200': response.status_code == 200,
    'has_feature_grid': 'about-feature-grid' in html,
    'has_process_section': 'about-process-section' in html,
    'no_mosaic_grid': 'about-mosaic-grid' not in html,
    'no_metrics_band': 'about-metrics-band' not in html,
}
with open(r'E:\大创\buck&boost\temp_about_rollback_verify.txt', 'w', encoding='utf-8') as f:
    for k, v in checks.items():
        f.write(f'{k}={v}\n')
print('DONE')

