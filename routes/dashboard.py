"""
Dashboard and configuration API routes
Updated for multi-event support
"""
from flask import Blueprint, request, jsonify, make_response
from models.patient import Patient
from models.prescription import Prescription, PharmacyQueue
from models.medicine import UltrasoundResult
from models.queue import Queue
from models.database import execute_query
from utils.event import get_user_event_id, get_active_event
import csv
import io
from datetime import date
import logging

logger = logging.getLogger(__name__)

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/api/dashboard/stats', methods=['GET'])
def get_dashboard_stats():
    """
    Get real-time dashboard statistics (event-scoped if event is active)
    """
    try:
        event_id = get_user_event_id()
        stats = {}

        # Patients registered
        stats['patients_registered_today'] = Patient.get_count_today(event_id=event_id)

        # Patients waiting in queues
        stats['patients_waiting'] = Queue.get_waiting_counts(event_id=event_id)

        # Prescriptions created
        stats['prescriptions_created_today'] = Prescription.get_count_today(event_id=event_id)

        # Prescriptions dispensed
        stats['prescriptions_dispensed_today'] = PharmacyQueue.get_count_today('Printed', event_id=event_id)

        # Ultrasounds completed
        stats['ultrasounds_completed_today'] = UltrasoundResult.get_count_today(event_id=event_id)

        # Pharmacy pending
        stats['pharmacy_pending'] = PharmacyQueue.get_count_today('Pending', event_id=event_id)

        # Patients by status
        if event_id:
            status_query = """
                SELECT current_status, COUNT(*) as count
                FROM patients
                WHERE event_id = %s
                GROUP BY current_status
            """
            status_results = execute_query(status_query, (event_id,))
        else:
            status_query = """
                SELECT current_status, COUNT(*) as count
                FROM patients
                WHERE DATE(created_at) = CURRENT_DATE
                GROUP BY current_status
            """
            status_results = execute_query(status_query)
        stats['patients_by_status'] = {row['current_status']: row['count'] for row in status_results} if status_results else {}

        # Prescriptions by doctor
        if event_id:
            doctor_query = """
                SELECT d.doctor_name, COUNT(p.prescription_id) as count
                FROM prescriptions p
                JOIN doctors d ON p.doctor_id = d.doctor_id
                WHERE p.event_id = %s
                GROUP BY d.doctor_name
                ORDER BY count DESC
            """
            doctor_results = execute_query(doctor_query, (event_id,))
        else:
            doctor_query = """
                SELECT d.doctor_name, COUNT(p.prescription_id) as count
                FROM prescriptions p
                JOIN doctors d ON p.doctor_id = d.doctor_id
                WHERE DATE(p.created_at) = CURRENT_DATE
                GROUP BY d.doctor_name
                ORDER BY count DESC
            """
            doctor_results = execute_query(doctor_query)
        stats['prescriptions_by_doctor'] = [
            {'doctor_name': row['doctor_name'], 'count': row['count']}
            for row in doctor_results
        ] if doctor_results else []

        # Include event info
        if event_id:
            event = get_active_event(event_id)
            stats['event_name'] = event['event_name'] if event else None
            stats['event_id'] = event_id

        return jsonify({
            'success': True,
            'stats': stats
        }), 200

    except Exception as e:
        logger.error(f"Error getting dashboard stats: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@dashboard_bp.route('/api/dashboard/report', methods=['GET'])
def generate_report():
    """
    Generate event report as CSV or JSON

    Query params:
        format: 'csv' or 'json' (default: json)
        event_id: Optional specific event ID
    """
    try:
        report_format = request.args.get('format', 'json')
        event_id = request.args.get('event_id', type=int) or get_user_event_id()

        report_data = {}

        # Event info
        if event_id:
            event_query = "SELECT * FROM event_configuration WHERE config_id = %s"
            event = execute_query(event_query, (event_id,), fetch_one=True)
        else:
            event_query = "SELECT * FROM event_configuration WHERE is_active = TRUE LIMIT 1"
            event = execute_query(event_query, fetch_one=True)
        report_data['event'] = dict(event) if event else {}

        # Patients
        patients = Patient.get_all_today(event_id=event_id)
        report_data['patients'] = [dict(p) for p in patients] if patients else []

        # Prescriptions
        if event_id:
            prescriptions_query = """
                SELECT p.prescription_id, p.created_at,
                       pat.first_name || ' ' || pat.last_name as patient_name,
                       pat.age, pat.gender, pat.national_id,
                       d.doctor_name, p.diagnosis,
                       (SELECT COUNT(*) FROM prescription_items WHERE prescription_id = p.prescription_id) as medicine_count
                FROM prescriptions p
                JOIN patients pat ON p.patient_id = pat.patient_id
                JOIN doctors d ON p.doctor_id = d.doctor_id
                WHERE p.event_id = %s
                ORDER BY p.created_at
            """
            prescriptions = execute_query(prescriptions_query, (event_id,))
        else:
            prescriptions_query = """
                SELECT p.prescription_id, p.created_at,
                       pat.first_name || ' ' || pat.last_name as patient_name,
                       pat.age, pat.gender, pat.national_id,
                       d.doctor_name, p.diagnosis,
                       (SELECT COUNT(*) FROM prescription_items WHERE prescription_id = p.prescription_id) as medicine_count
                FROM prescriptions p
                JOIN patients pat ON p.patient_id = pat.patient_id
                JOIN doctors d ON p.doctor_id = d.doctor_id
                WHERE DATE(p.created_at) = CURRENT_DATE
                ORDER BY p.created_at
            """
            prescriptions = execute_query(prescriptions_query)
        report_data['prescriptions'] = [dict(p) for p in prescriptions] if prescriptions else []

        # Ultrasounds
        if event_id:
            ultrasounds_query = """
                SELECT ur.result_id, ur.performed_at,
                       p.first_name || ' ' || p.last_name as patient_name,
                       p.age, p.gender, p.national_id,
                       r.room_number, ur.findings
                FROM ultrasound_results ur
                JOIN patients p ON ur.patient_id = p.patient_id
                LEFT JOIN ultrasound_rooms r ON ur.room_id = r.room_id
                WHERE ur.event_id = %s
                ORDER BY ur.performed_at
            """
            ultrasounds = execute_query(ultrasounds_query, (event_id,))
        else:
            ultrasounds_query = """
                SELECT ur.result_id, ur.performed_at,
                       p.first_name || ' ' || p.last_name as patient_name,
                       p.age, p.gender, p.national_id,
                       r.room_number, ur.findings
                FROM ultrasound_results ur
                JOIN patients p ON ur.patient_id = p.patient_id
                LEFT JOIN ultrasound_rooms r ON ur.room_id = r.room_id
                WHERE DATE(ur.performed_at) = CURRENT_DATE
                ORDER BY ur.performed_at
            """
            ultrasounds = execute_query(ultrasounds_query)
        report_data['ultrasounds'] = [dict(u) for u in ultrasounds] if ultrasounds else []

        # Statistics
        report_data['statistics'] = {
            'total_patients': len(report_data['patients']),
            'total_prescriptions': len(report_data['prescriptions']),
            'total_ultrasounds': len(report_data['ultrasounds']),
            'patients_completed': len([p for p in report_data['patients'] if p.get('current_status') == 'Completed'])
        }

        if report_format == 'csv':
            output = io.StringIO()
            writer = csv.writer(output)

            writer.writerow(['PATIENTS REPORT'])
            writer.writerow(['Patient ID', 'Name', 'Age', 'Gender', 'National ID', 'Status', 'Registered At'])
            for p in report_data['patients']:
                writer.writerow([
                    p.get('patient_id'),
                    f"{p.get('first_name')} {p.get('last_name')}",
                    p.get('age'),
                    p.get('gender'),
                    p.get('national_id'),
                    p.get('current_status'),
                    p.get('created_at')
                ])

            writer.writerow([])
            writer.writerow(['PRESCRIPTIONS REPORT'])
            writer.writerow(['Prescription ID', 'Patient Name', 'Doctor', 'Diagnosis', 'Medicines', 'Created At'])
            for p in report_data['prescriptions']:
                writer.writerow([
                    p.get('prescription_id'),
                    p.get('patient_name'),
                    p.get('doctor_name'),
                    p.get('diagnosis'),
                    p.get('medicine_count'),
                    p.get('created_at')
                ])

            response = make_response(output.getvalue())
            response.headers['Content-Type'] = 'text/csv'
            event_name = report_data['event'].get('event_name', 'event')
            response.headers['Content-Disposition'] = f'attachment; filename=report_{event_name}_{date.today()}.csv'
            return response

        else:
            return jsonify({
                'success': True,
                'report': report_data
            }), 200

    except Exception as e:
        logger.error(f"Error generating report: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@dashboard_bp.route('/api/config', methods=['GET'])
def get_config():
    """Get current event configuration"""
    try:
        event_id = get_user_event_id()

        if event_id:
            query = "SELECT * FROM event_configuration WHERE config_id = %s"
            config = execute_query(query, (event_id,), fetch_one=True)
        else:
            query = "SELECT * FROM event_configuration WHERE is_active = TRUE LIMIT 1"
            config = execute_query(query, fetch_one=True)

        if not config:
            return jsonify({'success': False, 'error': 'No active configuration found'}), 404

        return jsonify({
            'success': True,
            'config': dict(config)
        }), 200

    except Exception as e:
        logger.error(f"Error getting configuration: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@dashboard_bp.route('/api/config', methods=['PUT'])
def update_config():
    """Update event configuration"""
    try:
        data = request.get_json()
        event_id = get_user_event_id()

        update_fields = []
        params = []

        allowed_fields = ['event_name', 'event_date', 'location', 'age_threshold',
                         'num_ultrasound_rooms', 'num_doctors']

        for field in allowed_fields:
            if field in data:
                update_fields.append(f"{field} = %s")
                params.append(data[field])

        if not update_fields:
            return jsonify({'success': False, 'error': 'No valid fields to update'}), 400

        if event_id:
            query = f"""
                UPDATE event_configuration
                SET {', '.join(update_fields)}
                WHERE config_id = %s
                RETURNING *
            """
            params.append(event_id)
        else:
            query = f"""
                UPDATE event_configuration
                SET {', '.join(update_fields)}
                WHERE is_active = TRUE
                RETURNING *
            """

        config = execute_query(query, tuple(params), fetch_one=True)

        # Clear event cache
        from utils.event import clear_event_cache
        clear_event_cache()

        return jsonify({
            'success': True,
            'config': dict(config) if config else None,
            'message': 'Configuration updated successfully'
        }), 200

    except Exception as e:
        logger.error(f"Error updating configuration: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
