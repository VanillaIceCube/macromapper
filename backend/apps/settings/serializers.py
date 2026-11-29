from rest_framework import serializers


class SettingsSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, dict):
            unknown = data.keys() - self.fields.keys()
            if unknown:
                raise serializers.ValidationError(
                    {key: "Unknown setting." for key in sorted(unknown)}
                )
        return super().to_internal_value(data)
