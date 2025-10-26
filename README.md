# Country Currency & Exchange API (Python/Flask)

This is a RESTful API built with Python, Flask, and SQLAlchemy that fetches country and currency data from external sources, computes an estimated GDP, caches it in a MySQL database, and provides several endpoints for data retrieval and management.

## Tech Stack

-   **Backend:** Python 3, Flask
-   **Database:** MySQL (production), SQLite (local)
-   **ORM:** Flask-SQLAlchemy
-   **HTTP Client:** `requests`
-   **Image Generation:** `Pillow`
-   **Deployment:** Railway (via Docker)

## API Endpoints

-   `POST /countries/refresh`: Refreshes the database from external APIs and regenerates the summary image.
-   `GET /countries`: Gets all countries.
    -   Query Params: `?region=Africa`, `?currency=NGN`, `?sort=gdp_desc`
-   `GET /countries/<name>`: Gets a single country by name.
-   `DELETE /countries/<name>`: Deletes a country by name.
-   `GET /status`: Shows total countries and last refresh time.
-   `GET /countries/image`: Serves the `summary.png` image.

## Local Setup

1.  **Clone the repo.**
2.  **Create a virtual environment:**
    ```bash
    python3 -m venv venv
    ```
3.  **Activate it:**
    -   macOS/Linux: `source venv/bin/activate`
    -   Windows: `.\\venv\\Scripts\\Activate`
4.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```
5.  **Create a `.env` file** and copy the contents of `.env.example` (or just the local `SQLALCHEMY_DATABASE_URI`).
6.  **Run the app:**
    ```bash
    flask run --port 5001
    ```
7.  **Populate the database** by sending a `POST` request to `http://localhost:5001/countries/refresh`.