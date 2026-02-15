"""
Development script to test the bill analysis flow.
This script demonstrates how to use the BillAnalysisFlow programmatically.

To use:
    python run_flow.py [bill_image_url] [user_phone]

Example:
    python run_flow.py "https://example.com/bill.jpg" "+1234567890"
"""

import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from app.flows.content_generation.flow import BillAnalysisFlow
import asyncio


def main():
    # Example bill image URL (in production, this would come from Twilio)
    bill_image_url = sys.argv[1] if len(sys.argv) > 1 else "https://example.com/sample_bill.jpg"
    user_phone = sys.argv[2] if len(sys.argv) > 2 else "+919876543210"
    
    print("\n" + "=" * 70)
    print("🔌 ELECTRICITY BILL ANALYZER - TESTING")
    print("=" * 70)
    print(f"\nBill Image URL: {bill_image_url}")
    print(f"User Phone: {user_phone}")
    print("-" * 70)
    
    try:
        # Initialize and run the flow
        flow = BillAnalysisFlow()
        
        print("\n📊 Starting bill analysis...")
        result = flow.kickoff(
            bill_image_url=bill_image_url,
            user_phone=user_phone,
            user_query="Analyze my electricity bill"
        )
        
        # Display results
        print("\n" + "=" * 70)
        print("📋 ANALYSIS RESULTS")
        print("=" * 70)
        
        state = flow.state
        
        if state.extraction_status == 'success':
            print("\n✅ DATA EXTRACTION: SUCCESS")
            print("\nExtracted Data:")
            for key, value in state.extracted_data.items():
                if key != 'raw_text':
                    print(f"  • {key}: {value}")
        else:
            print(f"\n❌ DATA EXTRACTION: {state.extraction_status.upper()}")
            if state.error_message:
                print(f"  Error: {state.error_message}")
        
        if state.analysis_status == 'completed':
            print("\n✅ ANALYSIS: COMPLETED")
            print(f"\n📄 Bill Explanation:")
            print(f"  {state.bill_explanation[:200]}...")
            
            print(f"\n⚡ Consumption Factors:")
            print(f"  {state.consumption_factors[:200]}...")
            
            print(f"\n💡 Recommendations:")
            print(f"  {state.recommendations[:200]}...")
            
            print(f"\n💰 Estimated Savings:")
            print(f"  {state.estimated_savings[:200]}...")
        elif state.analysis_status == 'pending':
            print(f"\n⏳ ANALYSIS: PENDING")
        else:
            print(f"\n❌ ANALYSIS: {state.analysis_status.upper()}")
            if state.error_message:
                print(f"  Error: {state.error_message}")
        
        # Display formatted WhatsApp messages
        if state.final_output:
            print("\n" + "=" * 70)
            print("💬 WHATSAPP RESPONSE MESSAGES")
            print("=" * 70)
            for i, msg in enumerate(state.final_output, 1):
                print(f"\nMessage {i} ({msg.get('analysis_type', 'unknown')}):")
                print(f"  {msg.get('text', 'No text')[:150]}...")
        
        print("\n" + "=" * 70)
        print("✨ ANALYSIS COMPLETE")
        print("=" * 70)
        
    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
