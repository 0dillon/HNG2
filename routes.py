from flask import Blueprint, jsonify, request, send_file
from models import db, Country, AppStatus
from config import Config
import requests
import random
import os
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

api = Blueprint('api', __name__)

def fetch_countries_data():
    """Fetch country data from external API"""
    try:
        response = requests.get(Config.COUNTRIES_API, timeout=30)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        raise Exception(f"Could not fetch data from REST Countries API: {str(e)}")

def fetch_exchange_rates():
    """Fetch exchange rates from external API"""
    try:
        # Try primary API first
        response = requests.get(Config.EXCHANGE_API, timeout=30)
        response.raise_for_status()
        data = response.json()
        return data.get('rates', {})
    except requests.exceptions.RequestException as e:
        # Fallback to alternative API if primary fails
        try:
            alt_url = "https://api.exchangerate-api.com/v4/latest/USD"
            response = requests.get(alt_url, timeout=30)
            response.raise_for_status()
            data = response.json()
            return data.get('rates', {})
        except:
            raise Exception(f"Could not fetch data from Exchange Rate API: {str(e)}")

def calculate_gdp(population, exchange_rate):
    """Calculate estimated GDP"""
    if exchange_rate is None or exchange_rate == 0:
        return None
    random_multiplier = random.uniform(1000, 2000)
    return (population * random_multiplier) / exchange_rate

def generate_summary_image(countries):
    """Generate summary image with country statistics"""
    try:
        # Create image
        width, height = 800, 600
        img = Image.new('RGB', (width, height), color='white')
        draw = ImageDraw.Draw(img)
        
        # Try to use a default font, fallback to default if not available
        try:
            font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
            font_medium = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20)
            font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
        except:
            font_large = ImageFont.load_default()
            font_medium = ImageFont.load_default()
            font_small = ImageFont.load_default()
        
        # Header
        draw.text((20, 20), "Country Currency API - Summary", fill='black', font=font_large)
        draw.line([(20, 70), (780, 70)], fill='black', width=2)
        
        # Total countries
        total_countries = len(countries)
        draw.text((20, 90), f"Total Countries: {total_countries}", fill='black', font=font_medium)
        
        # Top 5 by GDP
        draw.text((20, 140), "Top 5 Countries by Estimated GDP:", fill='black', font=font_medium)
        
        # Sort countries by GDP
        sorted_countries = sorted(
            [c for c in countries if c.estimated_gdp is not None],
            key=lambda x: x.estimated_gdp,
            reverse=True
        )[:5]
        
        y_position = 180
        for idx, country in enumerate(sorted_countries, 1):
            gdp_formatted = f"${country.estimated_gdp:,.2f}" if country.estimated_gdp else "N/A"
            text = f"{idx}. {country.name} - {gdp_formatted}"
            draw.text((40, y_position), text, fill='black', font=font_small)
            y_position += 35
        
        # Timestamp
        timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        draw.text((20, height - 50), f"Last Refreshed: {timestamp}", fill='gray', font=font_small)
        
        # Save image
        os.makedirs(Config.CACHE_DIR, exist_ok=True)
        img.save(Config.SUMMARY_IMAGE_PATH)
        
    except Exception as e:
        print(f"Error generating image: {str(e)}")
        # Don't fail the entire refresh if image generation fails

