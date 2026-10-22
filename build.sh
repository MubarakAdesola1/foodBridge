#!/usr/bin/env bash
# FoodBridge Ilorin — Render Build Script
# Exit immediately if a command exits with a non-zero status
set -o errexit

echo "=========================================="
echo "==> Starting FoodBridge Ilorin Build"
echo "=========================================="

echo "==> Upgrading pip and installing production requirements..."
pip install --upgrade pip
pip install -r requirements.txt

echo "==> Collecting static assets via WhiteNoise..."
python manage.py collectstatic --noinput

echo "==> Running database migrations..."
python manage.py migrate --noinput

echo "=========================================="
echo "==> Build completed successfully!"
echo "=========================================="
