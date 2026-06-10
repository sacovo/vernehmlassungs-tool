import csv
import io
import os
import tempfile
import uuid
from pathlib import Path
from datetime import timedelta
from typing import List, Dict, Any, Optional
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.contrib.auth import login as django_login, logout as django_logout
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Count
from ninja import NinjaAPI, Router, Schema, File
from ninja.files import UploadedFile
from ninja.security import APIKeyCookie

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
from .parser_utils import convert_rtf_to_txt, parse_questionnaire_text

# Ninja API Instance
api = NinjaAPI(
    title="Vernehmlassung Tool API",
    version="1.0.0",
    urls_namespace="ninja_api"
)

# Custom Session Auth for Django Ninja
class SessionAuth(APIKeyCookie):
    param_name = "sessionid"
    
    def authenticate(self, request, key):
        if request.user.is_authenticated:
            return request.user
        return None

session_auth = SessionAuth()

# --- SCHEMAS ---

class MessageSchema(Schema):
    message: str

class MagicLinkRequest(Schema):
    email: str

class UserSchema(Schema):
    id: int
    username: str
    email: str
    first_name: str
    last_name: str
    role: str
    is_approved: bool

class VernehmlassungBriefSchema(Schema):
    id: int
    title: str
    department: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    status: str
    penholder_name: Optional[str] = None

class QuestionSchema(Schema):
    id: int
    header: str
    question_text: str
    context: str
    is_hot: bool
    options: List[str]
    order: int
    user_vote: Optional[str] = None
    vote_stats: Dict[str, int]
    vote_breakdown: Optional[Dict[str, Dict[str, int]]] = None
    final_answer: str = ""
    final_comment: str = ""


class CommentSchema(Schema):
    id: int
    user_name: str
    user_role: str
    text: str
    created_at: str

class QuestionAskSchema(Schema):
    id: int
    user_name: str
    text: str
    answer: str
    created_at: str
    answered_at: Optional[str] = None

class VernehmlassungDetailSchema(Schema):
    id: int
    title: str
    department: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    status: str
    report_summary: str
    penholder_name: Optional[str] = None
    penholder_id: Optional[int] = None
    is_penholder: bool
    final_response: str
    final_response_thanks: str
    groups: List[str]
    questions: List[QuestionSchema]

class VoteRequest(Schema):
    selection: str

class CommentRequest(Schema):
    text: str

class AskRequest(Schema):
    text: str

class AnswerRequest(Schema):
    answer: str

class ReportSummarySchema(Schema):
    report_summary: Optional[str] = ""

class QuestionFinalizeSchema(Schema):
    question_id: int
    final_answer: str
    final_comment: str = ""

class FinalizeRequest(Schema):
    questions: List[QuestionFinalizeSchema]
    final_response_thanks: Optional[str] = ""

class CreateVernehmlassungSchema(Schema):
    title: str
    department: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    penholder_id: Optional[int] = None
    groups: List[str]

# --- ROUTERS ---

auth_router = Router()
vernehmlassung_router = Router()

# --- AUTH ENDPOINTS ---

@auth_router.post("/magic-link", response={200: MessageSchema, 400: MessageSchema})
def request_magic_link(request, data: MagicLinkRequest):
    email = data.email.strip().lower()
    
    # Check if the email is associated with a registered User or a RandomBaseMember
    user_exists = User.objects.filter(email=email).exists()
    guest_exists = RandomBaseMember.objects.filter(email=email).exists()
    
    if not (user_exists or guest_exists):
        return 400, {"message": "Diese E-Mail-Adresse ist nicht im System registriert."}
        
    # Generate magic link token (valid for 15 minutes)
    token = uuid.uuid4()
    expires_at = timezone.now() + timedelta(minutes=15)
    MagicLinkToken.objects.create(email=email, token=token, expires_at=expires_at)
    
    # Send magic link email
    magic_url = f"{request.build_absolute_uri('/')[:-1]}/auth/verify/{token}"
    
    subject = "Ihr Login-Link für das Vernehmlassungs-Tool"
    message = f"Guten Tag,\n\nKlicken Sie auf den folgenden Link, um sich im Vernehmlassungs-Tool einzuloggen:\n\n{magic_url}\n\nDieser Link ist 15 Minuten lang gültig."
    
    send_mail(
        subject,
        message,
        'no-reply@vernehmlassung.local',
        [email],
        fail_silently=False,
    )
    
    return 200, {"message": "Ein Login-Link wurde per E-Mail versendet."}


