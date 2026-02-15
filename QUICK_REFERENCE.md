# Quick Reference: Bill Analyzer Structure

## File Organization

```
Final/
├── app/
│   ├── models/
│   │   ├── bill_model.py ............... ElectricityBill, BillAnalysis, UserBillHistory
│   │   └── __init__.py
│   ├── crews/
│   │   └── bill_analysis_crew/
│   │       ├── crew.py ................ BillAnalysisCrew (2 agents)
│   │       ├── config/
│   │       │   ├── agents.yaml ........ Agent definitions
│   │       │   └── tasks.yaml ......... Task definitions
│   │       └── __init__.py
│   ├── flows/
│   │   ├── bill_analysis_schema.py .... BillAnalysisState (Pydantic)
│   │   └── content_generation/
│   │       └── flow.py ............... BillAnalysisFlow (orchestration)
│   ├── tools/
│   │   ├── bill_tools.py ............. BillOCRTool, BillDataParser, HistoricalComparison
│   │   ├── main_llm.py ............... LLM configuration
│   │   ├── whatsapp_twilio.py ........ WhatsApp/Twilio functions
│   │   └── __init__.py
│   ├── views/
│   │   ├── bill_analysis_view.py ..... bill_analysis_webhook (WhatsApp endpoint)
│   │   └── __init__.py
│   ├── admin.py ....................... Django admin configs
│   ├── urls.py ........................ URL patterns
│   ├── utils.py ....................... Helper functions
│   ├── prompts/
│   │   └── bill_analysis_guide.md .... Analysis guidelines
│   └── migrations/
│       └── __init__.py
├── config/
│   ├── settings.py ................... OpenAI, Twilio, CrewAI config
│   └── urls.py ....................... Main URL routing
├── requirements.txt .................. Dependencies
├── .env.example ....................... Environment template
├── run_flow.py ........................ Testing script
├── README.md .......................... Full documentation
└── IMPLEMENTATION_GUIDE.md ............ Implementation details
```

---

## Component Quick Reference

### Models
```python
ElectricityBill
├── user_phone (CharField)
├── kwh_consumed (FloatField)
├── total_cost (FloatField)
├── tariff_rate (FloatField)
├── billing_period_start/end (DateField)
├── service_provider (CharField)
├── bill_image_url (URLField)
├── extracted_text (TextField)
└── extraction_status (CharField)

BillAnalysis (OneToOne with ElectricityBill)
├── bill_explanation (TextField)
├── consumption_factors (TextField)
├── recommendations (TextField)
├── estimated_savings (TextField)
├── comparison_with_historical (TextField)
└── analysis_status (CharField)

UserBillHistory
├── user_phone (CharField, indexed)
├── bill (ForeignKey to ElectricityBill)
├── kwh_consumed (FloatField)
├── total_cost (FloatField)
└── billing_month (DateField)
```

### Crews & Agents
```
BillAnalysisCrew
├── Agent: bill_extractor
│   └── Tools: bill_ocr_tool, bill_data_parser
│       └── Task: data_extraction_task
└── Agent: bill_analyzer
    └── Tools: historical_comparison
        └── Task: bill_analysis_task
```

### Tools
```
bill_ocr_tool
└── Input: bill_image_url
    └── Output: {"kwh_consumed", "total_cost", "tariff_rate", ...}

bill_data_parser
└── Input: extracted_json, user_phone
    └── Output: validated and normalized data

historical_comparison
└── Input: user_phone, current_kwh, current_cost
    └── Output: {"avg_kwh", "trend", "variance_percent", ...}

basic_llm (LLM configuration)
└── Model: gpt-4-turbo (configurable)
```

### Flow States
```
BillAnalysisFlow
├── @start: process_bill_image
│   └── Creates ElectricityBill record
├── @listen: extract_bill_data
│   └── Runs BillAnalysisCrew → extraction
├── @listen: analyze_bill
│   └── Runs BillAnalysisCrew → analysis, creates BillAnalysis
└── @listen: format_response
    └── Formats for WhatsApp (4 messages)
```

---

## Workflow Diagram

```
WhatsApp User
    ↓
Twilio Webhook
    ↓
bill_analysis_webhook (view)
    ↓
BillAnalysisFlow.process_bill_image()
    ├→ ElectricityBill record created
    ↓
BillAnalysisFlow.extract_bill_data()
    ├→ BillAnalysisCrew.kickoff()
    ├→ bill_extractor agent (uses OCR tool)
    ├→ data_extraction_task
    ├→ Bill record updated with extracted data
    ↓
BillAnalysisFlow.analyze_bill()
    ├→ BillAnalysisCrew.kickoff()
    ├→ bill_analyzer agent
    ├→ bill_analysis_task (uses historical comparison)
    ├→ BillAnalysis record created
    ↓
BillAnalysisFlow.format_response()
    ├→ Formats 4 messages (explanation, factors, recommendations, savings)
    ↓
send_whatsapp_messages()
    ├→ Twilio API
    ↓
WhatsApp User (receives 4 messages)
```

