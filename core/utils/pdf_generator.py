from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from io import BytesIO
from django.http import HttpResponse
from django.utils import timezone

def generate_payment_receipt_pdf(payment):
    """
    Generates a PDF receipt for a given payment and returns it as an HttpResponse.
    """
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

    # --- Header ---
    p.setFillColor(colors.HexColor("#112244")) # DTL Dark Blue
    p.rect(0, height - 100, width, 100, fill=True, stroke=False)
    
    p.setFillColor(colors.white)
    p.setFont("Helvetica-Bold", 24)
    p.drawString(50, height - 60, "AutoRecords Air")
    
    p.setFont("Helvetica", 12)
    p.drawString(50, height - 80, "Payment Receipt")
    
    # --- Receipt Details ---
    p.setFillColor(colors.black)
    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, height - 150, "Receipt Information")
    
    p.setFont("Helvetica", 11)
    p.drawString(50, height - 175, f"Receipt No: {payment.receipt_number or 'RCPT-' + payment.id.hex[:8].upper()}")
    p.drawString(50, height - 190, f"Date Generated: {timezone.now().strftime('%Y-%m-%d %H:%M')}")
    
    # --- Client Details ---
    p.setFont("Helvetica-Bold", 12)
    p.drawString(50, height - 230, "Billed To:")
    p.setFont("Helvetica", 11)
    p.drawString(50, height - 245, f"Client: {payment.invoice.client.display_name}")
    p.drawString(50, height - 260, f"Email: {payment.invoice.client.email or 'N/A'}")
    p.drawString(50, height - 275, f"Phone: {payment.invoice.client.phone_number or 'N/A'}")
    
    # --- Payment Details Table ---
    p.setFont("Helvetica-Bold", 12)
    p.drawString(50, height - 320, "Payment Details")
    
    # Table Headers
    p.setFillColor(colors.HexColor("#f4f6f9"))
    p.rect(50, height - 350, width - 100, 25, fill=True, stroke=False)
    p.setFillColor(colors.black)
    p.setFont("Helvetica-Bold", 11)
    p.drawString(60, height - 343, "Description")
    p.drawString(350, height - 343, "Method")
    p.drawRightString(width - 60, height - 343, "Amount")
    
    # Table Row
    p.setFont("Helvetica", 11)
    p.drawString(60, height - 375, f"Invoice: {payment.invoice.reference_number}")
    p.drawString(350, height - 375, payment.get_method_display() or payment.method)
    p.drawRightString(width - 60, height - 375, f"{payment.currency} {payment.amount:,.2f}")
    
    # Divider
    p.setStrokeColor(colors.lightgrey)
    p.line(50, height - 390, width - 50, height - 390)
    
    # Total
    p.setFont("Helvetica-Bold", 14)
    p.drawString(350, height - 420, "Total Paid:")
    p.drawRightString(width - 60, height - 420, f"{payment.currency} {payment.amount:,.2f}")
    
    # --- Footer ---
    p.setFont("Helvetica-Oblique", 9)
    p.setFillColor(colors.grey)
    p.drawCentredString(width / 2, 50, "Thank you for choosing AutoRecords Air. This is a computer-generated receipt.")
    
    p.showPage()
    p.save()
    
    buffer.seek(0)
    return HttpResponse(buffer, content_type='application/pdf')