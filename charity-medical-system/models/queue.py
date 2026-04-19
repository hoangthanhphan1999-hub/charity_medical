"""
Queue management model and database operations
"""
from models.database import execute_query
from config import Config
import logging

logger = logging.getLogger(__name__)


class Queue:
    """Queue model class for managing patient queues"""

    @staticmethod
    def get_next_queue_number(queue_type):
        """Get the next queue number for a queue type"""
        query = """
            SELECT COALESCE(MAX(queue_number), 0) + 1 as next_number
            FROM patient_queue
            WHERE queue_type = %s
            AND DATE(created_at) = CURRENT_DATE
        """
        result = execute_query(query, (queue_type,), fetch_one=True)
        return result['next_number'] if result else 1

    @staticmethod
    def assign_to_queue(patient_id, queue_type, assigned_doctor_id=None, assigned_room_id=None):
        """
        Assign patient to a queue (Doctor or Ultrasound)

        Args:
            patient_id: Patient ID
            queue_type: 'Doctor' or 'Ultrasound'
            assigned_doctor_id: Optional doctor ID for doctor queue
            assigned_room_id: Optional room ID for ultrasound queue

        Returns:
            Queue ID if successful
        """
        try:
            queue_number = Queue.get_next_queue_number(queue_type)

            query = """
                INSERT INTO patient_queue (patient_id, queue_type, queue_number,
                                          assigned_doctor_id, assigned_room_id, status)
                VALUES (%s, %s, %s, %s, %s, 'Waiting')
                RETURNING queue_id
            """
            params = (patient_id, queue_type, queue_number, assigned_doctor_id, assigned_room_id)
            result = execute_query(query, params, fetch_one=True)

            # Update patient status
            if queue_type == 'Doctor':
                new_status = 'In Doctor Queue'
            else:
                new_status = 'In Ultrasound Queue'

            from models.patient import Patient
            Patient.update_status(patient_id, new_status)

            return result['queue_id'] if result else None

        except Exception as e:
            logger.error(f"Error assigning to queue: {e}")
            raise

    @staticmethod
    def auto_assign_doctor():
        """
        Automatically assign a doctor with the least number of waiting patients.
        Returns doctor_id.
        """
        query = """
            SELECT d.doctor_id, COUNT(pq.queue_id) as queue_count
            FROM doctors d
            LEFT JOIN patient_queue pq ON d.doctor_id = pq.assigned_doctor_id
                AND pq.queue_type = 'Doctor'
                AND pq.status = 'Waiting'
                AND DATE(pq.created_at) = CURRENT_DATE
            WHERE d.is_active = TRUE
            GROUP BY d.doctor_id
            ORDER BY queue_count ASC, d.doctor_id ASC
            LIMIT 1
        """
        result = execute_query(query, fetch_one=True)
        return result['doctor_id'] if result else None

    @staticmethod
    def auto_assign_ultrasound_room():
        """
        Automatically assign an ultrasound room with the least number of waiting patients.
        Returns room_id.
        """
        query = """
            SELECT r.room_id, COUNT(pq.queue_id) as queue_count
            FROM ultrasound_rooms r
            LEFT JOIN patient_queue pq ON r.room_id = pq.assigned_room_id
                AND pq.queue_type = 'Ultrasound'
                AND pq.status = 'Waiting'
                AND DATE(pq.created_at) = CURRENT_DATE
            WHERE r.is_active = TRUE
            GROUP BY r.room_id
            ORDER BY queue_count ASC, r.room_id ASC
            LIMIT 1
        """
        result = execute_query(query, fetch_one=True)
        return result['room_id'] if result else None

    @staticmethod
    def route_patient_by_age(patient_id, age):
        """
        Route patient based on age threshold.
        Patients >= age_threshold go to ultrasound first, others go directly to doctor.

        Args:
            patient_id: Patient ID
            age: Patient's age

        Returns:
            Queue ID
        """
        age_threshold = Config.AGE_THRESHOLD

        if age >= age_threshold:
            # Senior patient: assign to ultrasound
            room_id = Queue.auto_assign_ultrasound_room()
            return Queue.assign_to_queue(patient_id, 'Ultrasound', assigned_room_id=room_id)
        else:
            # Young patient: assign to doctor
            doctor_id = Queue.auto_assign_doctor()
            return Queue.assign_to_queue(patient_id, 'Doctor', assigned_doctor_id=doctor_id)

    @staticmethod
    def get_doctor_queue(doctor_id=None):
        """
        Get doctor queue.
        If doctor_id is provided, get queue for that doctor.
        Otherwise, get all doctor queues.
        """
        if doctor_id:
            query = """
                SELECT pq.*, p.first_name, p.last_name, p.age, p.gender,
                       p.national_id, p.qr_code_data, d.doctor_name
                FROM patient_queue pq
                JOIN patients p ON pq.patient_id = p.patient_id
                JOIN doctors d ON pq.assigned_doctor_id = d.doctor_id
                WHERE pq.queue_type = 'Doctor'
                AND pq.assigned_doctor_id = %s
                AND DATE(pq.created_at) = CURRENT_DATE
                ORDER BY pq.status ASC, pq.queue_number ASC
            """
            return execute_query(query, (doctor_id,))
        else:
            query = """
                SELECT pq.*, p.first_name, p.last_name, p.age, p.gender,
                       p.national_id, p.qr_code_data, d.doctor_name
                FROM patient_queue pq
                JOIN patients p ON pq.patient_id = p.patient_id
                LEFT JOIN doctors d ON pq.assigned_doctor_id = d.doctor_id
                WHERE pq.queue_type = 'Doctor'
                AND DATE(pq.created_at) = CURRENT_DATE
                ORDER BY pq.status ASC, pq.queue_number ASC
            """
            return execute_query(query)

    @staticmethod
    def get_ultrasound_queue(room_id=None):
        """
        Get ultrasound queue.
        If room_id is provided, get queue for that room.
        Otherwise, get all ultrasound queues.
        """
        if room_id:
            query = """
                SELECT pq.*, p.first_name, p.last_name, p.age, p.gender,
                       p.national_id, p.qr_code_data, r.room_number
                FROM patient_queue pq
                JOIN patients p ON pq.patient_id = p.patient_id
                JOIN ultrasound_rooms r ON pq.assigned_room_id = r.room_id
                WHERE pq.queue_type = 'Ultrasound'
                AND pq.assigned_room_id = %s
                AND DATE(pq.created_at) = CURRENT_DATE
                ORDER BY pq.status ASC, pq.queue_number ASC
            """
            return execute_query(query, (room_id,))
        else:
            query = """
                SELECT pq.*, p.first_name, p.last_name, p.age, p.gender,
                       p.national_id, p.qr_code_data, r.room_number
                FROM patient_queue pq
                JOIN patients p ON pq.patient_id = p.patient_id
                LEFT JOIN ultrasound_rooms r ON pq.assigned_room_id = r.room_id
                WHERE pq.queue_type = 'Ultrasound'
                AND DATE(pq.created_at) = CURRENT_DATE
                ORDER BY pq.status ASC, pq.queue_number ASC
            """
            return execute_query(query)

    @staticmethod
    def update_status(queue_id, new_status):
        """Update queue status (Waiting, In Progress, Completed)"""
        query = "UPDATE patient_queue SET status = %s WHERE queue_id = %s"
        execute_query(query, (new_status, queue_id), fetch=False)

        # Update patient status based on queue status
        queue_info_query = "SELECT patient_id, queue_type FROM patient_queue WHERE queue_id = %s"
        queue_info = execute_query(queue_info_query, (queue_id,), fetch_one=True)

        if queue_info:
            from models.patient import Patient
            patient_id = queue_info['patient_id']
            queue_type = queue_info['queue_type']

            if new_status == 'In Progress':
                if queue_type == 'Doctor':
                    Patient.update_status(patient_id, 'With Doctor')
                else:
                    Patient.update_status(patient_id, 'In Ultrasound')
            elif new_status == 'Completed':
                if queue_type == 'Ultrasound':
                    # After ultrasound, assign to doctor
                    doctor_id = Queue.auto_assign_doctor()
                    Queue.assign_to_queue(patient_id, 'Doctor', assigned_doctor_id=doctor_id)

    @staticmethod
    def get_waiting_counts():
        """Get counts of waiting patients by queue type"""
        query = """
            SELECT queue_type, COUNT(*) as count
            FROM patient_queue
            WHERE status = 'Waiting'
            AND DATE(created_at) = CURRENT_DATE
            GROUP BY queue_type
        """
        results = execute_query(query)
        counts = {'Doctor': 0, 'Ultrasound': 0}
        for row in results or []:
            counts[row['queue_type']] = row['count']
        return counts
