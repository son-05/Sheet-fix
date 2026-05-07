#!/bin/bash
cd "$(dirname "$0")/backend"
echo "Starting Django backend on http://localhost:8000"
python manage.py runserver 0.0.0.0:8000
