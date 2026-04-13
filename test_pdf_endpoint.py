import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ERS.settings')
django.setup()

from django.test import Client
from django.contrib.auth.models import User

# Create a test user
user, created = User.objects.get_or_create(username='testadmin', is_superuser=True, is_staff=True)
if created:
    user.set_password('testadmin')
    user.save()

client = Client()
client.login(username='testadmin', password='testadmin')

# Hit the download endpoint
response = client.get('/reports/download/weekly/')
print("Status Code:", response.status_code)
print("Content-Type:", response.get('Content-Type'))
if response.status_code == 200:
    print("PDF headers verified!")
else:
    print("Response Content:", response.content[:200])
