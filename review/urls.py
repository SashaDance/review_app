from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path

from . import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", auth.LoginView.as_view(), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("password/", auth.PasswordChangeView.as_view(success_url="/"), name="password"),
    path("", views.home, name="home"),
    path("library/<slug:mode>/", views.library, name="library"),
    path("library/<slug:mode>/<slug:slug>/", views.library, name="folder"),
    path("library/<slug:mode>/<slug:slug>/add/", views.edit_item, name="add"),
    path("library/<slug:mode>/<slug:slug>/<int:pk>/edit/", views.edit_item, name="edit"),
    path("library/<slug:mode>/<slug:slug>/<int:pk>/archive/", views.archive, name="archive"),
    path("library/<slug:mode>/<slug:slug>/template/", views.workbook, name="workbook"),
    path("library/<slug:mode>/<slug:slug>/import/", views.import_items, name="import"),
    path("library/<slug:mode>/<slug:slug>/import/<int:pk>/", views.confirm_import, name="confirm-import"),
    path("library/<slug:mode>/<slug:slug>/start/", views.start, name="start"),
    path("study/<int:pk>/", views.study, name="study"),
    path("study/<int:pk>/step/", views.study_step, name="study-step"),
    path("study/<int:pk>/results/", views.results, name="results"),
    path("study/<int:pk>/rate/<int:entry_pk>/", views.rate, name="rate"),
    path("progress/", views.progress, name="progress"),
    path("progress/<slug:slug>/", views.progress, name="folder-progress"),
]