@auth_router.get("/verify/{token}", response={200: UserSchema, 400: MessageSchema})
def verify_magic_link(request, token: uuid.UUID):
    try:
        magic_token = MagicLinkToken.objects.get(token=token)
    except MagicLinkToken.DoesNotExist:
        return 400, {"message": "Ungültiger oder abgelaufener Login-Link."}
        
    if magic_token.is_expired():
        magic_token.delete()
        return 400, {"message": "Dieser Login-Link ist abgelaufen."}
        
    email = magic_token.email
    
    # Find or create User on the fly
    try:
        user = User.objects.get(email=email)
    except User.DoesNotExist:
        # Create a new guest user if they are registered as a random base member
        guest_member = RandomBaseMember.objects.filter(email=email).first()
        if not guest_member:
            return 400, {"message": "Benutzer nicht berechtigt."}
            
        username = email
        user = User.objects.create_user(
            username=username,
            email=email,
            first_name=guest_member.first_name,
            last_name=guest_member.last_name,
            role=User.Roles.GUEST,
            is_approved=True # Base members are pre-approved by admin uploading the file
        )
        
    # Log user in
    django_login(request, user)
    
    # Clean up token
    magic_token.delete()
    
    return 200, {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "role": "ADMIN" if user.is_admin else user.role,
        "is_approved": user.is_approved
    }


@auth_router.get("/me", auth=session_auth, response={200: UserSchema, 401: MessageSchema})
def get_current_user(request):
    user = request.auth
    return 200, {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "role": "ADMIN" if user.is_admin else user.role,
        "is_approved": user.is_approved
    }


@auth_router.post("/logout", auth=session_auth, response={200: MessageSchema})
def logout_user(request):
    django_logout(request)
    return 200, {"message": "Erfolgreich abgemeldet."}


@auth_router.get("/penholders", auth=session_auth, response=List[UserSchema])
def list_penholders(request):
    user = request.auth
    if not user.is_admin:
        return []
    # Get all users who can act as penholders (excluding guests)
    qs = User.objects.exclude(role=User.Roles.GUEST).order_by('first_name', 'last_name')
    result = []
    for u in qs:
        result.append({
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "first_name": u.first_name,
            "last_name": u.last_name,
            "role": u.role,
            "is_approved": u.is_approved
        })
    return result


class CreateUserSchema(Schema):
    email: str
    first_name: str
    last_name: str
    role: str

@auth_router.post("/users/create", auth=session_auth, response={200: UserSchema, 400: MessageSchema, 403: MessageSchema})
def create_permanent_user(request, data: CreateUserSchema):
    user = request.auth
    if not user.is_admin:
        return 403, {"message": "Nur Administratoren können neue Benutzer anlegen."}
        
    email = data.email.strip().lower()
    if not email:
        return 400, {"message": "E-Mail-Adresse ist erforderlich."}
        
    if User.objects.filter(email=email).exists():
        return 400, {"message": "Ein Benutzer mit dieser E-Mail-Adresse existiert bereits."}
        
    role = data.role.strip()
    if role not in [User.Roles.ADMIN, User.Roles.GL, User.Roles.FRAKTION, User.Roles.FA]:
        return 400, {"message": "Ungültige Rolle für einen permanenten Benutzer."}
        
    try:
        new_user = User.objects.create_user(
            username=email,
            email=email,
            first_name=data.first_name.strip(),
            last_name=data.last_name.strip(),
            role=role,
            is_approved=True
        )
        return 200, {
            "id": new_user.id,
            "username": new_user.username,
            "email": new_user.email,
            "first_name": new_user.first_name,
            "last_name": new_user.last_name,
            "role": new_user.role,
            "is_approved": new_user.is_approved
        }
    except Exception as e:
        return 400, {"message": f"Fehler beim Erstellen des Benutzers: {str(e)}"}


# --- VERNEHMLASSUNG ENDPOINTS ---

