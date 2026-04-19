/**
 * Common JavaScript utilities for Charity Medical Screening System
 */

// API base URL
const API_BASE = window.location.origin;

/**
 * Make API request with error handling
 */
async function apiRequest(endpoint, options = {}) {
    try {
        const response = await fetch(`${API_BASE}${endpoint}`, {
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            },
            ...options
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || 'Request failed');
        }

        return data;
    } catch (error) {
        console.error('API Error:', error);
        throw error;
    }
}

/**
 * Show alert message
 */
function showAlert(message, type = 'info') {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type}`;
    alertDiv.textContent = message;

    // Find or create alert container
    let container = document.querySelector('.alert-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'alert-container';
        container.style.cssText = 'position: fixed; top: 20px; right: 20px; z-index: 9999; max-width: 400px;';
        document.body.appendChild(container);
    }

    container.appendChild(alertDiv);

    // Auto-remove after 5 seconds
    setTimeout(() => {
        alertDiv.remove();
    }, 5000);
}

/**
 * Format date/time
 */
function formatDateTime(dateString) {
    if (!dateString) return '';
    const date = new Date(dateString);
    return date.toLocaleString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
}

/**
 * Format date only
 */
function formatDate(dateString) {
    if (!dateString) return '';
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
    });
}

/**
 * Calculate age from date of birth
 */
function calculateAge(dob) {
    const birthDate = new Date(dob);
    const today = new Date();
    let age = today.getFullYear() - birthDate.getFullYear();
    const monthDiff = today.getMonth() - birthDate.getMonth();

    if (monthDiff < 0 || (monthDiff === 0 && today.getDate() < birthDate.getDate())) {
        age--;
    }

    return age;
}

/**
 * Auto-refresh functionality
 */
function setupAutoRefresh(callback, interval = 30000) {
    let refreshInterval = setInterval(callback, interval);

    // Pause when tab is not visible
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) {
            clearInterval(refreshInterval);
        } else {
            callback();
            refreshInterval = setInterval(callback, interval);
        }
    });

    return refreshInterval;
}

/**
 * Show loading state on button
 */
function setButtonLoading(button, loading = true) {
    if (loading) {
        button.disabled = true;
        button.dataset.originalText = button.innerHTML;
        button.innerHTML = '<span class="loading"></span> Loading...';
    } else {
        button.disabled = false;
        button.innerHTML = button.dataset.originalText || button.innerHTML;
    }
}

/**
 * Get status badge HTML
 */
function getStatusBadge(status) {
    const statusMap = {
        'Registered': 'secondary',
        'In Ultrasound Queue': 'warning',
        'In Ultrasound': 'warning',
        'In Doctor Queue': 'primary',
        'With Doctor': 'primary',
        'In Pharmacy Queue': 'info',
        'Completed': 'success',
        'Waiting': 'warning',
        'In Progress': 'primary',
        'Pending': 'warning',
        'Printed': 'success'
    };

    const badgeType = statusMap[status] || 'secondary';
    return `<span class="badge badge-${badgeType}">${status}</span>`;
}

/**
 * Debounce function for search inputs
 */
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

/**
 * Initialize QR code scanner
 */
async function initQRScanner(videoElement, onScan) {
    try {
        // Check if browser supports getUserMedia
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            throw new Error('Camera access not supported in this browser');
        }

        const stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'environment' }
        });

        videoElement.srcObject = stream;
        videoElement.play();

        // Note: For full QR scanning, you would integrate a library like jsQR or html5-qrcode
        // This is a placeholder for the integration
        return stream;
    } catch (error) {
        console.error('Error accessing camera:', error);
        throw error;
    }
}

/**
 * Stop QR scanner
 */
function stopQRScanner(stream) {
    if (stream) {
        stream.getTracks().forEach(track => track.stop());
    }
}

/**
 * Validate form data
 */
function validateForm(formData, requiredFields) {
    const errors = [];

    for (const field of requiredFields) {
        if (!formData[field] || formData[field].toString().trim() === '') {
            errors.push(`${field.replace('_', ' ')} is required`);
        }
    }

    return errors;
}

/**
 * Export to CSV
 */
function exportToCSV(data, filename) {
    const csv = convertArrayToCSV(data);
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    window.URL.revokeObjectURL(url);
}

function convertArrayToCSV(data) {
    if (!data || data.length === 0) return '';

    const headers = Object.keys(data[0]);
    const csvRows = [];

    // Add header row
    csvRows.push(headers.join(','));

    // Add data rows
    for (const row of data) {
        const values = headers.map(header => {
            const value = row[header];
            // Escape quotes and wrap in quotes if contains comma
            const escaped = ('' + value).replace(/"/g, '""');
            return escaped.includes(',') ? `"${escaped}"` : escaped;
        });
        csvRows.push(values.join(','));
    }

    return csvRows.join('\n');
}

/**
 * Generate random patient QR code (for testing)
 */
function generateQRCode(nationalId) {
    return `QR-${nationalId}`;
}
