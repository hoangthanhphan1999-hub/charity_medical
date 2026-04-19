"""
Queue management model and database operations
Updated for multi-event support: all queries filter by event_id instead of DATE(created_at)
"""
from models.database import execute_query
import logging

logger = logging.getLogger(__name__)


class Queue:
    """Queue model class for managing patient queues"""

    @staticmethod
    def get_next_queue_number(queue_type, event_id=None):
        """Get the next queue number for a queue type within an event"""
        if event_id:
            query = """
                SELECT COALESCE(MAX(queue_number), 0) + 1 as next_number
                FROM patient_queue
                WHERE queue_type = %s AND event_id = %s
            """
            result = execute_query(query, (queue_type, event_id), fetch_one=True)
        else:
            # Fallback: date-based (backward compatibility)
            query = """
                SELECT COALESCE(MAX(queue_number), 0) + 1 as next_number
                FROM patient_queue
                WHERE queue_type = %s
                AND DATE(created_at) = CURRENT_DATE
            """
            result = execute_query(query, (queue_type,), fetch_one=True)
        return result['next_number'] if result else 1

    @staticmethod
    def assign_to_queue(patient_id, queue_type, assigned_doctor_id=None,
                        assigned_room_id=None, assigned_table_id=None, event_id=None):
        """
        Assign patient to a queue (Doctor or Ultrasound)

        Args:
            patient_id: Patient ID
            queue_type: 'Doctor' or 'Ultrasound'
            assigned_doctor_id: Optional doctor ID for doctor queue
            assigned_room_id: Optional room ID for ultrasound queue
            assigned_table_id: Optional table ID for doctor queue
            event_id: Event ID (required for multi-event)

        Returns:
            Queue ID if successful
        """
        try:
            queue_number = Queue.get_next_queue_number(queue_type, event_id)

            query = """
                INSERT INTO patient_queue (patient_id, queue_type, queue_number,
                                          assigned_doctor_id, assigned_room_id,
                                          assigned_table_id, event_id, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'Waiting')
                RETURNING queue_id
            """
            params = (patient_id, queue_type, queue_number,
                      assigned_doctor_id, assigned_room_id, assigned_table_id, event_id)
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
    def auto_assign_doctor(event_id=None):
        """
        Automatically assign a doctor with the least number of waiting patients.
        If event_id provided, only considers doctors assigned to that event.
        Returns doctor_id.
        """
        if event_id:
            query = """
                SELECT ed.doctor_id, COUNT(pq.queue_id) as queue_count
                FROM event_doctors ed
                LEFT JOIN patient_queue pq ON ed.doctor_id = pq.assigned_doctor_id
                    AND pq.queue_type = 'Doctor'
                    AND pq.status = 'Waiting'
                    AND pq.event_id = %s
                WHERE ed.event_id = %s AND ed.is_active = TRUE
                GROUP BY ed.doctor_id
                ORDER BY queue_count ASC, ed.doctor_id ASC
                LIMIT 1
            """
            result = execute_query(query, (event_id, event_id), fetch_one=True)
        else:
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
    def auto_assign_ultrasound_room(event_id=None):
        """
        Automatically assign an ultrasound room with the least number of waiting patients.
        If event_id provided, only considers rooms assigned to that event.
        Returns room_id.
        """
        if event_id:
            query = """
                SELECT er.room_id, COUNT(pq.queue_id) as queue_count
                FROM event_ultrasound_rooms er
                LEFT JOIN patient_queue pq ON er.room_id = pq.assigned_room_id
                    AND pq.queue_type = 'Ultrasound'
                    AND pq.status = 'Waiting'
                    AND pq.event_id = %s
                WHERE er.event_id = %s AND er.is_active = TRUE
                GROUP BY er.room_id
                ORDER BY queue_count ASC, er.room_id ASC
                LIMIT 1
            """
            result = execute_query(query, (event_id, event_id), fetch_one=True)
        else:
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
    def auto_assign_doctor_table(event_id=None):
        """
        Automatically assign a doctor table with the least number of waiting patients.
        If event_id provided, only considers tables assigned to that event.
        Returns (table_id, doctor_id) tuple.
        """
        if event_id:
            query = """
                SELECT et.table_id, et.assigned_doctor_id, COUNT(pq.queue_id) as queue_count
                FROM event_doctor_tables et
                LEFT JOIN patient_queue pq ON et.table_id = pq.assigned_table_id
                    AND pq.queue_type = 'Doctor'
                    AND pq.status = 'Waiting'
                    AND pq.event_id = %s
                WHERE et.event_id = %s AND et.is_active = TRUE
                GROUP BY et.table_id, et.assigned_doctor_id
                ORDER BY queue_count ASC, et.table_id ASC
                LIMIT 1
            """
            result = execute_query(query, (event_id, event_id), fetch_one=True)
        else:
            query = """
                SELECT t.table_id, t.assigned_doctor_id, COUNT(pq.queue_id) as queue_count
                FROM doctor_tables t
                LEFT JOIN patient_queue pq ON t.table_id = pq.assigned_table_id
                    AND pq.queue_type = 'Doctor'
                    AND pq.status = 'Waiting'
                    AND DATE(pq.created_at) = CURRENT_DATE
                WHERE t.is_active = TRUE
                GROUP BY t.table_id, t.assigned_doctor_id
                ORDER BY queue_count ASC, t.table_id ASC
                LIMIT 1
            """
            result = execute_query(query, fetch_one=True)
        if result:
            return result['table_id'], result['assigned_doctor_id']
        return None, None

    @staticmethod
    def get_doctor_tables(event_id=None):
        """Get all active doctor tables, optionally filtered by event"""
        if event_id:
            query = """
                SELECT t.*, d.doctor_name, et.assigned_doctor_id as event_doctor_id
                FROM event_doctor_tables et
                JOIN doctor_tables t ON et.table_id = t.table_id
                LEFT JOIN doctors d ON et.assigned_doctor_id = d.doctor_id
                WHERE et.event_id = %s AND et.is_active = TRUE
                ORDER BY t.table_number
            """
            return execute_query(query, (event_id,))
        else:
            query = """
                SELECT t.*, d.doctor_name
                FROM doctor_tables t
                LEFT JOIN doctors d ON t.assigned_doctor_id = d.doctor_id
                WHERE t.is_active = TRUE
                ORDER BY t.table_number
            """
            return execute_query(query)

    @staticmethod
    def route_patient_by_age(patient_id, age, event_id=None):
        """
        Route patient based on age threshold.
        Patients >= age_threshold go to ultrasound first, others go directly to doctor table.

        Args:
            patient_id: Patient ID
            age: Patient's age
            event_id: Event ID for multi-event support

        Returns:
            Queue ID
        """
        # Get age threshold from event config or fallback to Config
        age_threshold = None
        if event_id:
            from utils.event import get_active_event
            event = get_active_event(event_id)
            if event:
                age_threshold = event.get('age_threshold')

        if age_threshold is None:
            from config import Config
            age_threshold = Config.AGE_THRESHOLD

        if age >= age_threshold:
            # Senior patient: assign to ultrasound
            room_id = Queue.auto_assign_ultrasound_room(event_id)
            return Queue.assign_to_queue(patient_id, 'Ultrasound',
                                         assigned_room_id=room_id, event_id=event_id)
        else:
            # Young patient: assign to doctor table
            table_id, doctor_id = Queue.auto_assign_doctor_table(event_id)
            return Queue.assign_to_queue(patient_id, 'Doctor',
                                         assigned_doctor_id=doctor_id,
                                         assigned_table_id=table_id,
                                         event_id=event_id)

    @staticmethod
    def get_doctor_queue(doctor_id=None, table_id=None, event_id=None):
        """
        Get doctor queue.
        If event_id provided, filters by event instead of date.
        If table_id is provided, get queue for that table.
        If doctor_id is provided, get queue for that doctor.
        Otherwise, get all doctor queues.
        """
        # Build the event/date filter
        if event_id:
            event_filter = "AND pq.event_id = %s"
            event_param = (event_id,)
        else:
            event_filter = "AND DATE(pq.created_at) = CURRENT_DATE"
            event_param = ()

        if table_id:
            query = f"""
                SELECT pq.*, p.first_name, p.last_name, p.age, p.gender,
                       p.national_id, p.qr_code_data, d.doctor_name,
                       t.table_number, t.table_name,
                       ec.event_name
                FROM patient_queue pq
                JOIN patients p ON pq.patient_id = p.patient_id
                LEFT JOIN doctors d ON pq.assigned_doctor_id = d.doctor_id
                LEFT JOIN doctor_tables t ON pq.assigned_table_id = t.table_id
                LEFT JOIN event_configuration ec ON pq.event_id = ec.config_id
                WHERE pq.queue_type = 'Doctor'
                AND pq.assigned_table_id = %s
                {event_filter}
                ORDER BY pq.status ASC, pq.queue_number ASC
            """
            return execute_query(query, (table_id,) + event_param)
        elif doctor_id:
            query = f"""
                SELECT pq.*, p.first_name, p.last_name, p.age, p.gender,
                       p.national_id, p.qr_code_data, d.doctor_name,
                       t.table_number, t.table_name,
                       ec.event_name
                FROM patient_queue pq
                JOIN patients p ON pq.patient_id = p.patient_id
                JOIN doctors d ON pq.assigned_doctor_id = d.doctor_id
                LEFT JOIN doctor_tables t ON pq.assigned_table_id = t.table_id
                LEFT JOIN event_configuration ec ON pq.event_id = ec.config_id
                WHERE pq.queue_type = 'Doctor'
                AND pq.assigned_doctor_id = %s
                {event_filter}
                ORDER BY pq.status ASC, pq.queue_number ASC
            """
            return execute_query(query, (doctor_id,) + event_param)
        else:
            query = f"""
                SELECT pq.*, p.first_name, p.last_name, p.age, p.gender,
                       p.national_id, p.qr_code_data, d.doctor_name,
                       t.table_number, t.table_name,
                       ec.event_name
                FROM patient_queue pq
                JOIN patients p ON pq.patient_id = p.patient_id
                LEFT JOIN doctors d ON pq.assigned_doctor_id = d.doctor_id
                LEFT JOIN doctor_tables t ON pq.assigned_table_id = t.table_id
                LEFT JOIN event_configuration ec ON pq.event_id = ec.config_id
                WHERE pq.queue_type = 'Doctor'
                {event_filter}
                ORDER BY pq.status ASC, pq.queue_number ASC
            """
            return execute_query(query, event_param)

    @staticmethod
    def get_ultrasound_queue(room_id=None, event_id=None):
        """
        Get ultrasound queue.
        If event_id provided, filters by event instead of date.
        """
        if event_id:
            event_filter = "AND pq.event_id = %s"
            event_param = (event_id,)
        else:
            event_filter = "AND DATE(pq.created_at) = CURRENT_DATE"
            event_param = ()

        if room_id:
            query = f"""
                SELECT pq.*, p.first_name, p.last_name, p.age, p.gender,
                       p.national_id, p.qr_code_data, r.room_number
                FROM patient_queue pq
                JOIN patients p ON pq.patient_id = p.patient_id
                JOIN ultrasound_rooms r ON pq.assigned_room_id = r.room_id
                WHERE pq.queue_type = 'Ultrasound'
                AND pq.assigned_room_id = %s
                {event_filter}
                ORDER BY pq.status ASC, pq.queue_number ASC
            """
            return execute_query(query, (room_id,) + event_param)
        else:
            query = f"""
                SELECT pq.*, p.first_name, p.last_name, p.age, p.gender,
                       p.national_id, p.qr_code_data, r.room_number
                FROM patient_queue pq
                JOIN patients p ON pq.patient_id = p.patient_id
                LEFT JOIN ultrasound_rooms r ON pq.assigned_room_id = r.room_id
                WHERE pq.queue_type = 'Ultrasound'
                {event_filter}
                ORDER BY pq.status ASC, pq.queue_number ASC
            """
            return execute_query(query, event_param)

    @staticmethod
    def update_status(queue_id, new_status, event_id=None):
        """Update queue status (Waiting, In Progress, Completed)"""
        query = "UPDATE patient_queue SET status = %s, updated_at = CURRENT_TIMESTAMP WHERE queue_id = %s"
        execute_query(query, (new_status, queue_id), fetch=False)

        # Update patient status based on queue status
        queue_info_query = "SELECT patient_id, queue_type, event_id FROM patient_queue WHERE queue_id = %s"
        queue_info = execute_query(queue_info_query, (queue_id,), fetch_one=True)

        if queue_info:
            from models.patient import Patient
            patient_id = queue_info['patient_id']
            queue_type = queue_info['queue_type']
            q_event_id = queue_info.get('event_id') or event_id

            if new_status == 'In Progress':
                if queue_type == 'Doctor':
                    Patient.update_status(patient_id, 'With Doctor')
                elif queue_type == 'Ultrasound':
                    Patient.update_status(patient_id, 'In Ultrasound')
                else:
                    Patient.update_status(patient_id, 'Blood Test In Progress')
            elif new_status == 'Completed':
                if queue_type == 'Ultrasound':
                    # After ultrasound, route patient to a doctor table.
                    # If no specific table is available, still add to the general
                    # doctor queue so the patient is never silently dropped.
                    try:
                        table_id, doctor_id = Queue.auto_assign_doctor_table(q_event_id)
                        new_queue_id = Queue.assign_to_queue(
                            patient_id, 'Doctor',
                            assigned_doctor_id=doctor_id,
                            assigned_table_id=table_id,
                            event_id=q_event_id
                        )
                        if table_id:
                            logger.info(
                                f"Patient {patient_id} routed to doctor after ultrasound "
                                f"(table={table_id}, doctor={doctor_id}, new_queue={new_queue_id})"
                            )
                        else:
                            logger.warning(
                                f"Patient {patient_id} added to unassigned doctor queue after "
                                f"ultrasound — no table available in event {q_event_id}"
                            )
                    except Exception as e:
                        logger.error(
                            f"Failed to route patient {patient_id} to doctor after ultrasound: {e}",
                            exc_info=True
                        )
                        # Last-resort fallback: insert directly without any assignment
                        try:
                            fallback_number = Queue.get_next_queue_number('Doctor', q_event_id)
                            execute_query(
                                """INSERT INTO patient_queue
                                       (patient_id, queue_type, queue_number, status, event_id)
                                   VALUES (%s, 'Doctor', %s, 'Waiting', %s)""",
                                (patient_id, fallback_number, q_event_id),
                                fetch=False
                            )
                            Patient.update_status(patient_id, 'In Doctor Queue')
                            logger.warning(
                                f"FALLBACK: Patient {patient_id} placed in unassigned doctor "
                                f"queue after ultrasound routing error."
                            )
                        except Exception as e2:
                            logger.error(
                                f"CRITICAL: Patient {patient_id} is stuck after ultrasound — "
                                f"could not add to doctor queue: {e2}",
                                exc_info=True
                            )

    @staticmethod
    def get_waiting_counts(event_id=None):
        """Get counts of waiting patients by queue type"""
        if event_id:
            query = """
                SELECT queue_type, COUNT(*) as count
                FROM patient_queue
                WHERE status = 'Waiting' AND event_id = %s
                GROUP BY queue_type
            """
            results = execute_query(query, (event_id,))
        else:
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
