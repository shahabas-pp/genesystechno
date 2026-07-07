import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'genesys.settings')
sys.path.insert(0, r'd:\Genesys Techno')
django.setup()

from django.contrib.auth.models import User
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@genesystechno.in', 'admin@123')
    print('Superuser created: admin / admin@123')
else:
    print('Admin already exists')
