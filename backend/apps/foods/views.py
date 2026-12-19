from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .permissions import IsPrivateFoodOwnerOrReadOnly
from .serializers import FoodItemSerializer, FoodItemVersionSerializer, create_food_tree
from .services import archive_private_food, build_ingredient_map, foods_for


class FoodItemViewSet(viewsets.ModelViewSet):
    serializer_class = FoodItemSerializer
    permission_classes = [IsAuthenticated, IsPrivateFoodOwnerOrReadOnly]
    filter_backends = []
    search_fields = [
        "name",
        "producer",
        "current_version__evidence_records__sources__title",
        "current_version__evidence_records__sources__publisher",
    ]
    ordering_fields = [
        "id",
        "name",
        "created_at",
        "updated_at",
        "relevance",
        "has_logged",
        "last_logged_on",
    ]
    ordering = ["name", "id"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return foods_for(
            self.request.user,
            self.request.query_params,
            retrieve=self.action == "retrieve",
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        try:
            requested_limit = int(request.query_params.get("limit", 0))
        except (TypeError, ValueError):
            requested_limit = 0
        try:
            requested_offset = max(int(request.query_params.get("offset", 0)), 0)
        except (TypeError, ValueError):
            requested_offset = 0
        if requested_limit > 0:
            requested_limit = min(requested_limit, 100)
            queryset = queryset[requested_offset : requested_offset + requested_limit]
        elif requested_offset > 0:
            queryset = queryset[requested_offset:]
        foods = list(queryset)
        ingredient_map = build_ingredient_map(
            food.current_version_id for food in foods if food.current_version_id
        )
        serializer = self.get_serializer(
            foods,
            many=True,
            context={"request": request, "ingredient_map": ingredient_map},
        )
        return Response(serializer.data)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        version_ids = (
            [instance.current_version_id] if instance.current_version_id else []
        )
        ingredient_map = build_ingredient_map(version_ids)
        serializer = self.get_serializer(
            instance,
            context={"request": request, "ingredient_map": ingredient_map},
        )
        return Response(serializer.data)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        instance, submitted = create_food_tree(
            request.data, self.get_serializer_context()
        )
        version_ids = {instance.current_version_id, submitted.pk}
        ingredient_map = build_ingredient_map(version_ids)
        output_serializer = self.get_serializer(
            instance,
            context={"request": request, "ingredient_map": ingredient_map},
        )
        data = output_serializer.data
        data["in_my_foods"] = (
            instance.owner_id == request.user.pk
            or submitted.created_by_id == request.user.pk
            or instance.versions.filter(created_by=request.user).exists()
        )
        if submitted.pk != instance.current_version_id:
            data["submitted_version"] = FoodItemVersionSerializer(
                submitted, context=output_serializer.context
            ).data
        headers = self.get_success_headers(data)
        return Response(
            data,
            status=status.HTTP_201_CREATED,
            headers=headers,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        instance = serializer.instance
        if getattr(instance, "_prefetched_objects_cache", None):
            instance._prefetched_objects_cache = {}
        version_ids = (
            [instance.current_version_id] if instance.current_version_id else []
        )
        ingredient_map = build_ingredient_map(version_ids)
        output_serializer = self.get_serializer(
            instance,
            context={"request": request, "ingredient_map": ingredient_map},
        )
        return Response(output_serializer.data)

    def perform_destroy(self, instance):
        archive_private_food(self.request.user, instance)
