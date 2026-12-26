"""Custom Django model fields dengan enkripsi transparan AES-256-GCM."""

from django import forms
from django.core import validators
from django.db import models

from config.crypto import decrypt_value, encrypt_value


class EncryptedTextField(models.TextField):
    """TextField yang otomatis mengenkripsi data non-kosong saat ditulis ke DB."""

    def _crypto_context(self) -> str:
        if getattr(self, "model", None) is not None and self.name:
            return f"{self.model._meta.label_lower}.{self.name}"
        return f"unbound.{self.name or 'field'}"

    def from_db_value(self, value, expression, connection):
        if value is None or value == "":
            return value
        return decrypt_value(value, context=self._crypto_context())

    def to_python(self, value):
        if value is None or value == "":
            return value
        return super().to_python(value)

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None or value == "":
            return value
        return encrypt_value(str(value), context=self._crypto_context())


class EncryptedCharField(EncryptedTextField):
    """Field string satu baris (form CharField/TextInput) yang disimpan sebagai TEXT terenkripsi."""

    def __init__(self, *args, plaintext_max_length=None, **kwargs):
        self.plaintext_max_length = plaintext_max_length
        super().__init__(*args, **kwargs)
        if self.plaintext_max_length is not None and not any(
            isinstance(v, validators.MaxLengthValidator) for v in self.validators
        ):
            self.validators.append(validators.MaxLengthValidator(self.plaintext_max_length))

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        if self.plaintext_max_length is not None:
            kwargs["plaintext_max_length"] = self.plaintext_max_length
        return name, path, args, kwargs

    def formfield(self, **kwargs):
        defaults = {
            "form_class": forms.CharField,
            "widget": forms.TextInput,
        }
        if self.plaintext_max_length is not None:
            defaults["max_length"] = self.plaintext_max_length
        defaults.update(kwargs)
        return super().formfield(**defaults)
