# WhatsApp Electricity Bill Analyzer

An AI-powered system that helps users analyze their electricity bills through WhatsApp. Users upload bill images, and the system extracts data, analyzes consumption patterns, and provides personalized energy-saving recommendations.

## Features

- **Bill Image Upload**: Users send electricity bill photos via WhatsApp
- **OCR Extraction**: Automatically extracts key metrics (kWh, cost, tariff, provider) from bill images using GPT-4 Vision
- **AI-Powered Analysis**: Uses CrewAI agents to analyze consumption patterns and identify cost drivers
- **Personalized Recommendations**: Provides specific, actionable energy-saving suggestions with estimated savings
- **Historical Comparison**: Compares current month's usage against historical data for trend analysis
- **WhatsApp Integration**: Seamless Twilio integration for receiving and sending WhatsApp messages

## Architecture

### Project Structure

```
Final/
├── app/
│   ├── models/
│   │   ├── bill_model.py           # ElectricityBill, BillAnalysis, UserBillHistory models
│   │   └── __init__.py
│   ├── crews/
│   │   └── bill_analysis_crew/     # CrewAI agents for bill processing
│   │       ├── crew.py             # BillAnalysisCrew with agents
│   │       └── config/
│   │           ├── agents.yaml     # Agent definitions
│   │           └── tasks.yaml      # Task definitions
│   ├── flows/
│   │   ├── bill_analysis_schema.py # Pydantic state schema
│   │   └── content_generation/
│   │       └── flow.py             # BillAnalysisFlow orchestration
│   ├── tools/
│   │   ├── bill_tools.py           # OCR, data parsing, historical comparison
│   │   ├── main_llm.py             # LLM configuration
│   │   ├── whatsapp_twilio.py      # WhatsApp/Twilio integration
│   │   └── __init__.py
│   ├── views/
│   │   ├── bill_analysis_view.py   # WhatsApp webhook handler
│   │   └── __init__.py
│   ├── prompts/
│   │   └── bill_analysis_guide.md  # Analysis guidelines for agents
│   ├── utils.py                     # Helper functions
│   └── admin.py                     # Django admin configuration
├── config/
│   ├── settings.py                  # Django settings with CrewAI config
│   ├── urls.py                      # URL routing
│   └── ...
└── requirements.txt                 # Python dependencies
```

### Data Models

**ElectricityBill**
- Stores uploaded bill images and extracted data
- Tracks extraction status and raw OCR output
- Linked to BillAnalysis for one-to-one relationship

**BillAnalysis**
- Stores AI-generated insights and recommendations
- Contains bill explanations, consumption factors, recommendations, and estimated savings
- Links to historical bill data for trend analysis

**UserBillHistory**
- Maintains historical bills per user for comparison
- Enables trend analysis and anomaly detection

## Workflow

1. **User sends bill image via WhatsApp** → Twilio webhook receives and validates request
2. **Image URL extracted** → Sent to BillAnalysisFlow
3. **OCR Extraction** → GPT-4 Vision extracts structured data using BillOCRTool
4. **Data Parsing** → BillDataParser validates and normalizes extracted values
5. **Analysis** → BillAnalysisCrew runs two sequential tasks:
   - **Data Extraction Task**: Calls OCR tool and parser
   - **Bill Analysis Task**: Generates insights, factors, and recommendations
6. **Response Formatting** → Results formatted into WhatsApp-friendly messages
7. **Send to User** → Twilio sends analysis back via WhatsApp

## Setup & Configuration

### Prerequisites

- Python 3.9+
- Django 4.2+
- OpenAI API key (for GPT-4 Vision)
- Twilio account with WhatsApp integration

### Installation

