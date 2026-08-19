from datetime import timedelta

from django.conf import settings
from django.db import models
from django.db.models import F, IntegerField, Sum
from django.utils import timezone


PRIORITY_LEVELS = (
    (5, "Crítica"),
    (4, "Alta"),
    (3, "Média"),
    (2, "Baixa"),
    (1, "Backlog"),
)


class Proposal(models.Model):
    """Uma ideia de tarefa que ainda precisa ser priorizada pela votação."""

    title = models.CharField(max_length=200)
    description = models.TextField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="task_proposals",
    )
    created_at = models.DateTimeField(default=timezone.now)
    is_open = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def was_published_recently(self):
        now = timezone.now()
        return now - timedelta(days=1) <= self.created_at <= now

    @property
    def score(self):
        result = self.priority_choices.aggregate(
            total=Sum(F("weight") * F("votes"), output_field=IntegerField())
        )
        return result["total"] or 0

    @property
    def vote_count(self):
        return self.priority_choices.aggregate(total=Sum("votes"))["total"] or 0


class PriorityChoice(models.Model):
    """Uma das cinco faixas de prioridade de uma proposta."""

    proposal = models.ForeignKey(
        Proposal,
        on_delete=models.CASCADE,
        related_name="priority_choices",
    )
    label = models.CharField(max_length=30)
    weight = models.PositiveSmallIntegerField()
    votes = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["proposal", "weight"], name="unique_proposal_priority_weight"
            )
        ]
        ordering = ["-weight"]

    def __str__(self):
        return f"{self.proposal}: {self.label}"


class Vote(models.Model):
    """Garante que cada usuário tenha um único voto por proposta."""

    voter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="task_priority_votes",
    )
    proposal = models.ForeignKey(
        Proposal,
        on_delete=models.CASCADE,
        related_name="user_votes",
    )
    choice = models.ForeignKey(PriorityChoice, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["voter", "proposal"], name="one_vote_per_user_per_proposal"
            )
        ]


class Task(models.Model):
    """Uma proposta escolhida para a lista de tarefas."""

    title = models.CharField(max_length=200)
    description = models.TextField()
    completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    priority_score = models.PositiveIntegerField(default=0)
    source_proposal = models.OneToOneField(
        Proposal,
        on_delete=models.SET_NULL,
        related_name="selected_task",
        null=True,
        blank=True,
    )
    assignees = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="tasks",
        blank=True,
    )

    class Meta:
        ordering = ["completed", "-priority_score", "-created_at"]

    def __str__(self):
        return self.title

    def is_completed(self):
        return self.completed
