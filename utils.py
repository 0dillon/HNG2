import os
import requests
import random
from PIL import Image, ImageDraw, ImageFont

# --- API Fetching ---

def fetch_countries():
    """Fetches country data from the REST Countries API."""
    url = os.environ.get('COUNTRIES_API_URL')
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status() # Raises an error for bad responses (4xx, 5xx)
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching countries: {e}")
        raise Exception(f"Could not fetch data from REST Countries API: {e}")

def fetch_exchange_rates():
    """Fetches exchange rates from the Exchange Rate API."""
    url = os.environ.get('EXCHANGE_RATE_API_URL')
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json().get('rates', {})
    except requests.exceptions.RequestException as e:
        print(f"Error fetching exchange rates: {e}")
        raise Exception(f"Could not fetch data from Exchange Rate API: {e}")

# --- Image Generation ---

def generate_summary_image(total_countries, top_5_gdp, last_refresh_time):
    """Generates a summary image and saves it to cache/summary.png"""
    print("Generating summary image...")
    # Ensure cache directory exists
    os.makedirs('cache', exist_ok=True)
    image_path = 'cache/summary.png'

    # Create a blank image
    width, height = 600, 400
    img = Image.new('RGB', (width, height), color='#1a202c') # Dark background
    d = ImageDraw.Draw(img)

    # Use a default font (small, but works everywhere)
    try:
        # For a nicer font, you'd include a .ttf file and use:
        # font_path = os.path.join("path", "to", "font.ttf")
        # font_title = ImageFont.truetype(font_path, 28)
        # font_body = ImageFont.truetype(font_path, 16)
        font_title = ImageFont.load_default(size=24)
        font_body = ImageFont.load_default(size=16)
    except IOError:
        print("Default font failed to load. Using fallback.")
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()


    # --- Draw Text ---
    text_color = '#e2e8f0' # Light text
    y_pos = 30

    d.text((30, y_pos), "Country API Status", fill=text_color, font=font_title)
    y_pos += 60

    d.text((30, y_pos), f"Total Countries: {total_countries}", fill=text_color, font=font_body)
    y_pos += 30
    d.text((30, y_pos), f"Last Refresh: {last_refresh_time.strftime('%Y-%m-%d %H:%M:%S Z')}", fill=text_color, font=font_body)
    y_pos += 50

    d.text((30, y_pos), "Top 5 by Estimated GDP:", fill=text_color, font=font_title)
    y_pos += 40

    for i, country in enumerate(top_5_gdp):
        gdp_str = f"${country.estimated_gdp:,.0f}" if country.estimated_gdp else "N/A"
        d.text((40, y_pos), f"{i+1}. {country.name}: {gdp_str}", fill=text_color, font=font_body)
        y_pos += 25

    # Save the image
    img.save(image_path)
    print(f"Summary image saved to {image_path}")