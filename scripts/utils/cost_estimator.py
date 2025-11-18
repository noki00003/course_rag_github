"""
Cost estimation and user confirmation for Gemini API usage.
"""

# Gemini 2.5 Flash pricing (per 1M tokens)
FLASH_INPUT_PRICE = 0.30  # USD per 1M tokens
FLASH_OUTPUT_PRICE = 2.50  # USD per 1M tokens

# Token estimates for OCR (SD resolution: 720px width)
TOKENS_PER_IMAGE = 900  # Approximate tokens for 720x1019px image
TOKENS_PER_PROMPT = 100  # OCR instruction prompt
TOKENS_PER_OUTPUT = 1500  # Average extracted text per page

# Cost threshold for user confirmation
CONFIRMATION_THRESHOLD_EUR = 0.30  # 30 cents
USD_TO_EUR = 0.89  # Approximate conversion rate


def estimate_ocr_cost(num_pages: int, model: str = "gemini-2.5-flash") -> dict:
    """
    Estimate the cost of OCR processing for a given number of pages.

    Args:
        num_pages: Number of PDF pages to process
        model: Gemini model name (currently only flash is used)

    Returns:
        dict with cost breakdown and total in USD and EUR
    """
    # Calculate token usage
    total_input_tokens = num_pages * (TOKENS_PER_IMAGE + TOKENS_PER_PROMPT)
    total_output_tokens = num_pages * TOKENS_PER_OUTPUT

    # Calculate costs
    input_cost_usd = (total_input_tokens / 1_000_000) * FLASH_INPUT_PRICE
    output_cost_usd = (total_output_tokens / 1_000_000) * FLASH_OUTPUT_PRICE
    total_cost_usd = input_cost_usd + output_cost_usd
    total_cost_eur = total_cost_usd * USD_TO_EUR

    return {
        "num_pages": num_pages,
        "model": model,
        "input_tokens": total_input_tokens,
        "output_tokens": total_output_tokens,
        "input_cost_usd": input_cost_usd,
        "output_cost_usd": output_cost_usd,
        "total_cost_usd": total_cost_usd,
        "total_cost_eur": total_cost_eur,
        "cost_per_page_eur": total_cost_eur / num_pages if num_pages > 0 else 0
    }


def format_cost_report(cost_info: dict) -> str:
    """Format cost information as a readable string."""
    return f"""📊 Kostenübersicht:
   - {cost_info['num_pages']} Seiten zu verarbeiten
   - Modell: {cost_info['model']}
   - Geschätzte Tokens: {cost_info['input_tokens']:,} Input, {cost_info['output_tokens']:,} Output
   - Geschätzte Kosten: ~{cost_info['total_cost_eur']:.4f}€ (${cost_info['total_cost_usd']:.4f})
   - Pro Seite: ~{cost_info['cost_per_page_eur']:.4f}€"""


def requires_confirmation(cost_info: dict) -> bool:
    """Check if user confirmation is required based on cost threshold."""
    return cost_info['total_cost_eur'] > CONFIRMATION_THRESHOLD_EUR


def get_user_confirmation(cost_info: dict) -> bool:
    """
    Ask user for confirmation if costs exceed threshold.

    Returns:
        True if user confirms, False otherwise
    """
    print(f"\n⚠️  WARNUNG: Geschätzte Kosten überschreiten {CONFIRMATION_THRESHOLD_EUR}€")
    print(format_cost_report(cost_info))
    print()

    response = input("Fortfahren? [j/N]: ").strip().lower()
    return response in ['j', 'ja', 'y', 'yes']


def check_and_confirm_costs(num_pages: int, model: str = "gemini-2.5-flash") -> bool:
    """
    Estimate costs and get user confirmation if needed.

    Args:
        num_pages: Number of pages to process
        model: Gemini model to use

    Returns:
        True if processing should continue, False otherwise
    """
    cost_info = estimate_ocr_cost(num_pages, model)

    # Always show cost estimate
    print(format_cost_report(cost_info))

    # Check if confirmation needed
    if requires_confirmation(cost_info):
        return get_user_confirmation(cost_info)
    else:
        print("   ✓ Kosten unter 30 Cent - automatisch fortfahren\n")
        return True
