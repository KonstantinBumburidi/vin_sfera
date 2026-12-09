import re
from datetime import datetime

from django import forms

from .tz import TZ

PHONE_RE = re.compile(r"\D")


def normalize_phone(value):
    """+7 (701) 123-45-67 / 87011234567 / 7011234567 → +77011234567."""
    digits = PHONE_RE.sub("", value or "")
    if len(digits) == 11 and digits[0] in "78":
        digits = "7" + digits[1:]
    elif len(digits) == 10:
        digits = "7" + digits
    if not 11 <= len(digits) <= 15:
        raise forms.ValidationError("Проверьте номер: например, +7 701 123 45 67")
    return "+" + digits


class BookingForm(forms.Form):
    slot = forms.CharField(widget=forms.HiddenInput, error_messages={"required": "Выберите день и время"})
    name = forms.CharField(label="Как к вам обращаться", max_length=120)
    phone = forms.CharField(label="Телефон", max_length=30,
                            widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel",
                                                          "placeholder": "+7 ___ ___ __ __"}))
    comment = forms.CharField(label="С чем хотите обратиться (необязательно)", required=False,
                              max_length=1000, widget=forms.Textarea(attrs={"rows": 3}))
    consent = forms.BooleanField(error_messages={"required": "Нужно согласие на обработку данных"})
    # ловушка для ботов: поле скрыто от людей
    website = forms.CharField(required=False)

    def clean_slot(self):
        try:
            dt = datetime.fromisoformat(self.cleaned_data["slot"])
        except ValueError:
            raise forms.ValidationError("Выберите день и время")
        return dt.replace(tzinfo=TZ) if dt.tzinfo is None else dt

    def clean_phone(self):
        return normalize_phone(self.cleaned_data["phone"])

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if len(name) < 2:
            raise forms.ValidationError("Напишите имя")
        return name

    @property
    def is_bot(self):
        return bool(self.data.get("website"))
