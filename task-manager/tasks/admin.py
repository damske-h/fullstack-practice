from django.contrib import admin

from .models import PriorityChoice, Proposal, Task, Vote


class PriorityChoiceInline(admin.TabularInline):
    model = PriorityChoice
    extra = 0
    readonly_fields = ("votes",)


@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_display = ("title", "created_by", "created_at", "is_open", "score")
    list_filter = ("is_open", "created_at")
    search_fields = ("title", "description", "created_by__username")
    inlines = [PriorityChoiceInline]


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "completed", "priority_score", "created_at")
    list_filter = ("completed",)
    search_fields = ("title", "description")
    filter_horizontal = ("assignees",)


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = ("proposal", "choice", "voter", "created_at")
    list_filter = ("choice", "created_at")
    search_fields = ("proposal__title", "voter__username")
