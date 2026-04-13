import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ERS.settings')
django.setup()

from django.template.loader import render_to_string
from django.utils import timezone
from weasyprint import HTML

context = {
    'report_title': 'Personal Incident Report',
    'report_type': 'weekly',
    'generated_by': 'testuser',
    'date_generated': timezone.now().strftime("%Y-%m-%d %H:%M"),
    'report_content': '<table><tr><td>Test</td></tr></table>'
}

html_string = render_to_string('reports/pdf_base.html', context)
try:
    html = HTML(string=html_string)
    pdf = html.write_pdf()
    print("PDF generated successfully. Length:", len(pdf))
    print("Does it start with PDF magic?:", pdf.startswith(b'%PDF'))
except Exception as e:
    print("Exception occurred:", str(e))
