from django.conf import settings
from django.db import models


class RentalOrder(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        CONFIRMED = "confirmed", "Confirmed"
        FULFILLED = "fulfilled", "Fulfilled"
        VOID = "void", "Void"

    code = models.CharField(max_length=24, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orders")
    items = models.ManyToManyField("catalog.Product", through="RentalItem")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)


class RentalItem(models.Model):
    order = models.ForeignKey(RentalOrder, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    qty = models.PositiveSmallIntegerField(default=1)
    duration_days = models.PositiveSmallIntegerField(default=1)
    total = models.PositiveIntegerField(default=0)
