from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services


class SettingsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(services.get_settings(request.user))

    def patch(self, request):
        return Response(services.update_settings(request.user, request.data))
