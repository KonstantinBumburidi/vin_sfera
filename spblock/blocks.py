from wagtail import blocks
from wagtail.blocks import (
    StructBlock, CharBlock, RichTextBlock, URLBlock, BooleanBlock, PageChooserBlock
)
from wagtail.images.blocks import ImageChooserBlock


# -----------------------------------------------------------------------------------
# Скрытие блока: галочка «Скрыть на сайте» в конце каждого блока.
# Скрытый блок остаётся в админке, но не выводится на сайте и не попадает в поиск.
def hidden_field():
    return BooleanBlock(
        required=False,
        default=False,
        label="Скрыть на сайте",
        help_text="Блок остаётся в админке, но на сайте не показывается. Снимите галочку, чтобы показать снова.",
    )


def is_hidden(value):
    return bool(hasattr(value, "get") and value.get("hidden"))


class HideableMixin:
    """Не выводит скрытый блок и не отдаёт его текст в поиск."""

    def render(self, value, context=None):
        if is_hidden(value):
            return ""
        return super().render(value, context)

    def get_searchable_content(self, value):
        if is_hidden(value):
            return []
        return super().get_searchable_content(value)


def visible_blocks(stream):
    """Блоки StreamField без скрытых — для шаблонов, где важны номера блоков."""
    return [block for block in stream if not is_hidden(block.value)]

# -----------------------------------------------------------------------------------
# структурные блоки
class HeroBlock(HideableMixin, StructBlock):
    title = CharBlock(required=True, label="Заголовок")
    subtitle = CharBlock(
        required=False,
        label="Подпись под заголовком (мелким шрифтом)",
        help_text="Например: Кинезиология · остеопатия · P-DTR · энергопсихология · биорезонансная диагностика",
    )
    image = ImageChooserBlock(required=True, label="Фоновое изображение")

    hidden = hidden_field()

    class Meta:
        template = "home/blocks/hero.html"
        icon = "image"
        label = "Герой-блок"

# теккст и изображение
class TextImageBlock(HideableMixin, StructBlock):
    anchor = CharBlock(
        required=False,
        max_length=54,
        label="Якорь (ID для ссылок)",
        help_text="Уникальный идентификатор только из латиницы, цифр, дефисов и подчёркиваний."
    )
    title = CharBlock(required=True, label="Заголовок раздела")
    text = RichTextBlock(required=True, label="Текст (слева)")
    image = ImageChooserBlock(required=True, label="Изображение (справа)")
    show_button = BooleanBlock(required=False, default=False, label="Показывать кнопку «Подробнее»")
    button_text = CharBlock(default="Подробнее", required=False, label="Текст кнопки")
    button_page = PageChooserBlock(required=False, label="Ссылка на страницу")

    hidden = hidden_field()

    class Meta:
        template = "home/blocks/text_image.html"
        icon = "grip"
        label = "Текст + изображение"

# только текст
class TextOnlyBlock(HideableMixin, StructBlock):
    anchor = CharBlock(
        required=False,
        max_length=54,
        label="Якорь (ID для ссылок)",
        help_text="Уникальный идентификатор только из латиницы, цифр, дефисов и подчёркиваний."
    )
    title = CharBlock(required=False, label="Заголовок")
    description = RichTextBlock(required=False, label="Короткое описание (подзаголовок)")
    content = RichTextBlock(required=True, label="Основной текст")

    hidden = hidden_field()

    class Meta:
        template = "home/blocks/text_only.html"
        icon = "doc-full"
        label = "Текст (без изображения)"

# полноширинная кнопка
class WidthButtonBlock(HideableMixin, StructBlock):
    button_text = CharBlock(required=True, label="Текст кнопки")
    link_page = PageChooserBlock(required=False, label="Ссылка на страницу")
    link_type = blocks.ChoiceBlock(
        choices=[
            ('page', 'Ссылка на внутреннюю страницу Wagtail'),
            ('url', 'Ссылка на внешний сайт / Django-view'),
            # ('document', 'Ссылка на документ') — если нужно
        ],
        label="Тип ссылки",
        default='url',
        help_text="Выбери, куда будет вести кнопка",
        required=True,
    )

    external_url = URLBlock(
        label="URL (внешняя ссылка или Django-view)",
        required=False,
        help_text="Например: https://example.com",
    )

    hidden = hidden_field()

    class Meta:
        template = "home/blocks/width_button.html"
        icon = "arrow-right"
        label = "Полноширинная кнопка"
