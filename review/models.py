import hashlib
import json

from django.conf import settings
from django.db import models
from django.db.models import Q


class Folder(models.Model):
    slug = models.SlugField(primary_key=True)
    name = models.CharField(max_length=80)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    position = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["position"]

    def __str__(self):
        return self.name


class Topic(models.Model):
    code = models.CharField(max_length=30, primary_key=True)
    folder = models.ForeignKey(Folder, on_delete=models.PROTECT, related_name="topics")
    name = models.CharField(max_length=200)
    edition = models.CharField(max_length=80)
    source = models.URLField()
    page = models.PositiveSmallIntegerField()
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Mode(models.TextChoices):
    CARDS = "flashcards", "Flashcards"
    QUESTIONS = "questions", "Practice Questions"


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class Item(models.Model):
    mode = models.CharField(max_length=12, choices=Mode)
    topic = models.ForeignKey(Topic, on_delete=models.PROTECT)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    content = models.JSONField()
    signature = models.CharField(max_length=64)
    archived = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["signature"], condition=Q(archived=False), name="unique_active_item")
        ]

    @staticmethod
    def make_signature(mode, topic, content):
        return fingerprint([mode, topic, content])

    def snapshot(self):
        return {
            **self.content,
            "topic_code": self.topic_id,
            "topic_name": self.topic.name,
            "signature": self.signature,
        }


class StudySession(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    mode = models.CharField(max_length=12, choices=Mode)
    folder = models.ForeignKey(Folder, on_delete=models.PROTECT)
    position = models.PositiveIntegerField(default=0)
    submitted = models.DateTimeField(null=True, blank=True)


class StudyEntry(models.Model):
    session = models.ForeignKey(StudySession, on_delete=models.CASCADE, related_name="entries")
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    position = models.PositiveIntegerField()
    snapshot = models.JSONField()
    answer = models.CharField(max_length=1, blank=True)
    result = models.BooleanField(null=True)
    rated_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["session", "position"], name="unique_study_position"),
            models.UniqueConstraint(fields=["session", "item"], name="unique_study_item"),
        ]


class ImportPreview(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    folder = models.ForeignKey(Folder, on_delete=models.PROTECT)
    mode = models.CharField(max_length=12, choices=Mode)
    rows = models.JSONField()
    created = models.DateTimeField(auto_now_add=True)
