"""
Bill Analysis Flow for orchestrating electricity bill processing.
Handles image upload, data extraction, analysis, and response generation.
"""

import asyncio
import json
import logging
from crewai.flow import Flow, listen, start
from asgiref.sync import sync_to_async
from app.crews import BillAnalysisCrew
from app.tools.main_llm import basic_llm
from app.models import ElectricityBill, BillAnalysis, UserBillHistory
from ..bill_analysis_schema import BillAnalysisState

logger = logging.getLogger(__name__)


class BillAnalysisFlow(Flow[BillAnalysisState]):
    """
    Flow for processing electricity bill images and generating analysis.
    
    Workflow:
    1. Receive bill image URL and user phone
    2. Extract data from bill using OCR
    3. Analyze consumption patterns and generate recommendations
    4. Store results in database
    5. Format response for WhatsApp
    """
    
    @start()
    def process_bill_image(self):
        """Start the flow by processing the uploaded bill image."""
        try:
            logger.info(f"Starting bill analysis for {self.state.user_phone}")
            # If a preliminary bill record was created by the webhook (with questions), use it
            bill = None
            try:
                bill = ElectricityBill.objects.filter(user_phone=self.state.user_phone, bill_image_url=self.state.bill_image_url).order_by('-created_at').first()
            except Exception:
                bill = None

            if bill is None:
                # Create bill record in database
                bill = ElectricityBill.objects.create(
                    user_phone=self.state.user_phone,
                    bill_image_url=self.state.bill_image_url,
                    extraction_status='pending'
                )
                logger.info(f"Created bill record: {bill.id}")
            else:
                logger.info(f"Using existing bill record: {bill.id}")

            self.state.bill_id = bill.id
            # If tariff_rate is already set on bill (from locality answers), propagate to state
            try:
                if bill.tariff_rate:
                    self.state.extracted_data = self.state.extracted_data or {}
                    self.state.extracted_data['tariff_rate'] = bill.tariff_rate
            except Exception:
                pass
            
            return self.state
            
        except Exception as e:
            logger.error(f"Error processing bill image: {e}")
            self.state.error_message = str(e)
            self.state.extraction_status = 'failed'
            return self.state
    
    @listen(process_bill_image)
    async def extract_bill_data(self):
        """Extract data from bill image using crew."""
        try:
            logger.info(f"Extracting bill data from {self.state.bill_image_url}")
            
            # Run extraction crew
            crew = BillAnalysisCrew()
            result = await crew.crew().kickoff_async(
                inputs={
                    "bill_image_url": self.state.bill_image_url,
                    "user_phone": self.state.user_phone
                }
            )
            
            # Parse extraction result
            result_str = result.raw if hasattr(result, 'raw') else str(result)
            
            logger.debug(f"Crew extraction result type: {type(result)}, raw type: {type(result_str)}")
            logger.debug(f"Crew result (first 500 chars): {str(result_str)[:500]}")
            
            try:
                # Try to extract JSON from result
                import re
                json_match = re.search(r'\{.*\}', result_str, re.DOTALL)
                if json_match:
                    extracted_data = json.loads(json_match.group())
                    self.state.extracted_data = extracted_data
                    self.state.extracted_text = extracted_data.get('raw_text', '')
                    self.state.extraction_status = 'success'
                    
                    logger.info(f"Extracted data: kwh={extracted_data.get('kwh_consumed')}, cost={extracted_data.get('total_cost')}, rate={extracted_data.get('tariff_rate')}")
                    
                    # Update bill record using sync_to_async for DB operations
                    @sync_to_async
                    def update_bill():
                        bill = ElectricityBill.objects.get(id=self.state.bill_id)
                        bill.kwh_consumed = extracted_data.get('kwh_consumed')
                        bill.total_cost = extracted_data.get('total_cost')
                        bill.tariff_rate = extracted_data.get('tariff_rate')
                        bill.service_provider = extracted_data.get('service_provider')
                        bill.billing_period_start = extracted_data.get('billing_period_start')
                        bill.billing_period_end = extracted_data.get('billing_period_end')
                        bill.extracted_text = self.state.extracted_text
                        bill.extraction_status = 'success'
                        bill.save()
                    
                    await update_bill()
                    logger.info(f"Successfully extracted bill data: {extracted_data}")
                    return self.state
                else:
                    self.state.error_message = "Could not parse extraction result"
                    self.state.extraction_status = 'failed'
                    logger.error("Failed to parse extraction result")
                    return self.state
                    
            except json.JSONDecodeError as e:
                self.state.error_message = f"Invalid JSON from extraction: {str(e)}"
                self.state.extraction_status = 'failed'
                logger.error(f"JSON decode error: {e}")
                return self.state
            
        except Exception as e:
            logger.error(f"Error extracting bill data: {e}", exc_info=True)
            self.state.error_message = str(e)
            self.state.extraction_status = 'failed'
            
            # Update bill record on error using sync_to_async
            @sync_to_async
            def update_bill_error():
                try:
                    bill = ElectricityBill.objects.get(id=self.state.bill_id)
                    bill.extraction_status = 'failed'
                    bill.save()
                except Exception:
                    pass
            
            try:
                await update_bill_error()
            except Exception:
                logger.exception("Failed to update bill error status")
            
            return self.state
    
    @listen(extract_bill_data)
    async def analyze_bill(self):
        """Analyze extracted bill data and generate recommendations."""
        try:
            if self.state.extraction_status != 'success':
                logger.warning("Skipping analysis - extraction failed")
                self.state.analysis_status = 'failed'
                return self.state
            
            logger.info(f"Analyzing bill for {self.state.user_phone}")
            
            # Check if analysis already exists (prevent duplicates)
            @sync_to_async
            def check_existing_analysis():
                return BillAnalysis.objects.filter(bill_id=self.state.bill_id).exists()
            
            if await check_existing_analysis():
                logger.info(f"Analysis already exists for bill {self.state.bill_id} — skipping")
                # Fetch existing analysis data and populate state
                @sync_to_async
                def fetch_existing_analysis():
                    analysis = BillAnalysis.objects.get(bill_id=self.state.bill_id)
                    return {
                        'bill_explanation': analysis.bill_explanation,
                        'consumption_factors': analysis.consumption_factors,
                        'recommendations': analysis.recommendations,
                        'estimated_savings': analysis.estimated_savings
                    }
                existing = await fetch_existing_analysis()
                self.state.bill_explanation = existing['bill_explanation']
                self.state.consumption_factors = existing['consumption_factors']
                self.state.recommendations = existing['recommendations']
                self.state.estimated_savings = existing['estimated_savings']
                self.state.analysis_status = 'completed'
                return self.state
            
            # Run analysis crew
            crew = BillAnalysisCrew()
            result = await crew.crew().kickoff_async(
                inputs={
                    "bill_image_url": self.state.bill_image_url,
                    "user_phone": self.state.user_phone,
                    "extracted_data": json.dumps(self.state.extracted_data)
                }
            )
            
            # Parse analysis result
            result_str = result.raw if hasattr(result, 'raw') else str(result)
            
            try:
                import re
                json_match = re.search(r'\{.*\}', result_str, re.DOTALL)
                if json_match:
                    analysis_data = json.loads(json_match.group())
                    
                    self.state.bill_explanation = analysis_data.get('bill_explanation', '')
                    self.state.consumption_factors = analysis_data.get('consumption_factors', '')
                    self.state.recommendations = analysis_data.get('recommendations', '')
                    self.state.estimated_savings = analysis_data.get('estimated_savings', '')
                    self.state.analysis_status = 'completed'
                    
                    # Create analysis record using sync_to_async
                    @sync_to_async
                    def create_analysis():
                        bill = ElectricityBill.objects.get(id=self.state.bill_id)
                        analysis = BillAnalysis.objects.create(
                            bill=bill,
                            bill_explanation=self.state.bill_explanation,
                            consumption_factors=self.state.consumption_factors,
                            recommendations=self.state.recommendations,
                            estimated_savings=self.state.estimated_savings,
                            comparison_with_historical=analysis_data.get('historical_context', ''),
                            analysis_status='completed'
                        )
                        return analysis
                    
                    await create_analysis()
                    logger.info(f"Analysis completed for bill {self.state.bill_id}")
                    return self.state
                else:
                    self.state.error_message = "Could not parse analysis result"
                    self.state.analysis_status = 'failed'
                    return self.state
                    
            except json.JSONDecodeError as e:
                logger.error(f"JSON decode error in analysis: {e}")
                self.state.error_message = f"Invalid analysis response: {str(e)}"
                self.state.analysis_status = 'failed'
                return self.state
            
        except Exception as e:
            logger.error(f"Error analyzing bill: {e}")
            self.state.error_message = str(e)
            self.state.analysis_status = 'failed'
            return self.state
    
    @listen(analyze_bill)
    def format_response(self):
        """Format analysis results for WhatsApp response."""
        try:
            messages = []
            
            if self.state.extraction_status == 'failed':
                messages.append({
                    "text": f"Sorry, I couldn't extract data from your bill image. {self.state.error_message}",
                    "analysis_type": "error"
                })
            elif self.state.analysis_status != 'completed':
                messages.append({
                    "text": f"Bill analysis encountered an error: {self.state.error_message}",
                    "analysis_type": "error"
                })
            else:
                # Format successful analysis into WhatsApp-friendly messages
                explanation_msg = f"📄 **Bill Explanation:**\n{self.state.bill_explanation[:1000]}"
                messages.append({
                    "text": explanation_msg,
                    "analysis_type": "explanation"
                })
                
                factors_msg = f"⚡ **Factors Driving Your Charges:**\n{self.state.consumption_factors[:1000]}"
                messages.append({
                    "text": factors_msg,
                    "analysis_type": "factors"
                })
                
                recommendations_msg = f"💡 **Energy Saving Recommendations:**\n{self.state.recommendations[:1000]}"
                messages.append({
                    "text": recommendations_msg,
                    "analysis_type": "recommendations"
                })
                
                savings_msg = f"💰 **Potential Savings:**\n{self.state.estimated_savings[:500]}"
                messages.append({
                    "text": savings_msg,
                    "analysis_type": "savings"
                })
            
            self.state.final_output = messages
            logger.info(f"Formatted {len(messages)} response messages")
            return self.state
            
        except Exception as e:
            logger.error(f"Error formatting response: {e}")
            self.state.final_output = [{
                "text": "An error occurred while processing your request. Please try again.",
                "analysis_type": "error"
            }]
            return self.state
    
    def kickoff(self, bill_image_url: str = None, user_phone: str = None, user_query: str = None):
        """Convenience wrapper to set initial state and start the flow.

        This ensures calling `flow.kickoff(...)` from the webhook triggers the
        `@start` decorated `process_bill_image` and all listeners.
        """
        try:
            if bill_image_url:
                self.state.bill_image_url = bill_image_url
            if user_phone:
                self.state.user_phone = user_phone
            if user_query is not None:
                self.state.user_query = user_query

            super().kickoff()
            return getattr(self.state, "final_output", [])
        except Exception:
            logger.exception("Error during kickoff")
            # Best-effort: return whatever is available in state
            return getattr(self.state, "final_output", [])
