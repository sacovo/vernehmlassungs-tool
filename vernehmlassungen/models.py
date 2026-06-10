import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

class User(AbstractUser):
    class Roles(models.TextChoices):
        ADMIN = 'ADMIN', 'Administrator'
        GL = 'GL', 'Geschäftsleitung'
        FRAKTION = 'FRAKTION', 'Fraktionsmitglied'
        FA = 'FA', 'Fachausschuss-Mitglied'
        GUEST = 'GUEST', 'Ausgelostes Basis-Mitglied'

    role = models.CharField(
        max_length=20,
        choices=Roles.choices,
        default=Roles.GUEST
    )
    is_approved = models.BooleanField(
        default=False,
        help_text="Wird von Admin freigeschaltet. Nur für feste Mitglieder relevant."
    )

    @property
    def is_admin(self):
        return self.role == self.Roles.ADMIN or self.is_staff or self.is_superuser

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"


class Vernehmlassung(models.Model):
    class Statuses(models.TextChoices):
        IN_PREPARATION = 'IN_PREPARATION', 'In Vorbereitung'
        ONGOING = 'ONGOING', 'Laufend'
        COMPLETED = 'COMPLETED', 'Abgeschlossen'

    title = models.CharField(max_length=255)
    department = models.CharField(max_length=255, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    
    penholder = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='penholder_vernehmlassungen'
    )
    report_summary = models.TextField(
        blank=True,
        help_text="Maximal 1 Seite Bericht vom Penholder"
    )
    status = models.CharField(
        max_length=20,
        choices=Statuses.choices,
        default=Statuses.IN_PREPARATION
    )
    final_response = models.TextField(
        blank=True,
        help_text="Die endgültige offizielle Antwort der Fraktion, durch die GL beschlossen."
    )
    final_response_thanks = models.TextField(
        blank=True,
        help_text="Danksagung an alle Beteiligten nach Abschluss der Vernehmlassung."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title


class VernehmlassungGroup(models.Model):
    class GroupNames(models.TextChoices):
        GL = 'GL', 'Geschäftsleitung'
        FRAKTION = 'FRAKTION', 'Fraktion'
        FA = 'FA', 'Fachausschuss (FA)'
        BASE = 'BASE', 'Ausgeloste Basis'

    vernehmlassung = models.ForeignKey(
        Vernehmlassung,
        on_delete=models.CASCADE,
        related_name='groups'
    )
    group_name = models.CharField(
        max_length=20,
        choices=GroupNames.choices
    )

    class Meta:
        unique_together = ('vernehmlassung', 'group_name')

    def __str__(self):
        return f"{self.vernehmlassung.title} -> {self.get_group_name_display()}"


class Question(models.Model):
    vernehmlassung = models.ForeignKey(
        Vernehmlassung,
        on_delete=models.CASCADE,
        related_name='questions'
    )
    header = models.CharField(max_length=100, help_text="z.B. Frage 1")
    question_text = models.TextField()
    context = models.TextField(blank=True, help_text="Hintergrundinformationen")
    is_hot = models.BooleanField(default=False, help_text="Kritische Frage")
    options = models.JSONField(default=list, help_text="Liste der Antwortoptionen")
    order = models.IntegerField(default=0)
    final_answer = models.CharField(
        max_length=255,
        blank=True,
        help_text="Beschlossene Antwort der Fraktion zu dieser Frage"
    )
    final_comment = models.TextField(
        blank=True,
        help_text="Offizieller Kommentar/Begründung der Fraktion zu dieser Frage"
    )

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f"{self.header}: {self.question_text[:50]}"


class RandomBaseMember(models.Model):
    vernehmlassung = models.ForeignKey(
        Vernehmlassung,
        on_delete=models.CASCADE,
        related_name='random_members'
    )
    email = models.EmailField()
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    token = models.UUIDField(default=uuid.uuid4, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('vernehmlassung', 'email')

    def __str__(self):
        return f"{self.email} ({self.vernehmlassung.title})"


class Vote(models.Model):
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='votes'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='votes'
    )
    selection = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('question', 'user')

    def __str__(self):
        return f"{self.user.username} -> {self.question.header}: {self.selection}"


class Comment(models.Model):
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='comments'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='comments'
    )
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} on {self.question.header}"


class QuestionAsk(models.Model):
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='asked_questions'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='asked_questions'
    )
    text = models.TextField()
    answer = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    answered_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Q by {self.user.username} on {self.question.header}"


class MagicLinkToken(models.Model):
    email = models.EmailField()
    token = models.UUIDField(default=uuid.uuid4, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    def is_expired(self):
        return timezone.now() > self.expires_at

    def __str__(self):
        return f"Token for {self.email} (expires {self.expires_at})"
