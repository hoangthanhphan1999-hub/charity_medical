#!/bin/bash

###############################################################################
# Charity Medical Screening System - Database Backup Script
# This script creates a backup of the PostgreSQL database
###############################################################################

set -e  # Exit on any error

# Load database credentials from .env file
if [ -f "/var/www/charity-medical/.env" ]; then
    export $(grep -v '^#' /var/www/charity-medical/.env | xargs)
else
    echo "Error: .env file not found"
    exit 1
fi

# Backup configuration
BACKUP_DIR="/var/backups/charity-medical"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="$BACKUP_DIR/backup_$TIMESTAMP.sql"
DAYS_TO_KEEP=7

echo "======================================"
echo "Database Backup"
echo "======================================"

# Create backup directory if it doesn't exist
mkdir -p $BACKUP_DIR

# Perform backup
echo "Creating database backup..."
PGPASSWORD=$DATABASE_PASSWORD pg_dump \
    -h $DATABASE_HOST \
    -p $DATABASE_PORT \
    -U $DATABASE_USER \
    -d $DATABASE_NAME \
    -F c \
    -f $BACKUP_FILE

# Compress backup
echo "Compressing backup..."
gzip $BACKUP_FILE

COMPRESSED_FILE="${BACKUP_FILE}.gz"

# Check if backup was successful
if [ -f "$COMPRESSED_FILE" ]; then
    BACKUP_SIZE=$(du -h "$COMPRESSED_FILE" | cut -f1)
    echo "✓ Backup created successfully: $COMPRESSED_FILE ($BACKUP_SIZE)"
else
    echo "✗ Backup failed"
    exit 1
fi

# Upload to S3 (optional - uncomment if using S3)
# if [ ! -z "$S3_BACKUP_BUCKET" ]; then
#     echo "Uploading to S3..."
#     aws s3 cp "$COMPRESSED_FILE" "s3://$S3_BACKUP_BUCKET/backups/" \
#         --region $AWS_REGION
#     echo "✓ Backup uploaded to S3"
# fi

# Delete old backups
echo "Cleaning up old backups (keeping last $DAYS_TO_KEEP days)..."
find $BACKUP_DIR -name "backup_*.sql.gz" -mtime +$DAYS_TO_KEEP -delete

# List recent backups
echo ""
echo "Recent backups:"
ls -lh $BACKUP_DIR/backup_*.sql.gz | tail -5

echo ""
echo "======================================"
echo "Backup Complete!"
echo "======================================"
echo ""
echo "To restore from this backup:"
echo "gunzip -c $COMPRESSED_FILE | pg_restore -h \$DATABASE_HOST -U \$DATABASE_USER -d \$DATABASE_NAME"
echo ""
