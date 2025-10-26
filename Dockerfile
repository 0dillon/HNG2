# 1. Use an official Python runtime as a parent image
FROM python:3.10-slim

# 2. Install system dependencies needed by Pillow for PNG/JPEG
RUN apt-get update && apt-get install -y \
    libjpeg-dev \
    zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

# 3. Set the working directory in the container
WORKDIR /app

# 4. Copy the dependencies file and install them
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy the rest of the application code
COPY . .

# 6. Expose the port the app will run on
# The $PORT variable is automatically set by Railway
EXPOSE $PORT

# 7. Define the command to run the application
# We use Gunicorn as the production server
# app:app means "in file app.py, find the variable named app"
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:$PORT", "app:app"]