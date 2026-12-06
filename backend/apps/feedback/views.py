from django.conf import settings
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import PrivateFeedbackSerializer
from .services import (
    FeedbackThrottle,
    post_public_feedback,
    public_repository,
    save_private_feedback,
)


class FeedbackIntake(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [FeedbackThrottle]
    parser_classes = [JSONParser]

    def post(self, request):
        if not settings.FEEDBACK_ENABLED:
            raise NotFound()
        serializer = PrivateFeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        created = save_private_feedback(request.user, **serializer.validated_data)
        return Response(
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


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
