from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        STAFF = "staff", "Staff"
        MEMBER = "member", "Member"

    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=24, blank=True)
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.MEMBER)

    REQUIRED_FIELDS = ["email"]

    def __str__(self):
        return f"{self.username} <{self.email}>"
