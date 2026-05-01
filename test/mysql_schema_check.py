from app import app
from src_core.auth import auth_service

print('storage_backend=', auth_service.get_storage_backend())
print('mysql_host=', app.config.get('MYSQL_HOST'))
print('mysql_user=', app.config.get('MYSQL_USER'))
print('mysql_database=', app.config.get('MYSQL_DATABASE'))

user = auth_service.get_user_by_email('schema_check@example.com')
print('query_ok=', user is None or isinstance(user, dict))