@api.route('/countries/refresh', methods=['POST'])
def refresh_countries():
    """Fetch and cache all countries and exchange rates"""
    try:
        # Fetch data from external APIs
        countries_data = fetch_countries_data()
        exchange_rates = fetch_exchange_rates()
        
        # Process each country
        for country_data in countries_data:
            name = country_data.get('name')
            capital = country_data.get('capital')
            region = country_data.get('region')
            population = country_data.get('population', 0)
            flag_url = country_data.get('flag')
            currencies = country_data.get('currencies', [])
            
            # Handle currency
            currency_code = None
            exchange_rate = None
            estimated_gdp = None
            
            if currencies and len(currencies) > 0:
                # Get first currency code
                first_currency = currencies[0]
                currency_code = first_currency.get('code')
                
                if currency_code and currency_code in exchange_rates:
                    exchange_rate = exchange_rates[currency_code]
                    estimated_gdp = calculate_gdp(population, exchange_rate)
            else:
                # No currencies - set GDP to 0
                estimated_gdp = 0
            
            # Check if country exists (case-insensitive)
            existing_country = Country.query.filter(
                db.func.lower(Country.name) == name.lower()
            ).first()
            
            if existing_country:
                # Update existing country
                existing_country.capital = capital
                existing_country.region = region
                existing_country.population = population
                existing_country.currency_code = currency_code
                existing_country.exchange_rate = exchange_rate
                existing_country.estimated_gdp = estimated_gdp
                existing_country.flag_url = flag_url
                existing_country.last_refreshed_at = datetime.utcnow()
            else:
                # Insert new country
                new_country = Country(
                    name=name,
                    capital=capital,
                    region=region,
                    population=population,
                    currency_code=currency_code,
                    exchange_rate=exchange_rate,
                    estimated_gdp=estimated_gdp,
                    flag_url=flag_url
                )
                db.session.add(new_country)
        
        # Commit all changes
        db.session.commit()
        
        # Update app status
        total_countries = Country.query.count()
        status = AppStatus.get_or_create()
        status.update_refresh(total_countries)
        
        # Generate summary image
        all_countries = Country.query.all()
        generate_summary_image(all_countries)
        
        return jsonify({
            'message': 'Countries refreshed successfully',
            'total_countries': total_countries,
            'timestamp': datetime.utcnow().isoformat() + 'Z'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        error_message = str(e)
        
        if "Could not fetch data" in error_message:
            return jsonify({
                'error': 'External data source unavailable',
                'details': error_message
            }), 503
        
        return jsonify({
            'error': 'Internal server error',
            'details': error_message
        }), 500

@api.route('/countries', methods=['GET'])
def get_countries():
    """Get all countries with optional filtering and sorting"""
    try:
        query = Country.query
        
        # Filter by region
        region = request.args.get('region')
        if region:
            query = query.filter(Country.region.ilike(f'%{region}%'))
        
        # Filter by currency
        currency = request.args.get('currency')
        if currency:
            query = query.filter(Country.currency_code == currency.upper())
        
        # Sorting
        sort = request.args.get('sort')
        if sort == 'gdp_desc':
            query = query.order_by(Country.estimated_gdp.desc().nullslast())
        elif sort == 'gdp_asc':
            query = query.order_by(Country.estimated_gdp.asc().nullsfirst())
        elif sort == 'name_asc':
            query = query.order_by(Country.name.asc())
        elif sort == 'name_desc':
            query = query.order_by(Country.name.desc())
        elif sort == 'population_desc':
            query = query.order_by(Country.population.desc())
        elif sort == 'population_asc':
            query = query.order_by(Country.population.asc())
        
        countries = query.all()
        return jsonify([country.to_dict() for country in countries]), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'details': str(e)
        }), 500

@api.route('/countries/<string:name>', methods=['GET'])
def get_country(name):
    """Get a single country by name"""
    try:
        country = Country.query.filter(
            db.func.lower(Country.name) == name.lower()
        ).first()
        
        if not country:
            return jsonify({'error': 'Country not found'}), 404
        
        return jsonify(country.to_dict()), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'details': str(e)
        }), 500

@api.route('/countries/<string:name>', methods=['DELETE'])
def delete_country(name):
    """Delete a country by name"""
    try:
        country = Country.query.filter(
            db.func.lower(Country.name) == name.lower()
        ).first()
        
        if not country:
            return jsonify({'error': 'Country not found'}), 404
        
        db.session.delete(country)
        db.session.commit()
        
        return jsonify({
            'message': f'Country {name} deleted successfully'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': 'Internal server error',
            'details': str(e)
        }), 500

@api.route('/status', methods=['GET'])
def get_status():
    """Get API status"""
    try:
        status = AppStatus.get_or_create()
        
        return jsonify({
            'total_countries': status.total_countries,
            'last_refreshed_at': status.last_refreshed_at.isoformat() + 'Z' if status.last_refreshed_at else None
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'details': str(e)
        }), 500

@api.route('/countries/image', methods=['GET'])
def get_summary_image():
    """Serve the summary image"""
    try:
        if not os.path.exists(Config.SUMMARY_IMAGE_PATH):
            return jsonify({'error': 'Summary image not found'}), 404
        
        return send_file(
            Config.SUMMARY_IMAGE_PATH,
            mimetype='image/png',
            as_attachment=False
        )
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'details': str(e)
        }), 500