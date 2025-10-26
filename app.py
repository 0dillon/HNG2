import os
import random
from datetime import datetime, timezone
from flask import Flask, jsonify, request, send_file
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import desc, asc
from dotenv import load_dotenv

# Import our models and utils
from models import db, Country, Metadata
from utils import fetch_countries, fetch_exchange_rates, generate_summary_image

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)

# --- Database Configuration ---
# We check for a Railway-provided DATABASE_URL first.
# If not found, we fall back to our local .env variable.
if os.environ.get('DATABASE_URL'):
    # Railway's DATABASE_URL is for Postgres, but we need MySQL.
    # We'll build the URI from the individual MySQL parts Railway provides.
    # Note: Railway's variable names (e.g., MYSQLHOST) are what we map in railway.toml
    db_user = os.environ.get('DB_USER')
    db_pass = os.environ.get('DB_PASSWORD')
    db_host = os.environ.get('DB_HOST')
    db_port = os.environ.get('DB_PORT')
    db_name = os.environ.get('DB_NAME')
    
    # We must use 'mysql+pymysql://' as the driver prefix
    app.config['SQLALCHEMY_DATABASE_URI'] = f"mysql+pymysql://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"
else:
    # Fallback to local SQLite database
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('SQLALCHEMY_DATABASE_URI', 'sqlite:///local.db')

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize the database with our Flask app
db.init_app(app)

# --- Helper: Create Tables ---
# This block will create the database tables if they don't exist
# when the application first starts.
with app.app_context():
    db.create_all()

# --- API Endpoints ---

@app.route('/')
def home():
    return jsonify({"message": "Welcome to the Country Currency & Exchange API."})

@app.route('/countries/refresh', methods=['POST'])
def refresh_countries():
    try:
        # 1. Fetch External Data
        countries_data = fetch_countries()
        rates = fetch_exchange_rates()
        refresh_time = datetime.now(timezone.utc)
        
    except Exception as e:
        # 503 Service Unavailable
        return jsonify({"error": "External data source unavailable", "details": str(e)}), 503
    
    try:
        # 2. Process Data
        countries_to_upsert = []
        for country_data in countries_data:
            currency_code = None
            exchange_rate = None
            estimated_gdp = None

            # Rule: Handle currency
            if 'currencies' in country_data and country_data['currencies']:
                currency_code = country_data['currencies'][0].get('code')
            
            # Rule: Handle exchange rate and GDP
            if currency_code and currency_code in rates:
                exchange_rate = rates[currency_code]
                population = country_data.get('population', 0)
                random_multiplier = random.uniform(1000, 2000)
                estimated_gdp = (population * random_multiplier) / exchange_rate
            elif not currency_code:
                # Rule: If currencies array is empty
                estimated_gdp = 0

            countries_to_upsert.append({
                "name": country_data.get('name'),
                "capital": country_data.get('capital'),
                "region": country_data.get('region'),
                "population": country_data.get('population', 0),
                "currency_code": currency_code,
                "exchange_rate": exchange_rate,
                "estimated_gdp": estimated_gdp,
                "flag_url": country_data.get('flag'),
            })

        # 3. Save to Database (Upsert Logic)
        for country_info in countries_to_upsert:
            # Skip entries with no name or population (as per rules)
            if not country_info['name'] or country_info['population'] is None:
                continue

            # Find existing country by name (case-insensitive)
            existing_country = Country.query.filter(Country.name.ilike(country_info['name'])).first()
            
            if existing_country:
                # Update
                existing_country.capital = country_info['capital']
                existing_country.region = country_info['region']
                existing_country.population = country_info['population']
                existing_country.currency_code = country_info['currency_code']
                existing_country.exchange_rate = country_info['exchange_rate']
                existing_country.estimated_gdp = country_info['estimated_gdp']
                existing_country.flag_url = country_info['flag_url']
            else:
                # Insert
                new_country = Country(**country_info)
                db.session.add(new_country)

        # Update global refresh timestamp
        meta_refresh = Metadata.query.get('last_refreshed_at')
        if meta_refresh:
            meta_refresh.value = refresh_time.isoformat()
        else:
            db.session.add(Metadata(key='last_refreshed_at', value=refresh_time.isoformat()))
        
        # Commit all changes to the DB
        db.session.commit()

        # 4. Generate Image (After successful commit)
        total = Country.query.count()
        top_5 = Country.query.filter(Country.estimated_gdp.isnot(None)).order_by(desc(Country.estimated_gdp)).limit(5).all()
        generate_summary_image(total, top_5, refresh_time)

        return jsonify({
            "message": "Data refreshed successfully",
            "countries_processed": len(countries_to_upsert)
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Error during DB operation or image gen: {e}")
        return jsonify({"error": "Internal server error", "details": str(e)}), 500

@app.route('/countries', methods=['GET'])
def get_all_countries():
    try:
        # Start with a base query
        query = Country.query

        # Filtering
        region = request.args.get('region')
        if region:
            query = query.filter(Country.region.ilike(f"%{region}%"))
        
        currency = request.args.get('currency')
        if currency:
            query = query.filter(Country.currency_code.ilike(currency))

        # Sorting
        sort = request.args.get('sort')
        if sort:
            if sort == 'gdp_desc':
                query = query.order_by(desc(Country.estimated_gdp))
            elif sort == 'gdp_asc':
                query = query.order_by(asc(Country.estimated_gdp))
            elif sort == 'population_desc':
                query = query.order_by(desc(Country.population))
            elif sort == 'population_asc':
                query = query.order_by(asc(Country.population))
            elif sort == 'name_desc':
                query = query.order_by(desc(Country.name))
            else:
                query = query.order_by(asc(Country.name))
        else:
            query = query.order_by(asc(Country.name)) # Default sort

        countries = query.all()
        
        # Convert list of Country objects to list of dictionaries
        return jsonify([country.to_dict() for country in countries])

    except Exception as e:
        print(f"Error in /countries: {e}")
        return jsonify({"error": "Internal server error"}), 500

@app.route('/countries/<string:name>', methods=['GET'])
def get_country_by_name(name):
    # Find by name (case-insensitive)
    country = Country.query.filter(Country.name.ilike(name)).first()
    
    if not country:
        return jsonify({"error": "Country not found"}), 404
    
    return jsonify(country.to_dict())

@app.route('/countries/<string:name>', methods=['DELETE'])
def delete_country_by_name(name):
    country = Country.query.filter(Country.name.ilike(name)).first()
    
    if not country:
        return jsonify({"error": "Country not found"}), 404
        
    try:
        db.session.delete(country)
        db.session.commit()
        return '', 204 # 204 No Content
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Internal server error", "details": str(e)}), 500

@app.route('/status', methods=['GET'])
def get_status():
    try:
        total_countries = Country.query.count()
        last_refresh = Metadata.query.get('last_refreshed_at')
        
        return jsonify({
            "total_countries": total_countries,
            "last_refreshed_at": last_refresh.value if last_refresh else None
        })
    except Exception as e:
        return jsonify({"error": "Internal server error", "details": str(e)}), 500

@app.route('/countries/image', methods=['GET'])
def get_summary_image():
    image_path = 'cache/summary.png'
    if not os.path.exists(image_path):
        return jsonify({"error": "Summary image not found. Please run the refresh endpoint first."}), 404
        
    return send_file(image_path, mimetype='image/png')

# This is only for running the app locally
if __name__ == '__main__':
    app.run(debug=True, port=5001)