from django.db import connection
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        db_ok = True
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1;")
        except Exception:
            db_ok = False

        return Response(
            {
                "status": "healthy" if db_ok else "degraded",
                "service": "nexus-intelligence-api",
                "database": "connected" if db_ok else "error",
            },
            status=200 if db_ok else 503,
        )
