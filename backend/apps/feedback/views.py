from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .services import post_public_feedback, public_repository


class PublicFeedbackConfiguration(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"repository": public_repository()})


class PublicFeedbackIntake(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]
    throttle_classes = []  # The shared submission service enforces the per-user limit.

    def post(self, request):
        issue, created = post_public_feedback(
            request.user,
            request.data,
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(issue, status=201 if created else 200)
