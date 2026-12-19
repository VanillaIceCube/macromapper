from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.estimates.provider import EstimationProviderError, get_estimation_provider
from apps.estimates.serializers import (
    MapYourMealAdjustmentSerializer,
    MapYourMealDraftSerializer,
    MealDraftUpdateSerializer,
    MealProposalOutcomeSerializer,
)
from apps.estimates.services import adjust_meal, save_draft

from .serializers import DayCompletionSerializer, MealEntrySerializer
from .services import (
    daily_totals,
    delete_meal,
    is_day_complete,
    meals_for,
    set_day_completion,
)

PROVIDER_UNAVAILABLE_DETAIL = (
    "The meal estimation service is temporarily unavailable. "
    "Try again without losing your meal."
)


class MealEntryViewSet(viewsets.ModelViewSet):
    serializer_class = MealEntrySerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

    def get_queryset(self):
        query = self.request.query_params
        if self.action == "destroy":
            query = query.copy()
            query.pop("expected_updated_at", None)
        return meals_for(self.request.user, query)

    def perform_create(self, serializer):
        serializer.save()

    def perform_destroy(self, instance):
        timestamps = self.request.query_params.getlist("expected_updated_at")
        if len(timestamps) != 1:
            raise ValidationError(
                {
                    "expected_updated_at": "Supply the timestamp of the entry you reviewed."
                }
            )
        expected = serializers.DateTimeField().run_validation(timestamps[0])
        delete_meal(self.request.user, instance, expected_updated_at=expected)

    @action(detail=False, methods=["get"], url_path="daily")
    def daily(self, request):
        requested_date = request.query_params.get("entry_date")
        if not requested_date:
            return Response(
                {"entry_date": "Supply a valid date in YYYY-MM-DD format."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        meals = list(self.get_queryset())
        return Response(
            {
                "entry_date": requested_date,
                "is_complete": is_day_complete(request.user, requested_date),
                "meal_entries": self.get_serializer(meals, many=True).data,
                "totals": daily_totals(meals),
            }
        )

    @action(
        detail=False,
        methods=["put"],
        url_path="daily/completion",
        serializer_class=DayCompletionSerializer,
    )
    def completion(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(set_day_completion(request.user, **serializer.validated_data))

    @action(detail=True, methods=["post"], url_path="adjustments")
    def adjustment(self, request, pk=None):
        meal = self.get_object()
        serializer = MapYourMealAdjustmentSerializer(
            data=request.data,
            context={"request": request, "meal": meal},
        )
        serializer.is_valid(raise_exception=True)
        try:
            with adjust_meal(
                request.user,
                serializer.validated_data,
                meal=meal,
                get_provider=get_estimation_provider,
            ) as outcome:
                response_data = MealProposalOutcomeSerializer(
                    outcome, context=self.get_serializer_context()
                ).data
        except EstimationProviderError:
            return Response(
                {"detail": PROVIDER_UNAVAILABLE_DETAIL},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except DjangoValidationError as error:
            raise ValidationError(error.messages) from error
        return Response(response_data)

    def _save_draft(self, request, meal=None):
        serializer_type = (
            MealDraftUpdateSerializer
            if meal is not None
            else MapYourMealDraftSerializer
        )
        serializer = serializer_type(
            data=request.data, context={"request": request, "meal": meal}
        )
        serializer.is_valid(raise_exception=True)
        try:
            saved_meal = save_draft(request.user, serializer.validated_data, meal)
        except DjangoValidationError as error:
            raise ValidationError(error.messages) from error
        return Response(
            MealEntrySerializer(saved_meal, context={"request": request}).data,
            status=status.HTTP_200_OK if meal is not None else status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["post"], url_path="drafts")
    def create_draft(self, request):
        return self._save_draft(request)

    @action(detail=True, methods=["put", "patch"], url_path="draft")
    def update_draft(self, request, pk=None):
        return self._save_draft(request, meal=self.get_object())
