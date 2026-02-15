"""
Fixed kWh rates per locality for the city. Update this mapping as needed.
"""

# Example rates in INR per kWh (adjust to your city values)
KWH_RATES = {
# Electricity Tariffs in Amman (Jordan)

    "amman": {
        "residential": {
            "subsidized": {
                "1-300_kWh": 50,  # Fils per kWh
                "301-600_kWh": 100,  # Fils per kWh
                "above_600_kWh": 200  # Fils per kWh
            },
            "unsubsidized": {
                "1-1000_kWh": 120,  # Fils per kWh
                "above_1000_kWh": 150  # Fils per kWh
            }
        },
        "commercial": {
            "1-2000_kWh": 120,  # Fils per kWh
            "above_2000_kWh": 152  # Fils per kWh
        },
        "industrial": {
            "small": {
                "1-10000_kWh": 60,  # Fils per kWh
                "above_10000_kWh": 68  # Fils per kWh
            }
        },
        "telecom": 152,  # Fils per kWh
        "street_lighting": 114,  # Fils per kWh
        "hospitals_private": 140,  # Fils per kWh
        "armed_forces": 146  # Fils per kWh
    }
}


def get_tariff_rate(locality: str, consumption_kwh: float, meter_type: str = "single", uses_ac: bool = False) -> float:
    """
    Get the appropriate tariff rate for the given locality and consumption.
    
    Args:
        locality: City/locality name (e.g., 'amman')
        consumption_kwh: Total kWh consumed
        meter_type: 'single' for residential single meter, 'whole' for whole household
        uses_ac: Whether AC is used (for contextual notes)
    
    Returns:
        Tariff rate in Fils per kWh (divide by 1000 to get Dinars per kWh)
    """
    locality = locality.lower().strip() if locality else 'amman'
    
    # Get locality rates
    locality_rates = KWH_RATES.get(locality) or KWH_RATES.get('amman')
    if not locality_rates:
        return 100  # Default fallback
    
    # For single meter or residential use
    if meter_type == 'single' or meter_type == 'whole':
        residential_rates = locality_rates.get('residential')
        if residential_rates:
            # Use subsidized rates as default (more conservative estimate)
            subsidized = residential_rates.get('subsidized', {})
            
            if consumption_kwh <= 300:
                return subsidized.get('1-300_kWh', 50)
            elif consumption_kwh <= 600:
                return subsidized.get('301-600_kWh', 100)
            else:
                return subsidized.get('above_600_kWh', 200)
    
    # Commercial use
    commercial_rates = locality_rates.get('commercial', {})
    if consumption_kwh <= 2000:
        return commercial_rates.get('1-2000_kWh', 120)
    else:
        return commercial_rates.get('above_2000_kWh', 152)


def format_tariff_in_dinars(tariff_fils: float) -> float:
    """Convert Fils per kWh to Dinars per kWh."""
    return tariff_fils / 1000


def calculate_bill_cost(kwh: float, tariff_fils: float) -> float:
    """Calculate bill cost in Dinars given kWh and tariff in Fils."""
    return (kwh * tariff_fils) / 1000


