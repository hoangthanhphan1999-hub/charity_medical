#!/bin/bash

###############################################################################
# Charity Medical Screening System - Deployment Script
# This script deploys updates to the application
###############################################################################

set -e  # Exit on any error

echo "======================================"
echo "Deploying Charity Medical System"
echo "======================================"

APP_DIR="/var/www/charity-medical"
APP_USER="charity-medical"

# Pull latest code (if using git)
if [ -d "$APP_DIR/.git" ]; then
    echo "Pulling latest code from repository..."
    cd $APP_DIR
    sudo -u $APP_USER git pull
else
    echo "⚠️  Not a git repository. Please manually update files."
fi

# Install/update dependencies
echo "Updating Python dependencies..."
sudo -u $APP_USER $APP_DIR/venv/bin/pip install --upgrade pip
sudo -u $APP_USER $APP_DIR/venv/bin/pip install -r $APP_DIR/requirements.txt

# Run database migrations (if any)
echo "Checking database migrations..."
# Add migration commands here if you add a migration system

# Restart application service
echo "Restarting application..."
sudo systemctl restart charity-medical

# Wait for service to start
sleep 3

# Check service status
if sudo systemctl is-active --quiet charity-medical; then
    echo "✓ Application service is running"
else
    echo "✗ Application service failed to start"
    sudo systemctl status charity-medical
    exit 1
fi

# Reload Nginx
echo "Reloading Nginx..."
sudo nginx -t && sudo systemctl reload nginx

# Check Nginx status
if sudo systemctl is-active --quiet nginx; then
    echo "✓ Nginx is running"
else
    echo "✗ Nginx failed to start"
    sudo systemctl status nginx
    exit 1
fi

echo ""
echo "======================================"
echo "Deployment Complete!"
echo "======================================"
echo ""
echo "Application logs:"
echo "  sudo journalctl -u charity-medical -f"
echo ""
echo "Nginx logs:"
echo "  sudo tail -f /var/log/nginx/charity-medical_error.log"
echo ""
