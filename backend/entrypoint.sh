#!/bin/sh
set -e

echo "Running migrations..."
python manage.py migrate --noinput

echo "Collecting static (noop in dev unless configured)..."
python manage.py collectstatic --noinput || true

echo "Done."
