from django.urls import path, re_path
from league import views
urlpatterns = [
    path("",views.home), path("matches",views.matches), path("availability",views.availability),
    path("tournament/<int:pk>",views.tournament_detail),
    path("signup",views.signup),path("login",views.signin),path("logout",views.signout),
    path("verify-email",views.verify),path("forgot-password",views.forgot),
    path("reset-password",views.reset),path("dashboard",views.dashboard),
    path("roster/<int:pk>/invite",views.manage_invite),
    path("invite/<uuid:key>",views.accept_invite),
    path("payments",views.payments),path("receipt/<uuid:pk>",views.receipt),
    path("register/<str:game>/<str:mode>",views.register),
    path("register/real-cricket",views.modes),path("register/free-fire",views.modes),path("register/bgmi",views.modes),path("register",views.modes),
    path("payment/<uuid:pk>/start",views.start_payment),
    path("payment/<uuid:pk>/verify",views.verify_payment),
    path("webhooks/razorpay",views.webhook),
    path("admin",views.admin_home),path("admin/registrations",views.admin_regs),
    path("admin/tournaments",views.admin_tournaments),path("admin/payments",views.admin_payments),
    path("admin/export",views.export),path("admin/jobs/<int:pk>/retry",views.retry_job),
    path("health",views.health),
    path("<str:page>",views.info),
]
