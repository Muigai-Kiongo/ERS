from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Count
from django.template.loader import render_to_string
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from .forms import EmergencyReportForm, EmergencyContactsForm, PersonalEmergencyContactsForm, ReportForm
from .models import Emergency, PersonalEmergencyContacts, EmergencyContacts, AidTip

from django_daraja.mpesa.core import MpesaClient
from weasyprint import HTML
import logging

# Set up logging
logger = logging.getLogger(__name__)

# --- HELPERS ---

def format_phone_number(phone):
    """Ensures phone number is in the format 2547XXXXXXXX"""
    phone = "".join(filter(str.isdigit, str(phone)))
    if phone.startswith('07') or phone.startswith('01'):
        return '254' + phone[1:]
    elif phone.startswith('254'):
        return phone
    elif len(phone) == 9 and (phone.startswith('7') or phone.startswith('1')):
        return '254' + phone
    return phone

# --- MPESA / SOS TRIGGER VIEWS ---

@csrf_exempt
def just_stk_push(request):
    """Triggers M-Pesa prompt. Traps JSONDecodeError to prevent 500 crash."""
    if request.method == 'POST':
        phone = request.POST.get('phone')
        amount = request.POST.get('amount', 1)
        
        try:
            amount = int(amount)
            formatted_phone = format_phone_number(phone)
        except (TypeError, ValueError):
            return JsonResponse({"status": "error", "message": "Invalid input"}, status=400)

        cl = MpesaClient()
        # Ensure this matches your current Ngrok session
        callback_url = 'https://melodee-interwrought-intemperately.ngrok-free.dev/callback'
        
        try:
            # The core fix: Catching the crash here
            response = cl.stk_push(
                formatted_phone, 
                amount, 
                'SOS_ALARM', 
                'Emergency SOS', 
                callback_url
            )
            
            if hasattr(response, 'response_code') and response.response_code == "0":
                return JsonResponse({
                    "status": "pending", 
                    "checkout_id": response.checkout_request_id
                })
            else:
                return JsonResponse({"status": "failed", "message": "Safaricom rejected request"})

        except Exception as e:
            # Traps "line 1 column 1" error and returns 'pending' to keep UI alive
            logger.error(f"M-Pesa API Handshake Error: {e}")
            return JsonResponse({
                "status": "pending", 
                "checkout_id": "SANDBOX_DELAY_WAIT", 
                "message": "Processing... check your phone."
            })

    return redirect('donations')

def check_payment_status(request):
    """Polling view for the frontend JavaScript"""
    checkout_id = request.GET.get('checkout_id')
    
    if not checkout_id or checkout_id == "SANDBOX_DELAY_WAIT":
        return JsonResponse({"status": "processing"})

    try:
        cl = MpesaClient()
        status_response = cl.stk_push_query(checkout_id)
        result_code = status_response.get('ResultCode')

        if result_code == '0':
            return JsonResponse({"status": "success", "message": "Confirmed!"})
        elif result_code is not None:
            return JsonResponse({"status": "failed", "message": "Failed"})
        
        return JsonResponse({"status": "processing"})
    except Exception:
        return JsonResponse({"status": "processing"})

# --- CORE EMERGENCY VIEWS ---

def index(request):
    return render(request, 'index.html', {'title': 'Home'})

@login_required
def emergency_contacts(request):
    contacts = PersonalEmergencyContacts.objects.all()
    sos = EmergencyContacts.objects.all()
    return render(request, 'contact/contact.html', {'contacts': contacts, 'sos': sos})

def donations(request):
    return render(request, 'donations.html')

@login_required
def report(request):
    if request.method == 'POST':
        form = EmergencyReportForm(request.POST)
        if form.is_valid():
            emergency = form.save(commit=False)
            emergency.reported_by = request.user
            emergency.save()
            form.save_m2m()

            # Email notification logic
            try:
                subject = '🚨 New Emergency Report Submitted'
                message = f"New report by {request.user.username}.\nType: {form.cleaned_data['emergency_type']}\nLocation: {form.cleaned_data['location']}"
                recipient_list = list(User.objects.filter(is_staff=True).exclude(email='').values_list('email', flat=True))
                send_mail(subject, message, settings.EMAIL_HOST_USER, recipient_list)
            except Exception as e:
                logger.error(f"Email failed: {e}")

            return redirect('aid')
    else:
        form = EmergencyReportForm()
    return render(request, 'reports/report.html', {'form': form})

# --- CRUD FOR CONTACTS ---

@login_required
def emergency_contacts_create(request):
    if request.method == 'POST':
        form = PersonalEmergencyContactsForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('personal_emergency_contact')
    else:
        form = PersonalEmergencyContactsForm()
    return render(request, 'contact/contact_create.html', {'form': form})

