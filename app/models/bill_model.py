"""
Models for electricity bill processing and analysis.
Stores extracted bill data, analysis results, and user recommendations.
"""

from django.db import models
from django.utils import timezone


class ElectricityBill(models.Model):
    """Stores extracted electricity bill information."""
    
    user_phone = models.CharField(max_length=20, help_text="WhatsApp phone number of the user")
    
    # Extracted bill data
    kwh_consumed = models.FloatField(null=True, blank=True, help_text="kilowatt-hours consumed")
    total_cost = models.FloatField(null=True, blank=True, help_text="Total bill amount")
    tariff_rate = models.FloatField(null=True, blank=True, help_text="Per-unit tariff rate")
    billing_period_start = models.DateField(null=True, blank=True)
    billing_period_end = models.DateField(null=True, blank=True)
    service_provider = models.CharField(max_length=100, null=True, blank=True)
    
    # Image and processing
    bill_image_url = models.URLField(help_text="URL/path to the uploaded bill image")
    extraction_status = models.CharField(
        max_length=20,
        choices=[('pending', 'Pending'), ('success', 'Success'), ('failed', 'Failed')],
        default='pending'
    )
    extracted_text = models.TextField(null=True, blank=True, help_text="Raw OCR text from bill")
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Interactive question workflow
    awaiting_questions = models.BooleanField(default=False, help_text="Whether we're waiting for user answers to follow-up questions")
    pending_questions = models.JSONField(null=True, blank=True, help_text="List of pending questions to ask the user")
    question_index = models.IntegerField(default=0, help_text="Index of next question to ask")
    collected_answers = models.JSONField(null=True, blank=True, help_text="Collected answers from the user in order")
    
    class Meta:
        ordering = ['-created_at']
        
    def __str__(self):
        return f"Bill for {self.user_phone} - {self.created_at.date()}"


class BillAnalysis(models.Model):
    """Stores AI-generated analysis and recommendations for a bill."""
    
    bill = models.OneToOneField(ElectricityBill, on_delete=models.CASCADE, related_name='analysis')
    
    # Analysis content
    bill_explanation = models.TextField(help_text="Plain language explanation of bill contents")
    consumption_factors = models.TextField(help_text="Estimated factors driving current charges (seasonal, usage patterns)")
    recommendations = models.TextField(help_text="Personalized energy-saving recommendations")
    estimated_savings = models.TextField(help_text="Estimated savings from recommended actions")
    
    # Comparison metrics
    comparison_with_historical = models.TextField(null=True, blank=True, help_text="Comparison with user's historical bills")
    average_daily_consumption = models.FloatField(null=True, blank=True, help_text="Average daily consumption in kWh")
    
    # Status and metadata
    analysis_status = models.CharField(
        max_length=20,
        choices=[('pending', 'Pending'), ('completed', 'Completed'), ('failed', 'Failed')],
        default='pending'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        
    def __str__(self):
        return f"Analysis for {self.bill.user_phone} - {self.created_at.date()}"


class UserBillHistory(models.Model):
    """Tracks historical bills for each user for trend analysis."""
    
    user_phone = models.CharField(max_length=20, db_index=True)
    bill = models.ForeignKey(ElectricityBill, on_delete=models.CASCADE, related_name='history_record')
    
    # Stored for quick access during analysis
    kwh_consumed = models.FloatField()
    total_cost = models.FloatField()
    billing_month = models.DateField(help_text="First day of the billing month")
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-billing_month']
        unique_together = ('user_phone', 'billing_month')
    
    def __str__(self):
        return f"{self.user_phone} - {self.billing_month}"
