from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from trips import views as trip_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', RedirectView.as_view(pattern_name='trip_list', permanent=False)),
    path('trips/', include('trips.urls')),
    # Custom signup view, followed by Django's built-in login/logout URLs.
    path('accounts/signup/', trip_views.signup, name='signup'),
    path('accounts/', include('django.contrib.auth.urls')),
]