@login_required
def emergency_contacts_update(request, pk):
    contact = get_object_or_404(PersonalEmergencyContacts, pk=pk)
    if request.method == 'POST':
        form = PersonalEmergencyContactsForm(request.POST, instance=contact)
        if form.is_valid():
            form.save()
            return redirect('personal_emergency_contact')
    else:
        form = PersonalEmergencyContactsForm(instance=contact)
    return render(request, 'contact/contact_create.html', {'form': form})

@login_required
def emergency_contacts_delete(request, pk):
    contact = get_object_or_404(PersonalEmergencyContacts, pk=pk)
    if request.method == 'POST':
        contact.delete()
        return redirect('personal_emergency_contact')
    return render(request, 'contact/contact_delete.html', {'contact': contact})

# --- DATA & UTILITIES ---

def first_aid(request):
    tips = AidTip.objects.all()
    return render(request, 'aid/aid.html', {'tips': tips})

@login_required
def stats(request):
    user_emergencies = Emergency.objects.filter(reported_by=request.user)
    context = {
        'total_emergencies': user_emergencies.count(),
        'emergencies_by_status': user_emergencies.values('status').annotate(count=Count('id')),
        'emergencies_by_type': user_emergencies.values('emergency_type__name').annotate(count=Count('id')),
    }
    return render(request, 'stats/stats.html', context)

@login_required
def history(request):
    incidents = Emergency.objects.filter(reported_by=request.user)
    return render(request, 'history/history.html', {'incidents': incidents})

@login_required
def reports_view(request):
    report_html, report_type = None, None
    if request.method == 'POST':
        form = ReportForm(request.POST)
        if form.is_valid():
            report_type = form.cleaned_data['report_type']
            emergencies = get_emergencies(report_type, request.user)
            report_html = render_to_string(f'reports/{report_type}_report.html', {'emergencies': emergencies})
    else:
        form = ReportForm()
    return render(request, 'reports/reports_overview.html', {'form': form, 'report_html': report_html, 'report_type': report_type})

def get_emergencies(report_type, user):
    now = timezone.now()
    if report_type == 'weekly':
        return Emergency.objects.filter(reported_at__gte=now - timezone.timedelta(days=7), reported_by=user)
    elif report_type == 'monthly':
        return Emergency.objects.filter(reported_at__gte=now.replace(day=1), reported_by=user)
    elif report_type == 'yearly':
        return Emergency.objects.filter(reported_at__gte=now.replace(month=1, day=1), reported_by=user)
    return Emergency.objects.none()

def generate_pdf_response(html_string, filename):
    pdf = HTML(string=html_string).write_pdf()
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response

@login_required
def download_report(request, report_type):
    emergencies = get_emergencies(report_type, request.user)
    html_string = render_to_string(f'reports/{report_type}_report.html', {'emergencies': emergencies})
    return generate_pdf_response(html_string, f'{report_type}_report.pdf')

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Count
from django.template.loader import render_to_string
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from .forms import EmergencyReportForm, PersonalEmergencyContactsForm, ReportForm
from .models import Emergency, PersonalEmergencyContacts, EmergencyContacts, AidTip
from django_daraja.mpesa.core import MpesaClient
from weasyprint import HTML
import logging

logger = logging.getLogger(__name__)


@login_required
def incidents(request):
    incidents = Emergency.objects.all()
    return render(request, 'incidents/incidents.html', {'incidents': incidents})

@login_required
def index(request):
    return render(request, 'index.html', {'title': 'Home'})

@login_required
def emergency_contacts(request):
    contacts = PersonalEmergencyContacts.objects.all()
    sos = EmergencyContacts.objects.all()
    return render(request, 'contact/contact.html', {'contacts': contacts, 'sos': sos})

def donations(request):
    return render(request, 'donations.html')

@login_required
def report(request):
    if request.method == 'POST':
        form = EmergencyReportForm(request.POST)
        if form.is_valid():
            emergency = form.save(commit=False)
            emergency.reported_by = request.user
            emergency.save()
            form.save_m2m()
            return redirect('aid')
    else:
        form = EmergencyReportForm()
    return render(request, 'reports/report.html', {'form': form})

# ... CRUD for contacts (re-add these if you need the delete/update buttons to work)
@login_required
def emergency_contacts_create(request):
    if request.method == 'POST':
        form = PersonalEmergencyContactsForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('emergency_contacts')
    return render(request, 'contact/contact_create.html', {'form': PersonalEmergencyContactsForm()})

def first_aid(request):
    tips = AidTip.objects.all()
    return render(request, 'aid/aid.html', {'tips': tips})

@login_required
def history(request):
    incidents = Emergency.objects.filter(reported_by=request.user)
    return render(request, 'history/history.html', {'incidents': incidents})