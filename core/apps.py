from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = 'core'

    def ready(self):
        # Every serializer shows stored files as short-lived signed
        # download links (core/files.py), never as raw media URLs.
        from django.db import models
        from rest_framework.serializers import ModelSerializer

        from core.files import ProtectedFileField, ProtectedImageField

        ModelSerializer.serializer_field_mapping[models.FileField] = ProtectedFileField
        ModelSerializer.serializer_field_mapping[models.ImageField] = ProtectedImageField
