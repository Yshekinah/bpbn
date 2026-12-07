from django.conf import settings
from django.urls import include
from django.urls import re_path
from django.conf.urls.static import static
from django.contrib import admin

urlpatterns = [
    re_path(r'^domainmanager/', include('domainmanager.urls')),
#    url(r'^grappelli/', include('grappelli.urls')), # for clean backend editor
    re_path(r'^tinymce/', include('tinymce.urls')),
    re_path(r'^admin/', admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
