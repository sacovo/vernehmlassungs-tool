from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from unfold.admin import ModelAdmin
from unfold.contrib.inlines.admin import TabularInline
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from .models import (
    User,
    Vernehmlassung,
    VernehmlassungGroup,
    Question,
    RandomBaseMember,
    Vote,
    Comment,
    QuestionAsk,
    MagicLinkToken
)

# Custom User Admin with Unfold forms and roles
@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'is_approved', 'is_staff')
    list_filter = ('role', 'is_approved', 'is_staff', 'is_superuser', 'is_active')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    ordering = ('username',)
    
    # Expose role and is_approved in the detail form
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Vernehmlassung-Rolle', {
            'fields': ('role', 'is_approved'),
        }),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Vernehmlassung-Rolle', {
            'fields': ('role', 'is_approved'),
        }),
    )


class VernehmlassungGroupInline(TabularInline):
    model = VernehmlassungGroup
    extra = 1


class QuestionInline(TabularInline):
    model = Question
    extra = 0
    fields = ('header', 'question_text', 'is_hot', 'options', 'order', 'final_answer', 'final_comment')


class RandomBaseMemberInline(TabularInline):
    model = RandomBaseMember
    extra = 0
    fields = ('email', 'first_name', 'last_name', 'token')
    readonly_fields = ('token',)


@admin.register(Vernehmlassung)
class VernehmlassungAdmin(ModelAdmin):
    list_display = ('title', 'department', 'start_date', 'end_date', 'penholder', 'status')
    list_filter = ('status', 'department', 'start_date', 'end_date')
    search_fields = ('title', 'department', 'report_summary')
    inlines = [VernehmlassungGroupInline, QuestionInline, RandomBaseMemberInline]


@admin.register(Question)
class QuestionAdmin(ModelAdmin):
    list_display = ('header', 'vernehmlassung', 'question_text', 'is_hot', 'order', 'final_answer')
    list_filter = ('vernehmlassung', 'is_hot')
    search_fields = ('header', 'question_text', 'context')
    ordering = ('vernehmlassung', 'order', 'id')


@admin.register(Vote)
class VoteAdmin(ModelAdmin):
    list_display = ('user', 'question', 'selection', 'created_at')
    list_filter = ('question__vernehmlassung', 'selection')
    search_fields = ('user__username', 'question__question_text', 'selection')


@admin.register(Comment)
class CommentAdmin(ModelAdmin):
    list_display = ('user', 'question', 'text', 'created_at')
    list_filter = ('question__vernehmlassung',)
    search_fields = ('user__username', 'question__question_text', 'text')


@admin.register(QuestionAsk)
class QuestionAskAdmin(ModelAdmin):
    list_display = ('user', 'question', 'text', 'answer', 'created_at', 'answered_at')
    list_filter = ('question__vernehmlassung', 'answered_at')
    search_fields = ('user__username', 'question__question_text', 'text', 'answer')


@admin.register(MagicLinkToken)
class MagicLinkTokenAdmin(ModelAdmin):
    list_display = ('email', 'token', 'created_at', 'expires_at')
    search_fields = ('email',)