@vernehmlassung_router.get("", auth=session_auth, response=List[VernehmlassungBriefSchema])
def list_vernehmlassungen(request):
    user = request.auth
    
    # Filter consultations based on user role and permissions
    if user.is_admin or user.role == User.Roles.GL:
        qs = Vernehmlassung.objects.all()
    else:
        # FA, FRAKTION or GUEST (assigned Penholders also get full access to their Vernehmlassung)
        allowed_ids = []
        
        # 1. Assigned penholder gets access
        penholder_assigned_ids = list(Vernehmlassung.objects.filter(penholder=user).values_list('id', flat=True))
        allowed_ids.extend(penholder_assigned_ids)
        
        # 2. Group permissions
        if user.role in [User.Roles.FA, User.Roles.FRAKTION]:
            group_name = VernehmlassungGroup.GroupNames.FA if user.role == User.Roles.FA else VernehmlassungGroup.GroupNames.FRAKTION
            group_allowed_ids = list(VernehmlassungGroup.objects.filter(group_name=group_name).values_list('vernehmlassung_id', flat=True))
            allowed_ids.extend(group_allowed_ids)
            
        # 3. Direct base member invitation
        guest_vernehmlassungen = list(RandomBaseMember.objects.filter(email=user.email).values_list('vernehmlassung_id', flat=True))
        allowed_ids.extend(guest_vernehmlassungen)
        
        allowed_ids = list(set(allowed_ids))
        qs = Vernehmlassung.objects.filter(id__in=allowed_ids)
        
    result = []
    for v in qs.select_related('penholder').order_by('-created_at'):
        result.append({
            "id": v.id,
            "title": v.title,
            "department": v.department,
            "start_date": v.start_date.strftime('%Y-%m-%d') if v.start_date else None,
            "end_date": v.end_date.strftime('%Y-%m-%d') if v.end_date else None,
            "status": v.status,
            "penholder_name": v.penholder.get_full_name() if v.penholder else "Kein Penholder"
        })
    return result


@vernehmlassung_router.post("/create", auth=session_auth, response={200: VernehmlassungBriefSchema, 403: MessageSchema})
def create_vernehmlassung(request, data: CreateVernehmlassungSchema):
    user = request.auth
    if not user.is_admin:
        return 403, {"message": "Nur Administratoren können eine neue Vernehmlassung erstellen."}
        
    penholder = None
    if data.penholder_id:
        penholder = get_object_or_404(User, id=data.penholder_id)
        
    def parse_date(date_str):
        if not date_str:
            return None
        try:
            return timezone.datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            return None

    with transaction.atomic():
        v = Vernehmlassung.objects.create(
            title=data.title,
            department=data.department,
            start_date=parse_date(data.start_date),
            end_date=parse_date(data.end_date),
            penholder=penholder,
            status=Vernehmlassung.Statuses.IN_PREPARATION
        )
        # Create groups permissions
        for g_name in data.groups:
            if g_name in VernehmlassungGroup.GroupNames.values:
                VernehmlassungGroup.objects.create(vernehmlassung=v, group_name=g_name)
                
    return 200, {
        "id": v.id,
        "title": v.title,
        "department": v.department,
        "start_date": v.start_date.strftime('%Y-%m-%d') if v.start_date else None,
        "end_date": v.end_date.strftime('%Y-%m-%d') if v.end_date else None,
        "status": v.status,
        "penholder_name": v.penholder.get_full_name() if v.penholder else "Kein Penholder"
    }


