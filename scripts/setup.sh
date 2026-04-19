#!/bin/bash

###############################################################################
# Charity Medical Screening System - Initial Setup Script
# This script sets up the application on a fresh Ubuntu 22.04 EC2 instance
###############################################################################

set -e  # Exit on any error

echo "======================================"
echo "Charity Medical System Setup"
echo "======================================"

# Update system packages
echo "Updating system packages..."
sudo apt-get update
sudo apt-get upgrade -y

# Install Python 3.11 and pip
echo "Installing Python 3.11..."
sudo apt-get install -y python3.11 python3.11-venv python3-pip

# Install PostgreSQL client
echo "Installing PostgreSQL client..."
sudo apt-get install -y postgresql-client libpq-dev

# Install Nginx
echo "Installing Nginx..."
sudo apt-get install -y nginx

# Install other dependencies
sudo apt-get install -y git curl

# Create application user (if not exists)
if ! id "charity-medical" &>/dev/null; then
    echo "Creating application user..."
    sudo useradd -r -s /bin/bash -d /var/www/charity-medical charity-medical
fi

# Create application directory
echo "Setting up application directory..."
sudo mkdir -p /var/www/charity-medical
sudo chown -R charity-medical:charity-medical /var/www/charity-medical

# Copy application files (assumes script is run from project directory)
echo "Copying application files..."
sudo cp -r . /var/www/charity-medical/
sudo chown -R charity-medical:charity-medical /var/www/charity-medical

# Create virtual environment
echo "Creating Python virtual environment..."
cd /var/www/charity-medical
sudo -u charity-medical python3.11 -m venv venv

# Install Python dependencies
echo "Installing Python dependencies..."
sudo -u charity-medical /var/www/charity-medical/venv/bin/pip install --upgrade pip
sudo -u charity-medical /var/www/charity-medical/venv/bin/pip install -r requirements.txt

# Create .env file if it doesn't exist
if [ ! -f /var/www/charity-medical/.env ]; then
    echo "Creating .env file..."
    sudo cp /var/www/charity-medical/.env.example /var/www/charity-medical/.env
    echo "⚠️  IMPORTANT: Edit /var/www/charity-medical/.env with your database credentials"
fi

# Create upload directory
echo "Creating upload directory..."
sudo mkdir -p /var/www/charity-medical/static/uploads
sudo chown -R charity-medical:charity-medical /var/www/charity-medical/static/uploads

# Set up Nginx configuration
echo "Configuring Nginx..."
sudo cp /var/www/charity-medical/scripts/nginx.conf /etc/nginx/sites-available/charity-medical
sudo ln -sf /etc/nginx/sites-available/charity-medical /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default

# Test Nginx configuration
sudo nginx -t

# Set up systemd service
echo "Creating systemd service..."
sudo cp /var/www/charity-medical/scripts/charity-medical.service /etc/systemd/system/
sudo systemctl daemon-reload

# Configure firewall (UFW)
echo "Configuring firewall..."
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

# Create log directory
sudo mkdir -p /var/log/charity-medical
sudo chown charity-medical:charity-medical /var/log/charity-medical

echo ""
echo "======================================"
echo "Setup Complete!"
echo "======================================"
echo ""
echo "Next steps:"
echo "1. Edit the database configuration in /var/www/charity-medical/.env"
echo "2. Initialize the database:"
echo "   cd /var/www/charity-medical"
echo "   source venv/bin/activate"
echo "   flask init-db"
echo "   flask seed-db"
echo "3. Start the application:"
echo "   sudo systemctl start charity-medical"
echo "   sudo systemctl enable charity-medical"
echo "4. Start Nginx:"
echo "   sudo systemctl start nginx"
echo "   sudo systemctl enable nginx"
echo ""
echo "Access the application at http://your-server-ip"
echo ""
