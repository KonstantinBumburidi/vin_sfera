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


# -----------------------------------------------------------------------------------
# Блоки главной страницы (декабрь 2026). Шаблоны — home/templates/home/blocks/home/.
# Наполнение — home/data/home.yaml → python3 manage.py fill_home_page

class MethodItemBlock(StructBlock):
    ICONS = [
        ("kinesiology", "Мышечный тест (кинезиология)"),
        ("osteopathy", "Дуга (остеопатия)"),
        ("pdtr", "Рефлекс (P-DTR)"),
        ("bioresonance", "Волна (биорезонанс)"),
        ("energy", "Точка (энергопсихология)"),
        ("plus", "Плюс (консультация)"),
    ]
    title = CharBlock(label="Название")
    text = blocks.TextBlock(label="Коротко о методе (1–2 предложения)")
    icon = blocks.ChoiceBlock(choices=ICONS, default="plus", label="Значок")
    link_text = CharBlock(required=False, label="Текст ссылки", help_text="Например: Подробнее о P-DTR")
    page = PageChooserBlock(required=False, label="Ссылка на страницу")
    url = CharBlock(required=False, label="или адрес", help_text="Если страница не выбрана: #contacts, https://...")

    class Meta:
        icon = "pick"
        label = "Метод"


class MethodsBlock(HideableMixin, StructBlock):
    anchor = CharBlock(required=False, max_length=54, label="Якорь (ID для ссылок)")
    title = CharBlock(label="Заголовок", default="Методы центра")
    intro = blocks.TextBlock(required=False, label="Вступление")
    items = blocks.ListBlock(MethodItemBlock(), label="Методы")

    hidden = hidden_field()

    class Meta:
        template = "home/blocks/home/methods.html"
        icon = "list-ul"
        label = "Методы (список со ссылками)"


class ConcernItemBlock(StructBlock):
    title = CharBlock(label="С чем обращаются", help_text="Например: Боль в спине, шее, пояснице")
    methods = CharBlock(required=False, label="Какие методы помогают",
                        help_text="Через запятую: P-DTR, остеопатия, кинезиология")
    page = PageChooserBlock(required=False, label="Ссылка на страницу")
    url = CharBlock(required=False, label="или адрес")

    class Meta:
        icon = "help"
        label = "Жалоба"


class ConcernsBlock(HideableMixin, StructBlock):
    anchor = CharBlock(required=False, max_length=54, label="Якорь (ID для ссылок)", default="concerns")
    title = CharBlock(label="Заголовок", default="С чем обращаются")
    intro = blocks.TextBlock(required=False, label="Вступление")
    items = blocks.ListBlock(ConcernItemBlock(), label="Карточки")

    hidden = hidden_field()

    class Meta:
        template = "home/blocks/home/concerns.html"
        icon = "help"
        label = "С чем обращаются (карточки)"


class StepItemBlock(StructBlock):
    title = CharBlock(label="Шаг")
    text = blocks.TextBlock(required=False, label="Пояснение")

    class Meta:
        label = "Шаг"


class StepsBlock(HideableMixin, StructBlock):
    anchor = CharBlock(required=False, max_length=54, label="Якорь (ID для ссылок)")
    title = CharBlock(label="Заголовок", default="Как проходит первый приём")
    items = blocks.ListBlock(StepItemBlock(), label="Шаги по порядку")

    hidden = hidden_field()

    class Meta:
        template = "home/blocks/home/steps.html"
        icon = "order"
        label = "Шаги (нумерованные)"


class AccentLinkBlock(StructBlock):
    text = CharBlock(label="Текст ссылки")
    page = PageChooserBlock(required=False, label="Ссылка на страницу")
    url = CharBlock(required=False, label="или адрес")

    class Meta:
        label = "Ссылка"


class AccentBlock(HideableMixin, StructBlock):
    anchor = CharBlock(required=False, max_length=54, label="Якорь (ID для ссылок)")
    title = CharBlock(label="Заголовок")
    text = RichTextBlock(required=False, features=["bold", "italic", "link"], label="Текст")
    links = blocks.ListBlock(AccentLinkBlock(), label="Ссылки")
    style = blocks.ChoiceBlock(choices=[("dark", "Тёмный"), ("petrol", "Морская волна")],
                               default="dark", label="Цвет фона")

    hidden = hidden_field()

    class Meta:
        template = "home/blocks/home/accent.html"
        icon = "pick"
        label = "Акцент (цветной фон + ссылки)"


