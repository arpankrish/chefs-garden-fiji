from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, Http404
from django.urls import include, path, re_path
from django.views.static import serve
from catalog import views as catalog_views

admin.site.site_header = "Chefs Garden Fiji — Culinary Admin"
admin.site.site_title = "Chefs Garden Fiji Admin"
admin.site.index_title = "Microgreens Catalog, Photos & Wholesale Inquiries"


def cached_media_serve(request, path, document_root=None):
    """Serve media assets with a 7-day public Cache-Control header."""
    response = serve(request, path, document_root=document_root)
    if response.status_code == 200:
        response['Cache-Control'] = 'public, max-age=604800'
    return response


def favicon_ico_serve(request):
    """Serve /favicon.ico directly at site root for search engine crawlers."""
    ico_path = settings.BASE_DIR / 'static' / 'favicon.ico'
    if not ico_path.exists():
        raise Http404("favicon.ico not found")
    response = FileResponse(open(ico_path, 'rb'), content_type='image/x-icon')
    response['Cache-Control'] = 'public, max-age=604800'
    return response


urlpatterns = [
    path('admin/', admin.site.urls),
    path('favicon.ico', favicon_ico_serve, name='favicon_ico'),
    path('robots.txt', catalog_views.robots_txt_view, name='robots_txt'),
    path('sitemap.xml', catalog_views.sitemap_xml_view, name='sitemap_xml'),
    path('', include('catalog.urls')),
    re_path(r'^media/(?P<path>.*)$', cached_media_serve, {'document_root': settings.MEDIA_ROOT}),
]
