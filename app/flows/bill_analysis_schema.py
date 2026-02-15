"""
State schema for bill analysis flow.
Tracks the state of a bill from image upload through analysis completion.
"""

from pydantic import BaseModel
from typing import Dict, Optional, List


class BillAnalysisState(BaseModel):
    """State management for electricity bill analysis workflow."""
    
    # Input
    bill_image_url: str = ""
    user_phone: str = ""
    user_query: str = ""  # Additional context from user
    
    # Database reference
    bill_id: Optional[int] = None  # ID of the ElectricityBill record in DB
    
    # Extraction stage
    extraction_status: str = "pending"  # pending, completed, failed
    extracted_data: Dict = {}  # {kwh, total_cost, tariff, period, provider}
    extracted_text: str = ""  # Raw OCR output
    
    # Analysis stage
    analysis_status: str = "pending"  # pending, completed, failed
    bill_explanation: str = ""
    consumption_factors: str = ""
    recommendations: str = ""
    estimated_savings: str = ""
    
    # Historical comparison
    historical_comparison: Optional[str] = None
    
    # Final output
    final_output: List[Dict] = []  # [{text: str, analysis_type: str}, ...]
    whatsapp_send_output: Optional[List[str]] = None
    
    # Error handling
    error_message: Optional[str] = None
