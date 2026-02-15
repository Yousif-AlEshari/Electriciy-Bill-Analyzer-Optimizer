"""
Django admin configuration for bill analysis models.
Allows viewing and managing electricity bills and analyses through Django admin.
"""

from django.contrib import admin
from .models import ElectricityBill, BillAnalysis, UserBillHistory


@admin.register(ElectricityBill)
class ElectricityBillAdmin(admin.ModelAdmin):
    """Admin interface for electricity bills."""
    
    list_display = ('user_phone', 'kwh_consumed', 'total_cost', 'extraction_status', 'created_at')
    list_filter = ('extraction_status', 'created_at', 'service_provider')
    search_fields = ('user_phone', 'service_provider')
    readonly_fields = ('created_at', 'updated_at', 'extracted_text')
    
    fieldsets = (
        ('User Information', {
            'fields': ('user_phone',)
        }),
        ('Extracted Data', {
            'fields': ('kwh_consumed', 'total_cost', 'tariff_rate', 'service_provider'),
            'classes': ('collapse',)
        }),
        ('Billing Period', {
            'fields': ('billing_period_start', 'billing_period_end'),
            'classes': ('collapse',)
        }),
        ('Image & Processing', {
            'fields': ('bill_image_url', 'extraction_status', 'extracted_text'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(BillAnalysis)
class BillAnalysisAdmin(admin.ModelAdmin):
    """Admin interface for bill analysis results."""
    
    list_display = ('bill', 'analysis_status', 'created_at')
    list_filter = ('analysis_status', 'created_at')
    search_fields = ('bill__user_phone',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Bill Reference', {
            'fields': ('bill',)
        }),
        ('Analysis Content', {
            'fields': ('bill_explanation', 'consumption_factors', 'recommendations', 'estimated_savings'),
        }),
        ('Comparison & Metrics', {
            'fields': ('comparison_with_historical', 'average_daily_consumption'),
            'classes': ('collapse',)
        }),
        ('Status', {
            'fields': ('analysis_status',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(UserBillHistory)
class UserBillHistoryAdmin(admin.ModelAdmin):
    """Admin interface for user billing history."""
    
    list_display = ('user_phone', 'kwh_consumed', 'total_cost', 'billing_month')
    list_filter = ('user_phone', 'billing_month')
    search_fields = ('user_phone',)
    readonly_fields = ('created_at',)
    
    fieldsets = (
        ('User Information', {
            'fields': ('user_phone',)
        }),
        ('Billing Data', {
            'fields': ('kwh_consumed', 'total_cost', 'billing_month'),
        }),
        ('References', {
            'fields': ('bill',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