class FaqItemBlock(StructBlock):
    question = CharBlock(label="Вопрос")
    answer = RichTextBlock(features=["bold", "italic", "link", "ul"], label="Ответ")

    class Meta:
        label = "Вопрос"


class FaqBlock(HideableMixin, StructBlock):
    anchor = CharBlock(required=False, max_length=54, label="Якорь (ID для ссылок)", default="faq")
    title = CharBlock(label="Заголовок", default="Частые вопросы")
    items = blocks.ListBlock(FaqItemBlock(), label="Вопросы и ответы")

    hidden = hidden_field()

    class Meta:
        template = "home/blocks/home/faq.html"
        icon = "help"
        label = "Частые вопросы"


class ReviewItemBlock(StructBlock):
    text = blocks.TextBlock(label="Текст отзыва")
    author = CharBlock(required=False, label="Кто написал", help_text="Например: Алия, 34 года (без фамилии)")

    class Meta:
        label = "Отзыв"


class ReviewsBlock(HideableMixin, StructBlock):
    anchor = CharBlock(required=False, max_length=54, label="Якорь (ID для ссылок)", default="reviews")
    title = CharBlock(label="Заголовок", default="Отзывы")
    items = blocks.ListBlock(ReviewItemBlock(), label="Отзывы",
                             help_text="Пока отзывов нет, блок на сайте не показывается.")

    hidden = hidden_field()

    class Meta:
        template = "home/blocks/home/reviews.html"
        icon = "openquote"
        label = "Отзывы"


class ContactsBlock(HideableMixin, StructBlock):
    anchor = CharBlock(required=False, max_length=54, label="Якорь (ID для ссылок)", default="contacts")
    title = CharBlock(label="Заголовок", default="Запись и контакты")
    address = CharBlock(label="Адрес", default="Алматы, ул. Сатпаева 90/4")
    phone = CharBlock(label="Телефон", default="+7 777-686-9975")
    button_text = CharBlock(label="Текст кнопки", default="Записаться на приём")
    button_url = CharBlock(label="Куда ведёт кнопка", default="tel:+77776869975",
                           help_text="tel:+7..., https://wa.me/7..., или адрес страницы записи")
    map_lat = blocks.FloatBlock(required=False, default=43.233155, label="Карта: широта")
    map_lon = blocks.FloatBlock(required=False, default=76.875867, label="Карта: долгота")

    hidden = hidden_field()

    class Meta:
        template = "home/blocks/home/contacts.html"
        icon = "mail"
        label = "Запись и контакты"


class DoctorItemBlock(StructBlock):
    name = CharBlock(label="ФИО")
    role = CharBlock(required=False, label="Специальность",
                     help_text="Например: врач-остеопат, прикладной кинезиолог, мануальный терапевт")
    experience = CharBlock(required=False, label="Опыт", help_text="Например: Опыт медицинской практики — 24 года")
    photos = blocks.ListBlock(ImageChooserBlock(), min_num=0, max_num=3, label="Фото (до 3)",
                              help_text="Первое фото крупное. Пока фото нет, на сайте пустые рамки.")
    about = RichTextBlock(required=False, features=["bold", "italic", "link"], label="О специалисте")
    methods = blocks.ListBlock(CharBlock(label="Метод"), min_num=0, label="Методы работы")
    education = blocks.ListBlock(CharBlock(label="Строка"), min_num=0, label="Образование и дипломы",
                                 help_text="Каждая строка — отдельный пункт, например: 2013 — Институт остеопатической медицины")

    class Meta:
        icon = "user"
        label = "Специалист"


class DoctorsBlock(HideableMixin, StructBlock):
    anchor = CharBlock(required=False, max_length=54, label="Якорь (ID для ссылок)", default="doctors")
    title = CharBlock(label="Заголовок", default="Врачи")
    intro = blocks.TextBlock(required=False, label="Вступление")
    items = blocks.ListBlock(DoctorItemBlock(), label="Специалисты")

    hidden = hidden_field()

    PHOTO_SLOTS = 3

    def get_context(self, value, parent_context=None):
        context = super().get_context(value, parent_context=parent_context)
        doctors = []
        for item in value.get("items") or []:
            photos = [p for p in (item.get("photos") or []) if p][:self.PHOTO_SLOTS]
            doctors.append({"v": item, "photos": photos,
                            "empty": range(self.PHOTO_SLOTS - len(photos))})
        context["doctors"] = doctors
        return context

    class Meta:
        template = "home/blocks/home/doctors.html"
        icon = "group"
        label = "Врачи (специалисты)"
