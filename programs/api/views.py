from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from django.utils import timezone
from django.shortcuts import get_object_or_404

# Import your Program model
from ..models import Program

# ---------------------------------------------------------
# 1. CLEARANCE WORKFLOW VIEW (The new logic we discussed)
# ---------------------------------------------------------
class ApproveProgramView(APIView):
    """
    Handles the 3-step clearance process:
    1. Confirm Payment (Finance)
    2. Director Approval (Programs Director)
    3. Final Clearance (Station Manager/Director)
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, program_id):
        program = get_object_or_404(Program, id=program_id)
        action = request.data.get("action")
        user = request.user

        if action == "confirm_payment":
            program.payment_confirmed = True
            program.status = "pending_director"
            message = "Payment confirmed. Awaiting Director approval."
        
        elif action == "director_approve":
            if not program.payment_confirmed:
                return Response(
                    {"error": "Cannot approve. Payment has not been confirmed yet."}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            program.director_approved = True
            program.status = "pending_clearance"
            program.approved_by = user
            program.approved_at = timezone.now()
            message = "Director approved. Awaiting final clearance."
        
        elif action == "clear":
            # Final check to ensure the rules are met!
            if program.payment_confirmed and program.director_approved:
                program.is_cleared = True
                program.status = "cleared"
                message = "Program is fully cleared to air!"
            else:
                return Response(
                    {"error": "Cannot clear. Missing payment or director approval."}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
        else:
            return Response(
                {"error": "Invalid action. Use 'confirm_payment', 'director_approve', or 'clear'."}, 
                status=status.HTTP_400_BAD_REQUEST
            )
                
        program.save()
        return Response({
            "message": message, 
            "status": program.status,
            "payment_confirmed": program.payment_confirmed,
            "director_approved": program.director_approved,
            "is_cleared": program.is_cleared
        }, status=status.HTTP_200_OK)


# ---------------------------------------------------------
# 2. BASIC PROGRAM VIEWS (So the frontend can load the page)
# ---------------------------------------------------------
class ProgramListView(APIView):
    """Returns a list of all programs (for the Programs List Page)."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        programs = Program.objects.all().order_by('-start_time')
        # Note: In a production app, you should use a Serializer here
        # e.g., return Response(ProgramSerializer(programs, many=True).data)
        data = [{
            "id": str(p.id),
            "title": p.title,
            "status": p.status,
            "start_time": p.start_time,
            "end_time": p.end_time,
        } for p in programs]
        return Response(data)

class ProgramDetailView(APIView):
    """Returns detailed info for a single program (for the Program Detail Page)."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, program_id):
        program = get_object_or_404(Program, id=program_id)
        
        # We manually format this to JSON since we haven't set up Serializers yet
        data = {
            "id": str(program.id),
            "title": program.title,
            "description": program.description,
            "status": program.status,
            "payment_confirmed": program.payment_confirmed,
            "director_approved": program.director_approved,
            "is_cleared": program.is_cleared,
            "start_time": program.start_time,
            "end_time": program.end_time,
            "client_name": program.client.display_name if program.client else None,
            "presenter_name": program.presenter.username if program.presenter else None,
        }
        return Response(data)