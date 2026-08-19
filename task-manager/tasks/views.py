from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.db.models import F, IntegerField, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.views import generic
from django.views.decorators.http import require_POST

from .models import PriorityChoice, Proposal, Task, Vote


def open_proposals_queryset():
    return (
        Proposal.objects.filter(is_open=True)
        .select_related("created_by")
        .prefetch_related("priority_choices")
        .annotate(
            total_score=Coalesce(
                Sum(
                    F("priority_choices__weight") * F("priority_choices__votes"),
                    output_field=IntegerField(),
                ),
                Value(0),
                output_field=IntegerField(),
            ),
            total_votes=Coalesce(Sum("priority_choices__votes"), Value(0)),
        )
    )


class IndexView(generic.ListView):
    """A lista de to-do: somente propostas que já venceram a votação."""

    model = Task
    template_name = "tasks/index.html"
    context_object_name = "tasks"

    def get_queryset(self):
        return Task.objects.prefetch_related("assignees")


class TaskDetailView(generic.DetailView):
    model = Task
    template_name = "tasks/detail.html"


class ProposalListView(generic.ListView):
    template_name = "tasks/proposal_list.html"
    context_object_name = "proposals"

    def get_queryset(self):
        return open_proposals_queryset()


@login_required
def new_proposal(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        description = request.POST.get("description", "").strip()

        if not title or not description:
            return render(
                request,
                "tasks/proposal_form.html",
                {
                    "error_message": "Preencha título e descrição.",
                    "title": title,
                    "description": description,
                },
            )

        proposal = Proposal.objects.create(
            title=title,
            description=description,
            created_by=request.user,
        )
        messages.success(request, "Proposta criada. Agora ela pode receber votos.")
        return redirect("tasks:proposal_detail", pk=proposal.pk)

    return render(request, "tasks/proposal_form.html")


def proposal_detail(request, pk):
    proposal = get_object_or_404(
        Proposal.objects.prefetch_related("priority_choices").select_related("created_by"),
        pk=pk,
        is_open=True,
    )
    current_vote = None
    if request.user.is_authenticated:
        current_vote = Vote.objects.filter(proposal=proposal, voter=request.user).first()

    return render(
        request,
        "tasks/proposal_detail.html",
        {"proposal": proposal, "current_vote": current_vote},
    )


@login_required
@require_POST
def vote(request, pk):
    proposal = get_object_or_404(Proposal, pk=pk, is_open=True)

    try:
        choice = proposal.priority_choices.get(pk=request.POST["choice"])
    except (KeyError, PriorityChoice.DoesNotExist):
        return render(
            request,
            "tasks/proposal_detail.html",
            {
                "proposal": proposal,
                "error_message": "Selecione uma prioridade para votar.",
            },
        )

    with transaction.atomic():
        previous_vote = (
            Vote.objects.select_for_update()
            .filter(proposal=proposal, voter=request.user)
            .select_related("choice")
            .first()
        )

        if previous_vote is None:
            PriorityChoice.objects.filter(pk=choice.pk).update(votes=F("votes") + 1)
            Vote.objects.create(voter=request.user, proposal=proposal, choice=choice)
        elif previous_vote.choice_id != choice.pk:
            PriorityChoice.objects.filter(pk=previous_vote.choice_id).update(
                votes=F("votes") - 1
            )
            PriorityChoice.objects.filter(pk=choice.pk).update(votes=F("votes") + 1)
            previous_vote.choice = choice
            previous_vote.save(update_fields=["choice"])

    return redirect("tasks:proposal_detail", pk=proposal.pk)


@user_passes_test(lambda user: user.is_staff)
@require_POST
def choose(request):
    candidates = open_proposals_queryset().filter(total_votes__gt=0)
    winner = candidates.order_by("-total_score", "-total_votes", "created_at").first()

    if winner is None:
        messages.error(request, "Ainda não existe proposta votada para escolher.")
        return redirect("tasks:proposal_list")

    with transaction.atomic():
        winner = Proposal.objects.select_for_update().get(pk=winner.pk)
        task = Task.objects.create(
            title=winner.title,
            description=winner.description,
            priority_score=winner.score,
            source_proposal=winner,
        )
        Proposal.objects.filter(is_open=True).exclude(pk=winner.pk).delete()
        winner.is_open = False
        winner.save(update_fields=["is_open"])

    messages.success(request, f'"{task.title}" entrou na lista de tarefas.')
    return redirect("tasks:index")


@login_required
@require_POST
def update_task_status(request, pk):
    task = get_object_or_404(Task, pk=pk)
    task.completed = "completed" in request.POST
    task.save(update_fields=["completed", "updated_at"])
    return redirect("tasks:detail", pk=task.pk)


@login_required
@require_POST
def join_task(request, pk):
    task = get_object_or_404(Task, pk=pk)
    task.assignees.add(request.user)
    return redirect("tasks:detail", pk=task.pk)


@login_required
@require_POST
def leave_task(request, pk):
    task = get_object_or_404(Task, pk=pk)
    task.assignees.remove(request.user)
    return redirect("tasks:detail", pk=task.pk)
