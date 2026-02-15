"""
URL patterns for bill analysis app.
"""

from django.urls import path
from . import views

urlpatterns = [
    path('webhooks/whatsapp/bill/', views.bill_analysis_webhook, name='bill_analysis_webhook'),
    # Alias for older/ngrok/twilio configs that point to /api/whatsapp-webhook/
    path('whatsapp-webhook/', views.bill_analysis_webhook, name='whatsapp_webhook_alias'),
]
