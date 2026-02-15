"""
WhatsApp webhook views for receiving and processing electricity bill images.
Integrates with Twilio to handle incoming messages and send analysis results.
"""

from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseNotAllowed
from django.views.decorators.csrf import csrf_exempt
import logging
import asyncio

from app.tools.whatsapp_twilio import (
    _validate_twilio_request,
    process_incoming_bill_image,
    send_whatsapp_messages,
)
from app.flows.content_generation.flow import BillAnalysisFlow
from app.models import ElectricityBill
import json
import os
from app.config.kwh_rates import KWH_RATES
import re

logger = logging.getLogger(__name__)


@csrf_exempt
def bill_analysis_webhook(request):
    """
    Endpoint to receive Twilio WhatsApp webhook POST requests for electricity bills.

    Handles bill image uploads:
    - Receives bill image via WhatsApp media
    - Extracts data using OCR
    - Analyzes consumption patterns
    - Sends insights and recommendations back to user
    
    Validates the signature (unless disabled via env), extracts the incoming
    image, runs the bill analysis flow, and sends results back via WhatsApp.
    """
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    # Optional validation
    try:
        ok = _validate_twilio_request(request)
    except Exception as e:
        logger.exception("Error validating Twilio request: %s", e)
        ok = False

    if not ok:
        logger.warning("Twilio request validation failed.")
        # Helpful debug logs when developing locally
        if os.getenv("DEBUG_WEBHOOK", "false").lower() == "true":
            try:
                logger.debug("Twilio Request META: %s", dict(request.META))
                logger.debug("Twilio Request POST: %s", dict(request.POST))
            except Exception:
                logger.exception("Failed to log request details")

        # If explicit disable is set, continue; otherwise reject
        if os.getenv("DISABLE_TWILIO_VALIDATION", "false").lower() == "true":
            logger.info("DISABLE_TWILIO_VALIDATION=true — proceeding despite failed validation")
        else:
            return HttpResponseBadRequest("Invalid Twilio request")

    # Check if this is a media message
    num_media = int(request.POST.get("NumMedia", 0))
    msg_text = request.POST.get('Body', '').strip()
    from_num = request.POST.get('From', '').replace('whatsapp:', '')
    
    if not from_num:
        logger.warning("No sender found in Twilio payload")
        return HttpResponseBadRequest("Missing sender")

    try:
        # Check if message contains an image (bill)
        if num_media > 0:
            logger.info(f"Bill image received from {from_num} with {num_media} media item(s)")

            # Process the bill image
            bill_image_url = process_incoming_bill_image(request)
            if not bill_image_url:
                logger.warning("Failed to process bill image")
                send_whatsapp_messages(from_num, [{
                    "text": "Sorry, I couldn't process the bill image. Please make sure it's a clear image and try again."
                }])
                return HttpResponse("OK")

            logger.info(f"Processing bill image for {from_num}: {bill_image_url}")

            # Create a preliminary bill record (answers will be collected after extraction)
            bill = ElectricityBill.objects.create(
                user_phone=from_num,
                bill_image_url=bill_image_url,
                extraction_status='pending',
                awaiting_questions=False,
                pending_questions=None,
                question_index=0,
                collected_answers=[],
            )

            # Extract bill data directly for immediate summary (don't wait for async flow)
            from app.tools.bill_tools import BillOCRTool, BillDataParser
            
            extracted_data = {}
            try:
                logger.info(f"Running direct OCR extraction for {from_num}")
                
                # Step 1: Extract raw text from image
                ocr_tool = BillOCRTool()
                ocr_result = ocr_tool._run(bill_image_url=bill_image_url)
                logger.info(f"OCR result: {ocr_result[:300]}...")
                
                # Step 2: Parse and validate the extracted data
                parser = BillDataParser()
                parsed_result = parser._run(extracted_json=ocr_result, user_phone=from_num)
                logger.info(f"Parsed result: {parsed_result[:300]}...")
                
                extracted_data = json.loads(parsed_result)
                
            except Exception as e:
                logger.exception(f"Direct OCR extraction failed: {e}")
                extracted_data = {}
            
            # Save extracted data to bill record
            if extracted_data and not extracted_data.get('error'):
                try:
                    bill.kwh_consumed = extracted_data.get('kwh_consumed')
                    bill.total_cost = extracted_data.get('total_cost')
                    bill.tariff_rate = extracted_data.get('tariff_rate')
                    bill.service_provider = extracted_data.get('service_provider')
                    bill.billing_period_start = extracted_data.get('billing_period_start')
                    bill.billing_period_end = extracted_data.get('billing_period_end')
                    bill.extracted_text = extracted_data.get('raw_text', '')
                    bill.extraction_status = 'success'
                    bill.save()
                    logger.info(f"Saved extracted data to bill {bill.id}")
                except Exception as e:
                    logger.exception(f"Failed to save extracted data: {e}")

            # Start the flow in background for analysis (will complete asynchronously)
            flow = BillAnalysisFlow()
            flow.state.bill_id = bill.id
            flow.state.bill_image_url = bill_image_url
            flow.state.user_phone = from_num
            flow.state.user_query = msg_text or ""
            flow.state.extracted_data = extracted_data  # Pre-populate with extracted data

            try:
                # Start the flow - it will run analyze and format asynchronously
                flow.kickoff(bill_image_url=bill_image_url, user_phone=from_num, user_query=msg_text or "")
            except Exception:
                logger.exception("flow.kickoff() failed")

            # Build a brief extraction summary from the extracted data we just got
            kwh = extracted_data.get('kwh_consumed')
            total = extracted_data.get('total_cost')
            tariff = extracted_data.get('tariff_rate') or bill.tariff_rate
            
            # Debug logging
            logger.info(f"Extraction result for {from_num}: kwh={kwh}, total={total}, tariff={tariff}")
            logger.info(f"Full extracted data: {extracted_data}")

            parts = []
            if kwh is not None and kwh != 0:
                parts.append(f"kWh: {kwh}")
            if total is not None and total != 0:
                parts.append(f"Total: {total}")
            if tariff is not None and tariff != 0:
                parts.append(f"Tariff: {tariff:.2f}")

            brief = " | ".join(parts) if parts else "Unable to extract numerical values. Please ensure the image is clear and contains an electricity bill."

            # Prepare questions and message — user may reply with all answers in a single message
            questions = [
                "1) Which area/locality is this bill for? (e.g., amman)",
                "2) Is this bill for the whole household or a single meter? Reply 'whole' or 'single'.",
                "3) Do you use air conditioning regularly? Reply 'yes' or 'no'.",
            ]

            message_lines = [f"Extraction summary: {brief}", "", "Please answer these 3 quick questions:"]
            message_lines.extend(questions)
            message_lines.append("")
            message_lines.append("You can answer all three in one message separated by commas or new lines (e.g., 'amman, whole, yes').")

            # Save pending questions on the bill record
            bill.pending_questions = questions
            bill.awaiting_questions = True
            bill.collected_answers = []
            bill.question_index = 0
            # If extraction found a tariff, update bill
            try:
                if tariff is not None:
                    bill.tariff_rate = bill.tariff_rate or tariff
            except Exception:
                logger.exception("Error setting tariff on bill")

            bill.save()

            # Send combined message
            send_whatsapp_messages(from_num, [{"text": "\n".join(message_lines)}])
            logger.info(f"Sent extraction summary + questions to {from_num}")
            return HttpResponse("OK")
        
        elif msg_text:
            # Handle text-only messages (could be answers to follow-up questions)
            logger.info(f"Text message from {from_num}: {msg_text[:200]}...")

            # Try to find a bill awaiting answers for this user
            pending_bill = ElectricityBill.objects.filter(user_phone=from_num, awaiting_questions=True).order_by('-created_at').first()
            if pending_bill:
                # Attempt to parse multiple answers in a single message (comma/newline/semicolon/slash separated)
                remaining = len(pending_bill.pending_questions or []) - (pending_bill.question_index or 0)
                split_answers = [s.strip() for s in re.split(r"[,;/\n|]", msg_text) if s.strip()]

                answers = pending_bill.collected_answers or []

                if len(split_answers) >= remaining and remaining > 0:
                    # Consume up to remaining answers
                    to_add = split_answers[:remaining]
                    answers.extend(to_add)
                    pending_bill.collected_answers = answers
                    pending_bill.question_index = (pending_bill.question_index or 0) + len(to_add)
                else:
                    # Treat as single answer to the current question
                    answers.append(msg_text)
                    pending_bill.collected_answers = answers
                    pending_bill.question_index = (pending_bill.question_index or 0) + 1

                # If there are more questions, send next
                if pending_bill.question_index < len(pending_bill.pending_questions or []):
                    next_q = pending_bill.pending_questions[pending_bill.question_index]
                    pending_bill.save()
                    send_whatsapp_messages(from_num, [{"text": next_q}])
                    logger.info(f"Sent follow-up question {pending_bill.question_index+1} to {from_num}")
                    return HttpResponse("OK")

                # All answers collected — mark complete and run analysis
                pending_bill.awaiting_questions = False
                pending_bill.save()

                send_whatsapp_messages(from_num, [{"text": "Thanks — I'll analyze your bill now and send recommendations shortly."}])
                logger.info(f"All answers collected for bill {pending_bill.id}, starting analysis")

                # Prepare flow state and include collected answers (e.g., location)
                flow = BillAnalysisFlow()
                flow.state.bill_image_url = pending_bill.bill_image_url
                flow.state.user_phone = from_num
                flow.state.bill_id = pending_bill.id
                
                # Parse collected answers
                try:
                    locality = (answers[0].strip().lower() if len(answers) > 0 else 'amman')
                    meter_type = (answers[1].strip().lower() if len(answers) > 1 else 'single')
                    uses_ac = (answers[2].strip().lower() == 'yes' if len(answers) > 2 else False)
                    
                    context = {
                        "locality": locality,
                        "meter_type": meter_type,
                        "uses_ac": uses_ac,
                    }
                except Exception:
                    context = {"locality": "amman", "meter_type": "single", "uses_ac": False}
                
                flow.state.user_query = json.dumps(context)
                
                # Calculate and set the correct tariff rate based on consumption and locality
                from app.config.kwh_rates import get_tariff_rate, calculate_bill_cost
                locality = context.get('locality', 'amman')
                meter_type = context.get('meter_type', 'single')
                uses_ac = context.get('uses_ac', False)
                kwh = pending_bill.kwh_consumed or 0
                
                try:
                    if kwh > 0:
                        # Get the correct tariff rate in Fils per kWh
                        tariff_fils = get_tariff_rate(locality, kwh, meter_type, uses_ac)
                        tariff_dinars = tariff_fils / 1000
                        
                        # Update bill with correct tariff
                        pending_bill.tariff_rate = tariff_dinars
                        
                        # Recalculate bill cost based on correct tariff
                        correct_cost = calculate_bill_cost(kwh, tariff_fils)
                        pending_bill.total_cost = correct_cost
                        
                        pending_bill.save()
                        
                        logger.info(f"Updated bill {pending_bill.id}: locality={locality}, kwh={kwh}, tariff={tariff_dinars:.4f} JD/kWh ({tariff_fils} Fils), cost={correct_cost:.2f} JD")
                except Exception as e:
                    logger.exception(f"Error calculating tariff rate: {e}")

                # Include extracted data in flow
                flow.state.extracted_data = {
                    "kwh_consumed": pending_bill.kwh_consumed,
                    "total_cost": pending_bill.total_cost,
                    "tariff_rate": pending_bill.tariff_rate,
                    "service_provider": pending_bill.service_provider,
                    "billing_period_start": pending_bill.billing_period_start,
                    "billing_period_end": pending_bill.billing_period_end,
                    "raw_text": pending_bill.extracted_text,
                }

                # Run the flow
                try:
                    flow.kickoff(bill_image_url=pending_bill.bill_image_url, user_phone=from_num, user_query=flow.state.user_query)
                except Exception:
                    logger.exception('Failed to kickoff flow')

                # Send back whatever the flow prepared
                messages = flow.state.final_output or []
                if messages:
                    wa_messages = [{"text": msg.get("text", "")} for msg in messages]
                    send_whatsapp_messages(from_num, wa_messages)
                else:
                    send_whatsapp_messages(from_num, [{"text": "Analysis completed but no results generated."}])
                return HttpResponse("OK")

            # No pending questions — default reply
            send_whatsapp_messages(from_num, [{
                "text": "Hello! Please send me a photo of your electricity bill and I'll analyze it for you. 📸"
            }])
            return HttpResponse("OK")
        else:
            logger.warning("No media or text message found")
            return HttpResponseBadRequest("No message content")

    except Exception as e:
        logger.exception("Failed to process incoming WhatsApp message: %s", e)
        try:
            send_whatsapp_messages(from_num, [{
                "text": "Sorry, there was an error processing your request. Please try again later."
            }])
        except Exception as send_err:
            logger.exception("Failed to send error message back: %s", send_err)
        return HttpResponse(status=500)