@vernehmlassung_router.post("/create-from-rtf", auth=session_auth, response={200: VernehmlassungBriefSchema, 400: MessageSchema, 403: MessageSchema})
def create_vernehmlassung_from_rtf(request, file: UploadedFile = File(...)):
    user = request.auth
    if not user.is_admin:
        return 403, {"message": "Nur Administratoren können eine neue Vernehmlassung aus einer Datei erstellen."}
        
    suffix = Path(file.name).suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        for chunk in file.chunks():
            temp_file.write(chunk)
        temp_file_path = temp_file.name
        
    try:
        txt_content = convert_rtf_to_txt(temp_file_path)
        metadata, parsed_questions = parse_questionnaire_text(txt_content)
        
        title = metadata.get('title') or file.name.replace(suffix, '').replace('_', ' ')
        department = metadata.get('department') or ""
        
        def parse_date(date_str):
            if not date_str:
                return None
            date_str = date_str.strip().rstrip('.')
            for fmt in ('%d.%m.%Y', '%d.%m.%y'):
                try:
                    return timezone.datetime.strptime(date_str, fmt).date()
                except ValueError:
                    continue
            return None
            
        start_date = parse_date(metadata.get('start_date'))
        end_date = parse_date(metadata.get('end_date'))
        
        with transaction.atomic():
            v = Vernehmlassung.objects.create(
                title=title,
                department=department,
                start_date=start_date,
                end_date=end_date,
                status=Vernehmlassung.Statuses.IN_PREPARATION
            )
            for g_name in ['GL', 'FRAKTION', 'FA']:
                VernehmlassungGroup.objects.create(vernehmlassung=v, group_name=g_name)
                
            for q in parsed_questions:
                Question.objects.create(
                    vernehmlassung=v,
                    header=q['header'],
                    question_text=q['question_text'],
                    context=q['context'],
                    options=q['options'],
                    order=q['order']
                )
                
        return 200, {
            "id": v.id,
            "title": v.title,
            "department": v.department,
            "start_date": v.start_date.strftime('%Y-%m-%d') if v.start_date else None,
            "end_date": v.end_date.strftime('%Y-%m-%d') if v.end_date else None,
            "status": v.status,
            "penholder_name": "Kein Penholder"
        }
    except Exception as e:
        return 400, {"message": f"Fehler beim Parsen der RTF-Datei: {str(e)}"}
    finally:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)


@vernehmlassung_router.put("/{id}", auth=session_auth, response={200: MessageSchema, 400: MessageSchema, 403: MessageSchema})
def update_vernehmlassung(request, id: int, data: CreateVernehmlassungSchema):
    user = request.auth
    v = get_object_or_404(Vernehmlassung, id=id)
    
    if not (user.is_admin or v.penholder == user):
        return 403, {"message": "Keine Berechtigung."}
        
    penholder = None
    if data.penholder_id:
        penholder = get_object_or_404(User, id=data.penholder_id)
        
    def parse_date(date_str):
        if not date_str:
            return None
        try:
            return timezone.datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            return None

    with transaction.atomic():
        v.title = data.title
        v.department = data.department
        v.start_date = parse_date(data.start_date)
        v.end_date = parse_date(data.end_date)
        v.penholder = penholder
        v.save()
        
        # Recreate groups
        v.groups.all().delete()
        for g_name in data.groups:
            if g_name in VernehmlassungGroup.GroupNames.values:
                VernehmlassungGroup.objects.create(vernehmlassung=v, group_name=g_name)
                
    return 200, {"message": "Vernehmlassung erfolgreich aktualisiert."}


@vernehmlassung_router.get("/{id}", auth=session_auth, response=VernehmlassungDetailSchema)
def get_vernehmlassung_details(request, id: int):
    user = request.auth
    
    # Simple permission check
    v = get_object_or_404(Vernehmlassung, id=id)
    
    # Compile questions
    questions_qs = v.questions.all()
    questions_list = []
    
    for q in questions_qs:
        # Get user's vote
        user_vote = Vote.objects.filter(question=q, user=user).first()
        user_vote_sel = user_vote.selection if user_vote else None
        
        # Get live vote statistics
        votes_count = Vote.objects.filter(question=q).values('selection').annotate(count=Count('selection'))
        stats = {opt: 0 for opt in q.options}
        for item in votes_count:
            sel = item['selection']
            if sel in stats:
                stats[sel] = item['count']
            else:
                stats[sel] = item['count']
                
        # Get detailed vote breakdown by role
        breakdown_query = Vote.objects.filter(question=q).values('selection', 'user__role').annotate(count=Count('id'))
        breakdown = {opt: {r: 0 for r in User.Roles.values} for opt in q.options}
        for item in breakdown_query:
            sel = item['selection']
            role = item['user__role']
            count = item['count']
            if sel in breakdown:
                breakdown[sel][role] = count

        questions_list.append({
            "id": q.id,
            "header": q.header,
            "question_text": q.question_text,
            "context": q.context,
            "is_hot": q.is_hot,
            "options": q.options,
            "order": q.order,
            "user_vote": user_vote_sel,
            "vote_stats": stats,
            "vote_breakdown": breakdown,
            "final_answer": q.final_answer,
            "final_comment": q.final_comment
        })
        
    return {
        "id": v.id,
        "title": v.title,
        "department": v.department,
        "start_date": v.start_date.strftime('%Y-%m-%d') if v.start_date else None,
        "end_date": v.end_date.strftime('%Y-%m-%d') if v.end_date else None,
        "status": v.status,
        "report_summary": v.report_summary,
        "penholder_name": v.penholder.get_full_name() if v.penholder else None,
        "penholder_id": v.penholder_id,
        "is_penholder": v.penholder == user or user.is_admin,
        "final_response": v.final_response,
        "final_response_thanks": v.final_response_thanks,
        "groups": list(v.groups.values_list('group_name', flat=True)),
        "questions": questions_list
    }


