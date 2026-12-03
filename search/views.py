from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.template.response import TemplateResponse

from wagtail.models import Page

# Журнал поисковых запросов: админка → Отчёты/Настройки → «Продвигаемые результаты поиска»
from wagtail.contrib.search_promotions.models import Query


def search(request):
    search_query = request.GET.get("query", None)
    page = request.GET.get("page", 1)

    # Search
    if search_query:
        # operator="or": страница подходит, если в ней есть хоть одно слово запроса
        # (по умолчанию — все слова сразу, и вопросы своими словами почти ничего не находили);
        # сверху — страницы, где совпало больше слов
        search_results = Page.objects.live().search(search_query, operator="or")

        # Записываем запрос (только первую страницу результатов, не длиннее 255 символов)
        if str(page) == "1" and search_query.strip():
            Query.get(search_query.strip()[:255]).add_hit()

    else:
        search_results = Page.objects.none()

    # Pagination
    paginator = Paginator(search_results, 10)
    try:
        search_results = paginator.page(page)
    except PageNotAnInteger:
        search_results = paginator.page(1)
    except EmptyPage:
        search_results = paginator.page(paginator.num_pages)

    return TemplateResponse(
        request,
        "search/search.html",
        {
            "search_query": search_query,
            "search_results": search_results,
        },
    )
