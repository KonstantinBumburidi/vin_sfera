"""Часовой пояс расписания: Алматы. В базе время хранится в UTC."""
from zoneinfo import ZoneInfo

from django.utils import timezone

TZ = ZoneInfo("Asia/Almaty")


def local(dt):
    return timezone.localtime(dt, TZ)


def now_local():
    return timezone.localtime(timezone.now(), TZ)
