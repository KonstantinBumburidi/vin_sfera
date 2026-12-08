"""Теги шаблонов главной страницы."""
import json

from django import template
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def faq_jsonld(items):
    """Разметка schema.org FAQPage для блока «Частые вопросы»."""
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": str(it["question"]),
                "acceptedAnswer": {"@type": "Answer", "text": " ".join(strip_tags(str(it["answer"])).split())},
            }
            for it in items
        ],
    }
    text = json.dumps(data, ensure_ascii=False, indent=2).replace("<", "\\u003c")
    return mark_safe(f'<script type="application/ld+json">\n{text}\n</script>')
