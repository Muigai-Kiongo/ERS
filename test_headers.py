import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ERS.settings')
django.setup()

from django.test import RequestFactory
from sos.views import download_report
from django.contrib.auth.models import User

user, created = User.objects.get_or_create(username='testadmin', is_superuser=True, is_staff=True)
factory = RequestFactory()
request = factory.get('/reports/download/weekly/')
request.user = user

response = download_report(request, 'weekly')
print("Status Code:", response.status_code)
for k, v in response.items():
    print(k, ":", v)
