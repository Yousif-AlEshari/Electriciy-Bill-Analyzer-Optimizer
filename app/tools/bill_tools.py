"""
Tools for electricity bill processing.
Includes OCR extraction, data parsing, and analysis utilities.
"""

from typing import Type
from pydantic import BaseModel, Field
from crewai.tools import BaseTool
from openai import OpenAI
from django.conf import settings
import logging
import json
import requests
from io import BytesIO
from PIL import Image

logger = logging.getLogger(__name__)


class BillOCRInput(BaseModel):
    """Input schema for Bill OCR tool."""
    bill_image_url: str = Field(..., description="URL of the electricity bill image to extract text from")


class BillOCRTool(BaseTool):
    """Tool for extracting text from electricity bill images using OpenAI Vision."""
    
    name: str = "Electricity Bill OCR"
    description: str = (
        "Extracts text and structured data from electricity bill images using OCR. "
        "Returns extracted kwh, total cost, tariff rate, service provider, and billing period."
    )
    args_schema: Type[BaseModel] = BillOCRInput
    
    def _download_image_from_twilio(self, media_url: str) -> str:
        """
        Download image from Twilio URL and convert to base64 data URL.
        Twilio media URLs require authentication.
        
        Args:
            media_url: Twilio media URL
            
        Returns:
            Base64 data URL or original URL if download fails
        """
        try:
            sid = getattr(settings, 'TWILIO_ACCOUNT_SID', '')
            token = getattr(settings, 'TWILIO_AUTH_TOKEN', '')
            
            if not sid or not token:
                logger.warning("Twilio credentials not available, using URL directly")
                return media_url
            
            logger.info(f"Downloading image from Twilio: {media_url[:80]}...")
            response = requests.get(media_url, auth=(sid, token), timeout=30)
            response.raise_for_status()
            
            # Convert to base64 data URL
            import base64
            image_data = base64.b64encode(response.content).decode('utf-8')
            media_type = response.headers.get('content-type', 'image/jpeg')
            data_url = f"data:{media_type};base64,{image_data}"
            
            logger.info(f"Successfully downloaded and encoded image ({len(response.content)} bytes)")
            return data_url
            
        except Exception as e:
            logger.warning(f"Failed to download image from Twilio: {e}, will try URL directly")
            return media_url
    
    def _run(self, bill_image_url: str) -> str:
        """
        Extract structured data from bill image using GPT-4 Vision.
        
        Args:
            bill_image_url: URL of the bill image (Twilio or regular URL)
            
        Returns:
            JSON string with extracted data
        """
        try:
            openai_api_key = getattr(settings, 'OPENAI_API_KEY', None)
            if not openai_api_key:
                raise ValueError("OPENAI_API_KEY not configured in Django settings")
            
            logger.info(f"Starting OCR extraction for URL: {bill_image_url[:80]}...")
            
            # If it's a Twilio URL, download and convert to base64
            if 'twilio.com' in bill_image_url:
                logger.info("Detected Twilio URL, downloading with authentication...")
                bill_image_url = self._download_image_from_twilio(bill_image_url)
            
            client = OpenAI(api_key=openai_api_key)
            
            logger.info(f"Calling GPT-4o with image URL (first 80 chars): {bill_image_url[:80]}...")
            
            # Call GPT-4 Vision to extract bill data
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": """CRITICAL TASK: You MUST extract numerical values from this electricity bill.

This is an electricity bill in Arabic and/or English. Your job is to find and extract:
1. **kwh_consumed** - Look for consumption/usage amount. Keywords: "kWh", "استهلاك", "consumption", "kilowatt"
2. **total_cost** - Look for total amount due. Keywords: "total", "amount", "bill total", "المبلغ", "الإجمالي"
3. **tariff_rate** - Cost per unit. If not shown, CALCULATE IT: total_cost / kwh_consumed
4. **service_provider** - Company name (may be in Arabic)
5. **billing_period_start** and **billing_period_end** - Bill period dates
6. **raw_text** - Extract ALL visible text from the bill, including all Arabic text

EXTRACTION RULES:
- Look VERY CAREFULLY at ALL numbers visible on the bill
- Numbers can be formatted as: 100, 100.5, 100,5 (European), 100,000 (with commas)
- Convert Arabic numerals if present: ٠١٢٣٤٥٦٧٨٩
- Look for decimal separators (. or ,) carefully
- If a value is absolutely not found, use null (but try hard to find them!)
- ALWAYS return valid JSON - no markdown code blocks, no explanations