1. **Clone and setup**
```bash
cd Final
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

2. **Configure environment**
```bash
cp .env.example .env
# Edit .env with your API keys
```

3. **Setup database**
```bash
python manage.py migrate
```

4. **Create admin user**
```bash
python manage.py createsuperuser
```

5. **Run development server**
```bash
python manage.py runserver
```

### Environment Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `OPENAI_API_KEY` | OpenAI API key for GPT-4 Vision | `sk-...` |
| `OPENAI_MODEL` | Model to use | `gpt-4-turbo` |
| `TWILIO_ACCOUNT_SID` | Twilio account ID | `ACxxxxxxxx` |
| `TWILIO_AUTH_TOKEN` | Twilio authentication token | `your-token` |
| `TWILIO_WHATSAPP_NUMBER` | WhatsApp sender number | `+14155238886` |
| `SECRET_KEY` | Django secret key | Auto-generated or custom |

## API Endpoints

### WhatsApp Webhook

**Endpoint**: `POST /api/webhooks/whatsapp/bill/`

Receives WhatsApp messages from Twilio containing bill images. Automatically validates Twilio signatures and processes images through the analysis pipeline.

**Request Format** (Form data from Twilio):
```
NumMedia=1
MediaUrl0=https://media.twilio.com/...
From=whatsapp:+1234567890
```

**Response**: HTTP 200 OK with "OK" text

## Crew AI Integration

### BillAnalysisCrew

Two specialized agents work sequentially:

**1. Bill Extractor Agent**
- Role: Extract structured data from bill images
- Tools: `bill_ocr_tool`, `bill_data_parser`
- Task: Extract kWh, cost, tariff, provider, billing period

**2. Bill Analyzer Agent**
- Role: Generate insights and recommendations
- Tools: `historical_comparison`
- Task: Analyze patterns, identify cost drivers, suggest savings

### CrewAI Tools

| Tool | Description | Input |
|------|-------------|-------|
| `bill_ocr_tool` | Extracts text from bill images using GPT-4 Vision | Bill image URL |
| `bill_data_parser` | Validates and normalizes extracted data | Raw extracted JSON |
| `historical_comparison` | Compares with user's historical bills | Current kWh, cost, phone |

## Usage Examples

### Starting the Analysis Flow Manually

```python
from app.flows.content_generation.flow import BillAnalysisFlow

flow = BillAnalysisFlow()
result = flow.kickoff(
    bill_image_url="https://example.com/bill.jpg",
    user_phone="+1234567890"
)
```

### Accessing Bill Data

```python
from app.models import ElectricityBill, BillAnalysis

# Get latest bill for a user
bill = ElectricityBill.objects.filter(user_phone="+1234567890").latest('created_at')

# Get analysis results
analysis = bill.analysis
print(analysis.bill_explanation)
print(analysis.recommendations)
```

## Django Admin Interface

Access `/admin/` to manage:
- **Bills**: View extracted data, images, and extraction status
- **Analyses**: Review generated insights and recommendations
- **History**: Track user's billing history for trend analysis

## Logging

The application logs important events to help with debugging:

```python
import logging
logger = logging.getLogger('app')
logger.info("Bill analysis started for user")
```

Configure logging in `config/settings.py` under `LOGGING` dictionary.

## Error Handling

The system handles common errors gracefully:

- **Invalid image format** → Returns user-friendly error message
- **Extraction failures** → Logs error and sends retry instruction
- **Twilio validation failure** → Logs and returns 400 Bad Request
- **Missing API keys** → Raises ValueError on startup

## Security Considerations

1. **Twilio Signature Validation**: Enabled by default; can disable with `DISABLE_TWILIO_VALIDATION=true` for testing
2. **API Key Management**: Store keys in `.env` file, never commit to git
3. **User Data**: Bill data stored in database; consider adding encryption for sensitive fields
4. **CSRF Protection**: Django CSRF disabled for WhatsApp webhook (validated via Twilio signature)

## Performance Optimization

1. **Async Processing**: BillAnalysisFlow supports async execution for faster processing
2. **Caching**: Historical data cached during comparison
3. **Database Indexing**: User phone indexed in UserBillHistory for quick lookups
4. **Image Compression**: Consider compressing images before sending to OpenAI

## Future Enhancements

- [ ] Multi-language support for bill analysis
- [ ] Export recommendations as PDF
- [ ] Budget tracking and alerts
- [ ] Time-of-use tariff optimization
- [ ] Integration with smart meter APIs
- [ ] Seasonal forecasting
- [ ] Comparative analysis with similar households

## Troubleshooting

### "OPENAI_API_KEY not configured"
- Check `.env` file has valid `OPENAI_API_KEY`
- Ensure `python-decouple` is installed

### "Invalid Twilio request"
- Verify `TWILIO_AUTH_TOKEN` is correct
- Check `DISABLE_TWILIO_VALIDATION` environment variable
- Ensure webhook URL is correct in Twilio console

### "Bill extraction failed"
- Verify image is clear and readable
- Check OpenAI API usage limits
- Confirm `gpt-4-vision-preview` is available in your region

## Contributing

When extending this system:

1. Follow the existing CrewAI patterns for new analyses
2. Add new tools in `app/tools/`
3. Update YAML configs in `app/crews/*/config/`
4. Document new features in this README
5. Add database migrations: `python manage.py makemigrations`

## License

MIT License - See LICENSE file for details
