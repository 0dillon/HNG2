from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import BigInteger, Float, String, Integer, DateTime
from sqlalchemy.sql import func

db = SQLAlchemy()

# Model for storing our countries
class Country(db.Model):
    id = db.Column(Integer, primary_key=True)
    name = db.Column(String(255), unique=True, nullable=False)
    capital = db.Column(String(255))
    region = db.Column(String(255))
    population = db.Column(BigInteger, nullable=False)
    currency_code = db.Column(String(10))
    exchange_rate = db.Column(Float)
    estimated_gdp = db.Column(Float)
    flag_url = db.Column(String(512))
    last_refreshed_at = db.Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Helper method to convert our model to a dictionary for JSON responses
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'capital': self.capital,
            'region': self.region,
            'population': self.population,
            'currency_code': self.currency_code,
            'exchange_rate': self.exchange_rate,
            'estimated_gdp': self.estimated_gdp,
            'flag_url': self.flag_url,
            'last_refreshed_at': self.last_refreshed_at.isoformat() if self.last_refreshed_at else None
        }

# Model for storing metadata like the last refresh time
class Metadata(db.Model):
    key = db.Column(String(255), primary_key=True)
    value = db.Column(String(255))