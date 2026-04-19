"""
QR Code Model
QR code generation and inventory management
"""

from models.database import execute_query
from PIL import Image
import qrcode
import io
import base64
import uuid
import logging

logger = logging.getLogger(__name__)


class QRCodeInventory:
    """Manage pre-generated QR codes for distribution"""

    @staticmethod
    def generate_bulk(quantity, user_id):
        """
        Generate N QR codes for distribution

        Args:
            quantity: Number of QR codes to generate
            user_id: User ID of admin generating codes

        Returns:
            List of generated QR code data strings
        """
        generated = []

        for i in range(quantity):
            # Generate unique QR code data (format: CMS-{12_char_uuid})
            qr_data = f"CMS-{uuid.uuid4().hex[:12].upper()}"

            query = """
                INSERT INTO qr_code_inventory (qr_code_data, status, generated_by)
                VALUES (%s, 'Available', %s)
                RETURNING qr_id
            """
            try:
                result = execute_query(query, (qr_data, user_id), fetch_one=True)
                if result:
                    generated.append(qr_data)
            except Exception as e:
                logger.error(f"Failed to generate QR code {i+1}/{quantity}: {e}")

        logger.info(f"Generated {len(generated)} QR codes")
        return generated

    @staticmethod
    def get_available(limit=100):
        """Get available QR codes"""
        query = """
            SELECT * FROM qr_code_inventory
            WHERE status = 'Available'
            ORDER BY generated_at DESC
            LIMIT %s
        """
        codes = execute_query(query, (limit,))
        return [dict(code) for code in codes] if codes else []

    @staticmethod
    def assign_to_patient(qr_code_data, patient_id):
        """Assign QR code to patient"""
        query = """
            UPDATE qr_code_inventory
            SET status = 'Assigned',
                assigned_to_patient_id = %s,
                assigned_at = CURRENT_TIMESTAMP
            WHERE qr_code_data = %s
        """
        execute_query(query, (patient_id, qr_code_data), fetch=False)
        logger.info(f"Assigned QR code {qr_code_data} to patient {patient_id}")

    @staticmethod
    def mark_as_used(qr_code_data):
        """Mark QR code as used"""
        query = "UPDATE qr_code_inventory SET status = 'Used' WHERE qr_code_data = %s"
        execute_query(query, (qr_code_data,), fetch=False)

    @staticmethod
    def get_statistics():
        """
        Get QR code inventory statistics

        Returns:
            Dict with counts by status (Available, Assigned, Used)
        """
        query = """
            SELECT status, COUNT(*) as count
            FROM qr_code_inventory
            GROUP BY status
        """
        results = execute_query(query)

        stats = {}
        if results:
            for row in results:
                stats[row['status']] = row['count']

        return stats


class QRCodeGenerator:
    """Generate QR code images"""

    @staticmethod
    def generate_image(data, size=200):
        """
        Generate QR code image

        Args:
            data: String data to encode in QR code
            size: Size of QR code in pixels

        Returns:
            Base64-encoded PNG image string (data:image/png;base64,...)
        """
        try:
            # Create QR code
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_H,
                box_size=10,
                border=4,
            )
            qr.add_data(data)
            qr.make(fit=True)

            # Generate image
            img = qr.make_image(fill_color="black", back_color="white")

            # Resize to requested size
            img = img.resize((size, size), Image.Resampling.LANCZOS)

            # Convert to base64
            buffer = io.BytesIO()
            img.save(buffer, format='PNG')
            buffer.seek(0)
            img_base64 = base64.b64encode(buffer.read()).decode('utf-8')

            return f"data:image/png;base64,{img_base64}"

        except Exception as e:
            logger.error(f"Failed to generate QR code image: {e}")
            return None

    @staticmethod
    def generate_pdf_sheet(qr_codes, codes_per_row=4):
        """
        Generate PDF with multiple QR codes in grid layout

        Args:
            qr_codes: List of QR code data strings
            codes_per_row: Number of QR codes per row

        Returns:
            PDF bytes
        """
        try:
            from reportlab.pdfgen import canvas
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.utils import ImageReader

            buffer = io.BytesIO()
            c = canvas.Canvas(buffer, pagesize=A4)
            width, height = A4

            qr_size = 120  # Size of each QR code
            margin = 40
            spacing = 20

            x_start = margin
            y_start = height - margin - qr_size

            x = x_start
            y = y_start
            count = 0

            for qr_data in qr_codes:
                # Generate QR code image
                qr = qrcode.QRCode(
                    version=1,
                    error_correction=qrcode.constants.ERROR_CORRECT_H,
                    box_size=10,
                    border=2
                )
                qr.add_data(qr_data)
                qr.make(fit=True)
                img = qr.make_image(fill_color="black", back_color="white")

                # Convert to ImageReader
                img_buffer = io.BytesIO()
                img.save(img_buffer, format='PNG')
                img_buffer.seek(0)
                img_reader = ImageReader(img_buffer)

                # Draw QR code
                c.drawImage(img_reader, x, y, width=qr_size, height=qr_size)

                # Draw QR code data below
                c.setFont("Helvetica", 8)
                text_x = x + qr_size / 2
                text_y = y - 15
                c.drawCentredString(text_x, text_y, qr_data)

                # Move to next position
                count += 1
                if count % codes_per_row == 0:
                    # Move to next row
                    x = x_start
                    y -= qr_size + spacing + 30

                    # New page if needed
                    if y < margin:
                        c.showPage()
                        y = y_start
                        x = x_start
                else:
                    # Move to next column
                    x += qr_size + spacing

            c.save()
            buffer.seek(0)
            return buffer.read()

        except Exception as e:
            logger.error(f"Failed to generate QR code PDF: {e}")
            return None