@vernehmlassung_router.post("/{id}/upload-rtf", auth=session_auth, response={200: MessageSchema, 400: MessageSchema, 403: MessageSchema})
def upload_questionnaire(request, id: int, file: UploadedFile = File(...)):
    user = request.auth
    v = get_object_or_404(Vernehmlassung, id=id)
    
    # Permission check: Only admin or assigned Penholder
    if not (user.is_admin or v.penholder == user):
        return 403, {"message": "Keine Berechtigung zum Hochladen."}
        
    # Write uploaded file to a temporary file
    suffix = Path(file.name).suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        for chunk in file.chunks():
            temp_file.write(chunk)
        temp_file_path = temp_file.name
        
    try:
        # Convert RTF to TXT using LibreOffice
        txt_content = convert_rtf_to_txt(temp_file_path)
        
        # Parse text content
        metadata, parsed_questions = parse_questionnaire_text(txt_content)
        
        # Save questions to DB in a transaction
        with transaction.atomic():
            # Clear existing questions
            v.questions.all().delete()
            
            # Update metadata if blank
            if not v.department and metadata.get('department'):
                v.department = metadata['department']
            if not v.title and metadata.get('title'):
                v.title = metadata['title']
                
            # Convert dates from dd.mm.yyyy format
            def parse_date(date_str):
                if not date_str:
                    return None
                date_str = date_str.strip().rstrip('.')
                for fmt in ('%d.%m.%Y', '%d.%m.%y'):
                    try:
                        return timezone.datetime.strptime(date_str, fmt).date()
                    except ValueError:
                        continue
                return None
                
            if not v.start_date and metadata.get('start_date'):
                v.start_date = parse_date(metadata['start_date'])
            if not v.end_date and metadata.get('end_date'):
                v.end_date = parse_date(metadata['end_date'])
                
            v.save()
            
            # Create Question objects
            for q in parsed_questions:
                Question.objects.create(
                    vernehmlassung=v,
                    header=q['header'],
                    question_text=q['question_text'],
                    context=q['context'],
                    options=q['options'],
                    order=q['order']
                )
                
        return 200, {"message": f"Fragebogen erfolgreich eingelesen. {len(parsed_questions)} Fragen wurden importiert."}
    except Exception as e:
        return 400, {"message": f"Fehler beim Parsen der RTF-Datei: {str(e)}"}
    finally:
        # Clean up temporary file
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)


@vernehmlassung_router.post("/{id}/upload-csv", auth=session_auth, response={200: MessageSchema, 400: MessageSchema, 403: MessageSchema})
def upload_base_members(request, id: int, file: UploadedFile = File(...)):
    user = request.auth
    v = get_object_or_404(Vernehmlassung, id=id)
    
    if not user.is_admin:
        return 403, {"message": "Nur Administratoren können ausgeloste Mitglieder hochladen."}
        
    try:
        content = file.read().decode('utf-8')
        reader = csv.DictReader(io.StringIO(content))
        
        imported_count = 0
        with transaction.atomic():
            for row in reader:
                # Expect columns: email, first_name (optional), last_name (optional)
                email = row.get('email', '').strip().lower()
                if not email:
                    continue
                    
                first_name = row.get('first_name', '').strip()
                last_name = row.get('last_name', '').strip()
                
                # Check if random member is already linked to this vernehmlassung
                member, created = RandomBaseMember.objects.get_or_create(
                    vernehmlassung=v,
                    email=email,
                    defaults={
                        'first_name': first_name,
                        'last_name': last_name
                    }
                )
                if created:
                    imported_count += 1
                    
        return 200, {"message": f"Erfolgreich {imported_count} ausgeloste Mitglieder importiert."}
    except Exception as e:
        return 400, {"message": f"Fehler beim CSV-Import: {str(e)}"}


