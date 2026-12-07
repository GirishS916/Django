from django.contrib import admin
from django.urls import include, path

from trips import views as trip_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('trips.urls')),
    path('accounts/signup/', trip_views.signup, name='signup'),
    path('accounts/', include('django.contrib.auth.urls')),
]

handler404 = 'trips.views.custom_404'
handler403 = 'trips.views.custom_403'