---

## API Endpoints

| Method | Path | Handler | Purpose |
|--------|------|---------|---------|
| POST | `/api/webhooks/whatsapp/bill/` | `bill_analysis_webhook` | Receive bill images from WhatsApp |

---

## Environment Variables

```bash
# OpenAI
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4-turbo
OPENAI_DEFAULT_TEMPERATURE=0.7

# Twilio
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_WHATSAPP_NUMBER=+14155238886

# Django
SECRET_KEY=your-key
DEBUG=True
ALLOWED_HOSTS=*

# CrewAI
CREWAI_VERBOSE=True

# Testing (optional)
DISABLE_TWILIO_VALIDATION=false
```

---

## Common Commands

```bash
# Setup
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser

# Running
python manage.py runserver

# Testing
python run_flow.py "https://example.com/bill.jpg" "+1234567890"

# Admin
python manage.py createsuperuser
# Navigate to http://localhost:8000/admin/

# Database
python manage.py makemigrations
python manage.py migrate
python manage.py shell
```

---

## Key Classes & Methods

### BillAnalysisCrew
```python
crew = BillAnalysisCrew()
result = await crew.crew().kickoff_async(inputs={
    "bill_image_url": "...",
    "user_phone": "+...",
    "extracted_data": json_string
})
```

### BillAnalysisFlow
```python
flow = BillAnalysisFlow()
flow.state.bill_image_url = "..."
flow.state.user_phone = "+..."
result = flow.kickoff(bill_image_url="...", user_phone="+...")

# Access state
flow.state.extraction_status  # 'success', 'failed', 'pending'
flow.state.analysis_status    # 'completed', 'failed', 'pending'
flow.state.final_output       # List of dicts with 'text', 'analysis_type'
```

### Whatsapp Integration
```python
from app.tools.whatsapp_twilio import send_whatsapp_messages

send_whatsapp_messages(
    to="+1234567890",
    messages=[
        {"text": "Bill explanation..."},
        {"text": "Factors...", "image": "url"}
    ]
)
```

### Utilities
```python
from app.utils import render_markdown, format_currency, format_kwh

render_markdown("template.md", {"var": value}, "../prompts")
format_currency(1500.50, "INR")      # ₹1,500.50
format_kwh(350.75)                   # 350.75 kWh
```

---

## Testing Checklist

- [ ] `.env` file created with API keys
- [ ] `python manage.py migrate` executed
- [ ] Django admin accessible at `/admin/`
- [ ] `python run_flow.py` executes without errors
- [ ] WhatsApp webhook receives Twilio requests
- [ ] ElectricityBill records created in database
- [ ] BillAnalysis records populated
- [ ] WhatsApp messages sent to users

---

## Troubleshooting Quick Links

| Issue | Solution |
|-------|----------|
| `ImportError: No module named 'crewai'` | `pip install -r requirements.txt` |
| `OPENAI_API_KEY not configured` | Add to `.env` file |
| `Twilio validation failed` | Set `DISABLE_TWILIO_VALIDATION=true` for testing |
| `No database tables` | Run `python manage.py migrate` |
| `Admin not accessible` | Run `python manage.py createsuperuser` |

---

## Next Steps for Extension

1. **Add new analysis crew**: Create `app/crews/new_analysis/`
2. **Add new tools**: Create in `app/tools/`
3. **New data storage**: Add models to `app/models/`
4. **New endpoints**: Add views to `app/views/`
5. **Database updates**: Run `python manage.py makemigrations && migrate`

---

## Key Patterns

### Adding a New Tool
```python
# In app/tools/new_tool.py
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

class NewToolInput(BaseModel):
    param: str = Field(..., description="...")

class NewTool(BaseTool):
    name: str = "Tool Name"
    description: str = "..."
    args_schema: Type[BaseModel] = NewToolInput
    
    def _run(self, param: str) -> str:
        # Implementation
        return "result"

new_tool = NewTool()
```

### Adding a New Agent
```python
# In crew.py
@agent
def new_agent(self) -> Agent:
    return Agent(
        config=self.agents_config['new_agent'],
        llm=basic_llm,
        tools=[new_tool]
    )

@task
def new_task(self) -> Task:
    return Task(
        config=self.tasks_config['new_task'],
        agent=self.new_agent()
    )
```

### Adding a New Model
```python
# In app/models/bill_model.py
class NewModel(models.Model):
    field = models.CharField(max_length=100)
    
    class Meta:
        ordering = ['-created_at']

# Add to __init__.py
from .bill_model import ..., NewModel
__all__ = [..., 'NewModel']
```

---

## Documentation Files

- **README.md** - Full user and setup documentation
- **IMPLEMENTATION_GUIDE.md** - Detailed implementation notes
- **QUICK_REFERENCE.md** (this file) - Quick lookup guide
- **PROMPT_GUIDE** (bill_analysis_guide.md) - Agent analysis guidelines

---

*Last Updated: 2026-02-12*