@vernehmlassung_router.put("/{id}/report", auth=session_auth, response={200: MessageSchema, 403: MessageSchema})
def update_report_summary(request, id: int, data: ReportSummarySchema):
    user = request.auth
    v = get_object_or_404(Vernehmlassung, id=id)
    
    # Permission check: Only Penholder or Admin
    if not (user.is_admin or v.penholder == user):
        return 403, {"message": "Keine Berechtigung."}
        
    v.report_summary = data.report_summary
    v.save()
    return 200, {"message": "Bericht erfolgreich aktualisiert."}

# --- QUESTIONS INTERACTION ENDPOINTS ---

@vernehmlassung_router.post("/questions/{id}/vote", auth=session_auth, response={200: MessageSchema, 400: MessageSchema, 403: MessageSchema})
def vote_on_question(request, id: int, data: VoteRequest):
    user = request.auth
    q = get_object_or_404(Question, id=id)
    v = q.vernehmlassung
    
    # Check if vernehmlassung is ongoing or if the user is the penholder/admin during preparation
    is_authorized_prep = (v.status == Vernehmlassung.Statuses.IN_PREPARATION and (user.is_admin or v.penholder == user))
    if v.status != Vernehmlassung.Statuses.ONGOING and not is_authorized_prep:
        return 403, {"message": "Abstimmung ist zur Zeit nicht möglich."}
        
    selection = data.selection.strip()
    if selection not in q.options:
        return 400, {"message": f"Ungültige Option. Zur Auswahl stehen: {', '.join(q.options)}"}
        
    # Save or update vote
    vote, created = Vote.objects.update_or_create(
        question=q,
        user=user,
        defaults={'selection': selection}
    )
    
    return 200, {"message": "Stimme erfolgreich abgegeben."}


@vernehmlassung_router.get("/questions/{id}/comments", auth=session_auth, response=List[CommentSchema])
def list_comments(request, id: int):
    q = get_object_or_404(Question, id=id)
    
    # Return all comments for the question
    comments = q.comments.select_related('user').order_by('created_at')
    result = []
    for c in comments:
        result.append({
            "id": c.id,
            "user_name": c.user.get_full_name() or c.user.username,
            "user_role": c.user.get_role_display(),
            "text": c.text,
            "created_at": c.created_at.strftime('%Y-%m-%d %H:%M')
        })
    return result


@vernehmlassung_router.post("/questions/{id}/comment", auth=session_auth, response={200: MessageSchema, 403: MessageSchema})
def add_comment(request, id: int, data: CommentRequest):
    user = request.auth
    q = get_object_or_404(Question, id=id)
    v = q.vernehmlassung
    
    # Check if vernehmlassung is ongoing or if the user is the penholder/admin during preparation
    is_authorized_prep = (v.status == Vernehmlassung.Statuses.IN_PREPARATION and (user.is_admin or v.penholder == user))
    if v.status != Vernehmlassung.Statuses.ONGOING and not is_authorized_prep:
        return 403, {"message": "Kommentieren ist zur Zeit nicht möglich."}
        
    Comment.objects.create(
        question=q,
        user=user,
        text=data.text.strip()
    )
    return 200, {"message": "Kommentar erfolgreich erfasst."}


@vernehmlassung_router.get("/questions/{id}/asked", auth=session_auth, response=List[QuestionAskSchema])
def list_asked_questions(request, id: int):
    q = get_object_or_404(Question, id=id)
    
    asked = q.asked_questions.select_related('user').order_by('created_at')
    result = []
    for a in asked:
        result.append({
            "id": a.id,
            "user_name": a.user.get_full_name() or a.user.username,
            "text": a.text,
            "answer": a.answer,
            "created_at": a.created_at.strftime('%Y-%m-%d %H:%M'),
            "answered_at": a.answered_at.strftime('%Y-%m-%d %H:%M') if a.answered_at else None
        })
    return result