Return ONLY JSON (no markdown, no extra text):
{
    "kwh_consumed": <number or null>,
    "total_cost": <number or null>,
    "tariff_rate": <number or null>,
    "service_provider": "<text or null>",
    "billing_period_start": "<date or null>",
    "billing_period_end": "<date or null>",
    "currency": "<currency or null>",
    "raw_text": "<ALL text from bill - include Arabic"
}"""
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": bill_image_url
                                }
                            }
                        ]
                    }
                ],
                max_tokens=1500
            )
            
            result_text = response.choices[0].message.content
            logger.info(f"GPT-4o response received, length: {len(result_text)} chars")
            logger.debug(f"GPT-4o raw response: {result_text[:1000]}...")
            
            # Parse JSON from response
            try:
                extracted_data = json.loads(result_text)
                logger.info(f"Successfully extracted and parsed bill data: kwh={extracted_data.get('kwh_consumed')}, cost={extracted_data.get('total_cost')}, rate={extracted_data.get('tariff_rate')}")
                return json.dumps(extracted_data)
            except json.JSONDecodeError:
                # Try to extract JSON from the response if it's wrapped in markdown
                import re
                json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', result_text, re.DOTALL)
                if json_match:
                    try:
                        extracted_data = json.loads(json_match.group())
                        logger.info(f"Extracted JSON from markdown: kwh={extracted_data.get('kwh_consumed')}, cost={extracted_data.get('total_cost')}, rate={extracted_data.get('tariff_rate')}")
                        return json.dumps(extracted_data)
                    except json.JSONDecodeError as je:
                        logger.error(f"Failed to parse extracted JSON: {je}")
                        return json.dumps({
                            "error": f"Failed to parse JSON: {str(je)}",
                            "raw_response": result_text[:500]
                        })
                else:
                    logger.error(f"No JSON found in response. Response: {result_text[:300]}")
                    return json.dumps({
                        "error": "No JSON found in response",
                        "raw_response": result_text[:500]
                    })
                    
        except Exception as e:
            error_msg = f"Error extracting bill data: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return json.dumps({"error": error_msg})


class BillDataParserInput(BaseModel):
    """Input schema for bill data parser."""
    extracted_json: str = Field(..., description="JSON string with extracted bill data")
    user_phone: str = Field(..., description="User's phone number for context")


class BillDataParser(BaseTool):
    """Tool for parsing and validating extracted bill data."""
    
    name: str = "Bill Data Parser"
    description: str = (
        "Validates and normalizes extracted electricity bill data. "
        "Ensures data types are correct and fills in missing values where possible."
    )
    args_schema: Type[BaseModel] = BillDataParserInput
    
    def _run(self, extracted_json: str, user_phone: str) -> str:
        """
        Parse and validate extracted bill data.
        
        Args:
            extracted_json: JSON string with raw extracted data
            user_phone: User's phone number
            
        Returns:
            JSON string with validated and normalized data
        """
        try:
            data = json.loads(extracted_json)
            
            # Normalize and validate
            parsed = {
                "kwh_consumed": self._parse_float(data.get("kwh_consumed")),
                "total_cost": self._parse_float(data.get("total_cost")),
                "tariff_rate": self._parse_float(data.get("tariff_rate")),
                "service_provider": str(data.get("service_provider", "")).strip() or None,
                "billing_period_start": data.get("billing_period_start"),
                "billing_period_end": data.get("billing_period_end"),
                "currency": str(data.get("currency", "")).strip() or "INR",
                "raw_text": data.get("raw_text", ""),
                "user_phone": user_phone
            }
            
            # Calculate tariff if missing
            if parsed["tariff_rate"] is None and parsed["kwh_consumed"] and parsed["total_cost"]:
                parsed["tariff_rate"] = parsed["total_cost"] / parsed["kwh_consumed"]
            
            logger.info(f"Parsed bill data for {user_phone}: {parsed}")
            return json.dumps(parsed)
            
        except Exception as e:
            error_msg = f"Error parsing bill data: {str(e)}"
            logger.error(error_msg)
            return json.dumps({"error": error_msg})
    
    @staticmethod
    def _parse_float(value) -> float:
        """Safely parse float values."""
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None


class HistoricalComparisonInput(BaseModel):
    """Input for historical comparison tool."""
    user_phone: str = Field(..., description="User's phone number")
    current_kwh: float = Field(..., description="Current month's kWh consumption")
    current_cost: float = Field(..., description="Current month's total cost")


class HistoricalComparison(BaseTool):
    """Tool for comparing current bill with historical data."""
    
    name: str = "Historical Bill Comparison"
    description: str = (
        "Compares current electricity bill with user's historical data. "
        "Returns trends, average consumption, and anomalies."
    )
    args_schema: Type[BaseModel] = HistoricalComparisonInput
    
    def _run(self, user_phone: str, current_kwh: float, current_cost: float) -> str:
        """
        Compare current bill with historical bills.
        
        Args:
            user_phone: User's phone number
            current_kwh: Current month's kWh
            current_cost: Current month's cost
            
        Returns:
            JSON string with comparison analysis
        """
        try:
            from app.models import UserBillHistory
            
            # Get historical data
            history = UserBillHistory.objects.filter(
                user_phone=user_phone
            ).order_by('-billing_month')[:12]  # Last 12 months
            
            if not history:
                logger.info(f"No historical data found for {user_phone}")
                return json.dumps({
                    "has_history": False,
                    "message": "First bill analysis for this user",
                    "current_kwh": current_kwh,
                    "current_cost": current_cost
                })
            
            historical_kwh = [h.kwh_consumed for h in history]
            historical_cost = [h.total_cost for h in history]
            
            avg_kwh = sum(historical_kwh) / len(historical_kwh) if historical_kwh else 0
            avg_cost = sum(historical_cost) / len(historical_cost) if historical_cost else 0
            
            # Calculate variance
            kwh_variance = ((current_kwh - avg_kwh) / avg_kwh * 100) if avg_kwh > 0 else 0
            cost_variance = ((current_cost - avg_cost) / avg_cost * 100) if avg_cost > 0 else 0
            
            return json.dumps({
                "has_history": True,
                "months_of_history": len(history),
                "average_kwh": round(avg_kwh, 2),
                "average_cost": round(avg_cost, 2),
                "current_kwh": current_kwh,
                "current_cost": current_cost,
                "kwh_variance_percent": round(kwh_variance, 2),
                "cost_variance_percent": round(cost_variance, 2),
                "trend": "increasing" if kwh_variance > 10 else ("decreasing" if kwh_variance < -10 else "stable")
            })
            
        except Exception as e:
            error_msg = f"Error comparing with historical data: {str(e)}"
            logger.error(error_msg)
            return json.dumps({"error": error_msg})


# Create tool instances
bill_ocr_tool = BillOCRTool()
bill_data_parser = BillDataParser()
historical_comparison = HistoricalComparison()
