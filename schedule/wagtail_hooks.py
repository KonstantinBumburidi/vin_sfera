"""Админка: меню «Расписание» — записи, рабочие часы, выходные."""
from django.utils import timezone
from wagtail.admin.ui.tables import Column
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet, SnippetViewSetGroup

from .models import Booking, DayOff, WorkingHours
from .tz import local


class BookingViewSet(SnippetViewSet):
    model = Booking
    icon = "date"
    menu_label = "Записи"
    menu_order = 100
    list_display = ["local_start", "name", "phone", "status", "source", "created_at"]
    list_filter = {"status": ["exact"], "source": ["exact"], "start": ["gte", "lte"]}
    search_fields = ["name", "phone", "email", "comment"]
    ordering = ["-start"]
    list_per_page = 50
    copy_view_enabled = False


class WorkingHoursViewSet(SnippetViewSet):
    model = WorkingHours
    icon = "time"
    menu_label = "Рабочие часы"
    list_display = ["__str__", "weekday", "start", "end"]
    ordering = ["weekday", "start"]


class DayOffViewSet(SnippetViewSet):
    model = DayOff
    icon = "calendar-alt"
    menu_label = "Выходные и особые часы"
    list_display = ["__str__", "date_from", "date_to", "note"]


class ScheduleGroup(SnippetViewSetGroup):
    menu_label = "Расписание"
    menu_icon = "date"
    menu_order = 150
    items = (BookingViewSet, WorkingHoursViewSet, DayOffViewSet)


register_snippet(ScheduleGroup)
