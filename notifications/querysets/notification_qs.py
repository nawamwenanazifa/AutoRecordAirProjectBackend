"""notifications/querysets/notification_qs.py — query helpers."""
from django.db.models import QuerySet


class NotificationQuerySet(QuerySet):

    def for_recipient(self, user_id):
        return self.filter(recipient_id=user_id)

    def unread(self):
        return self.filter(is_read=False)

    def read(self):
        return self.filter(is_read=True)

    def of_category(self, category):
        return self.filter(category=category)

    def for_entity(self, entity, entity_id):
        return self.filter(entity=entity, entity_id=str(entity_id))