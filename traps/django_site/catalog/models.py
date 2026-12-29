from django.db import models


class Product(models.Model):
    sku = models.CharField(max_length=16, unique=True)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=40)
    price_per_day = models.PositiveIntegerField()
    stock = models.PositiveSmallIntegerField(default=0)
    condition = models.CharField(max_length=24, default="good")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.sku} - {self.name}"
