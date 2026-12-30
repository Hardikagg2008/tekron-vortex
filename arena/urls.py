from django.urls import path

from league import command, organizer, views

handler404 = views.not_found

urlpatterns = [
    path("worker.js", command.worker),
    path("notices", command.notices),
    path("squad/<uuid:registration>/customize", views.authenticated(command.customize)),
    path("squad/<uuid:registration>/certificate", views.authenticated(command.certificate)),
    path("", views.home),
    path("matches", views.matches),
    path("availability", views.availability),
    path("tournament/<int:pk>", views.tournament_detail),
    path("login", organizer.signin),
    path("admin/google/callback", organizer.callback),
    path("logout", views.signout),
    path("dashboard", views.dashboard),
    path("roster/<int:pk>/invite", views.manage_invite),
    path("invite/<uuid:key>", views.accept_invite),
    path("register/confirmed", views.receipt),
    path("register/<str:game>/<str:mode>", views.register),
    path("register/real-cricket", views.modes),
    path("register/free-fire", views.modes),
    path("register/bgmi", views.modes),
    path("register", views.modes),
    path("admin/pass/<uuid:registration>/<int:player>", views.verify_pass, name="verify-pass"),
    path("admin", views.admin_home),
    path("admin/registrations", views.admin_regs),
    path("admin/state", views.change_state),
    path("admin/tournaments", views.admin_tournaments),
    path("admin/export", views.export),
    path("admin/sheet-snapshot", views.sheet_snapshot),
    path("admin/jobs/<int:pk>/retry", views.retry_job),
    path("health", views.health),
    path("<str:name>", views.info),
]
