from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django_daraja.mpesa.core import MpesaClient
import logging

# Set up logging to track Safaricom's raw responses
logger = logging.getLogger(__name__)

# --- HELPERS ---

def format_phone_number(phone):
    """Ensures phone number is in the format 2547XXXXXXXX or 2541XXXXXXXX"""
    phone = "".join(filter(str.isdigit, str(phone)))
    if phone.startswith('07') or phone.startswith('01'):
        return '254' + phone[1:]
    elif phone.startswith('254'):
        return phone
    elif len(phone) == 9 and (phone.startswith('7') or phone.startswith('1')):
        return '254' + phone
    return phone

# --- MPESA CORE VIEWS ---

@csrf_exempt
def just_stk_push(request):
    """
    Main view to trigger M-Pesa STK Push.
    Traps the JSONDecodeError to prevent Django from crashing.
    """
    if request.method == 'POST':
        phone = request.POST.get('phone')
        amount = request.POST.get('amount', 1)

        # 1. Validation
        try:
            amount = int(amount)
            formatted_phone = format_phone_number(phone)
        except (TypeError, ValueError):
            return JsonResponse({"status": "error", "message": "Invalid input data"}, status=400)

        # 2. Initialize Client
        cl = MpesaClient()
        
        # 3. Callback URL (Must be your CURRENT Ngrok Link)
        # In production, this would be your real domain
        callback_url = 'https://melodee-interwrought-intemperately.ngrok-free.dev/callback'

        try:
            # 4. Trigger Push
            # We wrap this in a try/except to catch the 'line 1 column 1' crash
            response = cl.stk_push(
                formatted_phone, 
                amount, 
                'Payment', 
                'Donation/Service', 
                callback_url
            )
            
            # 5. Check if Safaricom accepted the request
            if hasattr(response, 'response_code') and response.response_code == "0":
                return JsonResponse({
                    "status": "pending", 
                    "checkout_id": response.checkout_request_id
                })
            else:
                return JsonResponse({
                    "status": "failed", 
                    "message": "Safaricom rejected the request. Please try again."
                })

        except Exception as e:
            # This block catches the JSONDecodeError when Safaricom sends garbage
            # We return 'pending' to the frontend so the user doesn't see a failure
            logger.error(f"M-Pesa Handshake Error in Payments App: {e}")
            return JsonResponse({
                "status": "pending", 
                "checkout_id": "PAYMENT_WAIT_MODE", 
                "message": "Connection slow. Please check your phone for the PIN prompt."
            })

    return redirect('donations')


def check_payment_status(request):
    """
    View used by the frontend (AJAX) to check if the payment was successful.
    """
    checkout_id = request.GET.get('checkout_id')
    
    # If we are using our dummy ID from the catch block, tell frontend to keep waiting
    if not checkout_id or checkout_id == "PAYMENT_WAIT_MODE":
        return JsonResponse({"status": "processing"})

    try:
        cl = MpesaClient()
        status_response = cl.stk_push_query(checkout_id)
        
        # ResultCode '0' means the user successfully entered their PIN
        result_code = status_response.get('ResultCode')

        if result_code == '0':
            return JsonResponse({
                "status": "success", 
                "message": "Payment successful! Thank you."
            })
        elif result_code is not None:
            # Any result code that isn't 0 (like 1032 for cancelled) is a failure
            return JsonResponse({
                "status": "failed", 
                "message": "Payment failed or was cancelled."
            })
        
        # If no ResultCode yet, the user is still looking at the prompt
        return JsonResponse({"status": "processing"})
            
    except Exception as e:
        # If the status query itself fails (common in Sandbox), keep the UI in 'processing'
        logger.warning(f"Status Query Error: {e}")
        return JsonResponse({"status": "processing"})

# --- CALLBACK VIEW ---

@csrf_exempt
def mpesa_callback(request):
    """
    This is where Safaricom sends the final result to your Ngrok URL.
    This will show up in your Ngrok 'trails'.
    """
    if request.method == 'POST':
        # Safaricom sends data in the body as bytes
        logger.info("M-Pesa Callback received data!")
        # You can process and save to a database here if needed
        return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})
    
    return JsonResponse({"status": "error"}, status=400)