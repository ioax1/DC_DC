from pathlib import Path
from app import app

client = app.test_client()
response = client.get('/about')
html = response.get_data(as_text=True)
css = Path(r'E:\大创\buck&boost\static\css\ai_style.css').read_text(encoding='utf-8')
checks = {
    'status_200': response.status_code == 200,
    'hero_final': 'about-hero-final' in html,
    'mosaic_grid': 'about-mosaic-grid' in html,
    'metrics_band': 'about-metrics-band' in html,
    'css_mosaic': '.about-mosaic-grid' in css,
    'css_highlights': '.about-hero-highlights' in css,
}
with open(r'E:\大创\buck&boost\temp_about_final_verify.txt', 'w', encoding='utf-8') as f:
    for k, v in checks.items():
        f.write(f'{k}={v}\n')
print('DONE')

