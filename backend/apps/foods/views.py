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

    def _serialize_food(self, food, submitted=None):
        version_ids = [food.current_version_id]
        if submitted is not None:
            version_ids.append(submitted.pk)
        context = self.get_serializer_context()
        context["ingredient_map"] = build_ingredient_map(version_ids)
        data = self.get_serializer(food, context=context).data
        # The submitted version may differ from the preferred catalog version.
        if submitted is not None and submitted.pk != food.current_version_id:
            data["submitted_version"] = FoodItemVersionSerializer(
                submitted, context=context
            ).data
        return data

    def retrieve(self, request, *args, **kwargs):
        return Response(self._serialize_food(self.get_object()))

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        instance, submitted = create_food_tree(
            request.data, self.get_serializer_context()
        )
        data = self._serialize_food(instance, submitted)
        data["in_my_foods"] = (
            instance.owner_id == request.user.pk
            or submitted.created_by_id == request.user.pk
            or instance.versions.filter(created_by=request.user).exists()
        )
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
        return Response(self._serialize_food(instance))

    def perform_destroy(self, instance):
        archive_private_food(self.request.user, instance)
