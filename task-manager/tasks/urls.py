from django.urls import path

from . import views

app_name = "tasks"

urlpatterns = [
    path("", views.IndexView.as_view(), name="index"),
    path("proposals/", views.ProposalListView.as_view(), name="proposal_list"),
    path("proposals/new/", views.new_proposal, name="new_proposal"),
    path("proposals/choose/", views.choose, name="choose"),
    path("proposals/<int:pk>/", views.proposal_detail, name="proposal_detail"),
    path("proposals/<int:pk>/vote/", views.vote, name="vote"),
    path("<int:pk>/", views.TaskDetailView.as_view(), name="detail"),
    path("<int:pk>/status/", views.update_task_status, name="status"),
    path("<int:pk>/join/", views.join_task, name="join_task"),
    path("<int:pk>/leave/", views.leave_task, name="leave_task"),
]
