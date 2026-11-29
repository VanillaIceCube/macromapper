from .models import Settings
from .serializers import SettingsSerializer


def get_settings(user):
    preferences = Settings.objects.filter(user=user).first() or Settings()
    return SettingsSerializer(preferences).data


def update_settings(user, data):
    serializer = SettingsSerializer(data=data, partial=True)
    serializer.is_valid(raise_exception=True)
    preferences, _ = Settings.objects.update_or_create(
        user=user, defaults=serializer.validated_data
    )
    return SettingsSerializer(preferences).data
