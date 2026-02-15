"""
Utility functions for the bill analysis app.
Includes template rendering, data processing, and helper methods.
"""

import os
from jinja2 import Environment, FileSystemLoader


def render_markdown(template_name: str, context: dict, template_dir: str) -> str:
    """
    Render a Markdown template with Jinja2.
    
    Args:
        template_name: Name of the template file
        context: Dictionary of variables to pass to template
        template_dir: Relative directory containing templates
        
    Returns:
        Rendered template as string
    """
    absolute_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), template_dir))
    env = Environment(loader=FileSystemLoader(absolute_dir))
    template = env.get_template(template_name)
    return template.render(context)


def format_currency(amount: float, currency: str = "INR") -> str:
    """
    Format amount as currency string.
    
    Args:
        amount: Numerical amount
        currency: Currency code (default INR)
        
    Returns:
        Formatted currency string
    """
    currency_symbols = {
        "INR": "₹",
        "USD": "$",
        "EUR": "€",
        "GBP": "£"
    }
    symbol = currency_symbols.get(currency, currency)
    return f"{symbol}{amount:,.2f}"


def format_kwh(kwh: float) -> str:
    """
    Format kilowatt-hours value.
    
    Args:
        kwh: Energy consumption in kWh
        
    Returns:
        Formatted string with units
    """
    return f"{kwh:,.2f} kWh"