@vernehmlassung_router.post("/questions/{id}/ask", auth=session_auth, response={200: MessageSchema, 403: MessageSchema})
def ask_question(request, id: int, data: AskRequest):
    user = request.auth
    q = get_object_or_404(Question, id=id)
    v = q.vernehmlassung
    
    if v.status != Vernehmlassung.Statuses.ONGOING:
        return 403, {"message": "Fragen stellen ist zur Zeit nicht möglich."}
        
    QuestionAsk.objects.create(
        question=q,
        user=user,
        text=data.text.strip()
    )
    return 200, {"message": "Frage an Penholder erfolgreich übermittelt."}


@vernehmlassung_router.post("/questions/ask/{id}/answer", auth=session_auth, response={200: MessageSchema, 403: MessageSchema})
def answer_question(request, id: int, data: AnswerRequest):
    user = request.auth
    qa = get_object_or_404(QuestionAsk, id=id)
    v = qa.question.vernehmlassung
    
    # Permission check: Only Penholder or Admin
    if not (user.is_admin or v.penholder == user):
        return 403, {"message": "Keine Berechtigung zur Beantwortung."}
        
    qa.answer = data.answer.strip()
    qa.answered_at = timezone.now()
    qa.save()
    return 200, {"message": "Frage erfolgreich beantwortet."}


@vernehmlassung_router.put("/questions/{id}/toggle-hot", auth=session_auth, response={200: MessageSchema, 403: MessageSchema})
def toggle_question_hot(request, id: int):
    user = request.auth
    q = get_object_or_404(Question, id=id)
    v = q.vernehmlassung
    
    # Permission check: Only Penholder or Admin
    if not (user.is_admin or v.penholder == user):
        return 403, {"message": "Keine Berechtigung."}
        
    q.is_hot = not q.is_hot
    q.save()
    
    status_str = "heiss" if q.is_hot else "normal"
    return 200, {"message": f"Frage wurde als {status_str} markiert."}


@vernehmlassung_router.post("/{id}/start", auth=session_auth, response={200: MessageSchema, 403: MessageSchema})
def start_vernehmlassung(request, id: int):
    user = request.auth
    v = get_object_or_404(Vernehmlassung, id=id)
    
    # Permission check: Only Penholder or Admin
    if not (user.is_admin or v.penholder == user):
        return 403, {"message": "Keine Berechtigung."}
        
    if v.status != Vernehmlassung.Statuses.IN_PREPARATION:
        return 403, {"message": "Vernehmlassung kann nur aus dem Status 'In Vorbereitung' gestartet werden."}
        
    v.status = Vernehmlassung.Statuses.ONGOING
    v.save()
    
    return 200, {"message": "Vernehmlassung erfolgreich gestartet."}


@vernehmlassung_router.post("/{id}/finalize", auth=session_auth, response={200: MessageSchema, 400: MessageSchema, 403: MessageSchema})
def finalize_vernehmlassung(request, id: int, data: FinalizeRequest):
    user = request.auth
    v = get_object_or_404(Vernehmlassung, id=id)
    
    # Permission check: Only Penholder or Admin
    if not (user.is_admin or v.penholder == user):
        return 403, {"message": "Keine Berechtigung."}
        
    q_ids = set(v.questions.values_list('id', flat=True))
    
    with transaction.atomic():
        for q_data in data.questions:
            if q_data.question_id not in q_ids:
                return 400, {"message": f"Ungültige Frage-ID: {q_data.question_id}"}
            q = Question.objects.get(id=q_data.question_id)
            q.final_answer = q_data.final_answer.strip()
            q.final_comment = q_data.final_comment.strip()
            q.save()
            
        v.final_response_thanks = (data.final_response_thanks or "").strip()
        v.status = Vernehmlassung.Statuses.COMPLETED
        v.save()
        
    return 200, {"message": "Vernehmlassung erfolgreich abgeschlossen."}

# Register Routers
api.add_router("/auth", auth_router)
api.add_router("/vernehmlassungen", vernehmlassung_router)
