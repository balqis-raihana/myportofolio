import datetime
import os
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core import serializers
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from main.models import Experience, Coursework
from main.forms import ExperienceForm, CourseworkForm


def is_editor(user):
    return user.is_authenticated and (user.is_superuser or user.groups.filter(name="Editor").exists())


def show_main(request):
    last_login = request.COOKIES.get('last_login', 'Belum ada sesi login / Cookie tidak ditemukan')
    education_list = [
        {
            "period": "2025 — Present",
            "institution": "Universitas Indonesia",
            "degree": "Undergraduate of Information Systems",
        },
        {
            "period": "2022 — 2025",
            "institution": "SMA Negeri 13 Jakarta",
            "degree": "High School Diploma",
        },
    ]

    interests_list = [
        {
            "title": "Auditing",
            "description": (
                "As someone who loves administrative work, I am naturally drawn to the world of auditing, "
                "considering I am an IS student: IT auditing. There is something deeply satisfying about "
                "ensuring that IT systems are accurate and that organizations are operating efficiently "
                "and ethically."
            ),
        },
        {
            "title": "Marine Sciences",
            "description": (
                "I'm an island girl at heart, well at least when I'm on vacation. I'm deeply interested in "
                "marine sciences and hope to contribute to ocean conservation with IS."
            ),
        },
        {
            "title": "Business",
            "description": (
                "Although I realize I am not in business major entirely, I have always been interested "
                "in the world of business, management, and how technology can be used to improve business "
                "processes."
            ),
        },
        {
            "title": "Story-Heavy Games",
            "description": (
                "Unrelated to any of my jobs, I really enjoy playing story-heavy games, such as Subnautica, "
                "Red Dead Redemption 2, and other major AAA games."
            ),
        },
    ]

    context = {
        "name": "Balqis Raihana",
        "npm": "2506625981",
        "study_program": "Information Systems (Undergraduate)",
        "bio": (
            """A highly flexible generalist who enjoys taking on different kinds of work, especially 
            roles that involve organizing, coordinating, and solving day-to-day problems. I enjoy being 
            someone people can come to with questions, which is why I particularly value my experiences 
            in teaching and administrative roles. Alongside this, I am developing my interest in Data 
            Science and analytical problem-solving, with the long-term goal of exploring IT Audit at the 
            intersection of technology, data, processes, and business."""
        ),
        "last_login": last_login,
        "education_list": education_list,
        "interests_list": interests_list,
        "coursework_list": Coursework.objects.all(),
    }
    return render(request, "index.html", context)


def show_experience(request):
    title_query = request.GET.get("title", "").strip()
    category_query = request.GET.get("category", "").strip().lower()

    context = {
        "name": "Balqis Raihana",
        "title_query": title_query,
        "category_query": category_query,
        "coursework_list": Coursework.objects.all(),
        "is_editor": is_editor(request.user),
        "form": ExperienceForm(),
    }
    return render(request, "experience.html", context)


def is_authorized_crud(request):
    secret = os.getenv("CRUD_SECRET_KEY")
    if not secret:
        return True

    header_secret = request.headers.get("X-CRUD-Secret") or request.META.get("HTTP_X_CRUD_SECRET")
    if header_secret == secret:
        return True

    form_secret = request.POST.get("crud_password", "").strip()
    if form_secret == secret:
        return True

    return False


@login_required(login_url="/login/")
def create_experience(request):
    if not request.user.is_superuser:
        raise PermissionDenied

    form = ExperienceForm(request.POST or None)

    if request.method == "POST":
        if not is_authorized_crud(request):
            form.is_valid()
            form.add_error("crud_password", "Invalid or missing secret key! You are not authorized to perform this action.")
            messages.error(request, "Authorization failed: Invalid secret key.")
        elif form.is_valid():
            form.save()
            messages.success(request, "New experience successfully added!")
            return redirect("main:show_experience")

    context = {
        "name": "Balqis Raihana",
        "form": form,
        "coursework_list": Coursework.objects.all(),
    }
    return render(request, "experience_form.html", context)


@require_POST
def create_experience_ajax(request):
    if not request.user.is_superuser:
        return JsonResponse(
            {"message": "Hanya pemilik portofolio yang dapat menambahkan pengalaman."},
            status=403,
        )
    form = ExperienceForm(request.POST)
    if form.is_valid():
        experience = form.save()
        return JsonResponse(
            {"message": "Pengalaman berhasil ditambahkan.", "pk": str(experience.id)},
            status=201,
        )
    return JsonResponse({"errors": form.errors.get_json_data()}, status=400)


@login_required(login_url="/login/")
def edit_experience(request, experience_id):
    if not is_editor(request.user):
        raise PermissionDenied

    experience = get_object_or_404(Experience, pk=experience_id)
    form = ExperienceForm(request.POST or None, instance=experience)

    if request.method == "POST":
        if not is_authorized_crud(request):
            form.is_valid()
            form.add_error("crud_password", "Invalid or missing secret key! You are not authorized to perform this action.")
            messages.error(request, "Authorization failed: Invalid secret key.")
        elif form.is_valid():
            form.save()
            messages.success(request, "Experience successfully updated!")
            return redirect("main:show_experience")

    context = {
        "name": "Balqis Raihana",
        "form": form,
        "experience": experience,
        "is_edit": True,
        "coursework_list": Coursework.objects.all(),
    }
    return render(request, "experience_form.html", context)


def get_experience_json(request):
    title_query = request.GET.get("title", "").strip()
    category_query = request.GET.get("category", "").strip().lower()
    experiences = Experience.objects.prefetch_related('starred_by').all().order_by("-started_at")

    if title_query:
        experiences = experiences.filter(title__icontains=title_query)
    if category_query and category_query != "all":
        experiences = experiences.filter(category=category_query)

    # Konstruksi data JSON secara manual agar bisa menyisipkan logika Star
    data = []
    for exp in experiences:
        starred_users = exp.starred_by.all()
        is_starred = request.user in starred_users if request.user.is_authenticated else False
        starred_by_names = ", ".join([u.username for u in starred_users])
        data.append({
            "pk": str(exp.id),
            "fields": {
                "title": exp.title,
                "company": exp.company,
                "description": exp.description,
                "category": exp.category,
                "category_display": exp.get_category_display(),
                "thumbnail": exp.thumbnail,
                "started_at": exp.started_at.isoformat() if exp.started_at else None,
                "started_at_display": exp.started_at.strftime("%b %Y") if exp.started_at else "",
                "ended_at": exp.ended_at.isoformat() if exp.ended_at else None,
                "ended_at_display": exp.ended_at.strftime("%b %Y") if exp.ended_at else "",
                "is_ongoing": exp.is_ongoing,
                "star_count": starred_users.count(),
                "is_starred": is_starred,
                "starred_by_names": starred_by_names,
                "starred_by": [[u.username] for u in starred_users],
            }
        })
    return JsonResponse(data, safe=False)



@login_required(login_url="/login/")
def delete_experience(request, experience_id):
    if not request.user.is_superuser:
        raise PermissionDenied

    experience = get_object_or_404(Experience, pk=experience_id)

    if request.method == "POST":
        if not is_authorized_crud(request):
            messages.error(request, "Authorization failed: Invalid secret key!")
            return redirect("main:show_experience")
        experience.delete()
        messages.success(request, "Experience successfully deleted!")
        return redirect("main:show_experience")

    return redirect("main:show_experience")


@login_required(login_url="/login/")
def toggle_star(request, experience_id):
    experience = get_object_or_404(Experience, pk=experience_id)

    if request.method == "POST":
        if request.user in experience.starred_by.all():
            experience.starred_by.remove(request.user)
        else:
            experience.starred_by.add(request.user)

    return redirect("main:show_experience")


def get_coursework_json(request):
    search_query = request.GET.get("search", "").strip() or request.GET.get("name", "").strip()
    category_query = request.GET.get("category", "").strip()
    courseworks = Coursework.objects.all().order_by("name")

    if search_query:
        courseworks = courseworks.filter(name__icontains=search_query)
    if category_query and category_query != "all":
        courseworks = courseworks.filter(category__icontains=category_query)

    data = []
    for cw in courseworks:
        data.append({
            "pk": str(cw.id),
            "fields": {
                "name": cw.name,
                "category": cw.category,
                "description": cw.description,
                "credits": cw.credits,
                "journal": cw.journal,
            }
        })
    return JsonResponse(data, safe=False)


@require_POST
def create_coursework_ajax(request):
    if not request.user.is_superuser:
        return JsonResponse(
            {"message": "Hanya pemilik portofolio yang dapat menambahkan mata kuliah."},
            status=403,
        )
    form = CourseworkForm(request.POST)
    if form.is_valid():
        coursework = form.save()
        return JsonResponse(
            {"message": "Mata kuliah berhasil ditambahkan.", "pk": str(coursework.id)},
            status=201,
        )
    return JsonResponse({"errors": form.errors.get_json_data()}, status=400)


def show_coursework(request):
    category_query = request.GET.get("category", "").strip()
    search_query = request.GET.get("search", "").strip() or request.GET.get("name", "").strip()
    coursework_list = Coursework.objects.all().order_by("name")
    if search_query:
        coursework_list = coursework_list.filter(name__icontains=search_query)
    if category_query and category_query != "all":
        coursework_list = coursework_list.filter(category__icontains=category_query)

    context = {
        "name": "Balqis Raihana",
        "coursework_list": coursework_list,
        "category_query": category_query,
        "search_query": search_query,
        "is_editor": is_editor(request.user),
        "form": CourseworkForm(),
    }
    return render(request, "coursework.html", context)


@login_required(login_url="/login/")
def create_coursework(request):
    if not request.user.is_superuser:
        raise PermissionDenied

    form = CourseworkForm(request.POST or None)

    if request.method == "POST":
        if not is_authorized_crud(request):
            form.is_valid()
            form.add_error("crud_password", "Invalid or missing secret key! You are not authorized to perform this action.")
            messages.error(request, "Authorization failed: Invalid secret key.")
        elif form.is_valid():
            form.save()
            messages.success(request, "New coursework successfully added!")
            return redirect("main:show_coursework")

    context = {
        "name": "Balqis Raihana",
        "form": form,
        "coursework_list": Coursework.objects.all(),
    }
    return render(request, "coursework_form.html", context)


@login_required(login_url="/login/")
def edit_coursework(request, coursework_id):
    if not is_editor(request.user):
        raise PermissionDenied

    coursework = get_object_or_404(Coursework, pk=coursework_id)
    form = CourseworkForm(request.POST or None, instance=coursework)

    if request.method == "POST":
        if not is_authorized_crud(request):
            form.is_valid()
            form.add_error("crud_password", "Invalid or missing secret key! You are not authorized to perform this action.")
            messages.error(request, "Authorization failed: Invalid secret key.")
        elif form.is_valid():
            form.save()
            messages.success(request, "Coursework successfully updated!")
            return redirect("main:show_coursework")

    context = {
        "name": "Balqis Raihana",
        "form": form,
        "coursework": coursework,
        "is_edit": True,
        "coursework_list": Coursework.objects.all(),
    }
    return render(request, "coursework_form.html", context)


@login_required(login_url="/login/")
def delete_coursework(request, coursework_id):
    if not request.user.is_superuser:
        raise PermissionDenied

    coursework = get_object_or_404(Coursework, pk=coursework_id)

    if request.method == "POST":
        if not is_authorized_crud(request):
            messages.error(request, "Authorization failed: Invalid secret key!")
            return redirect("main:show_coursework")
        coursework.delete()
        messages.success(request, "Coursework successfully deleted!")
        return redirect("main:show_coursework")

    return redirect("main:show_coursework")


def get_course_journal_images(course):
    coursework_img_dir = os.path.join(settings.BASE_DIR, "static", "img", "coursework")
    if not os.path.exists(coursework_img_dir):
        return []

    pk_str = str(course.id)
    slug_name = slugify(course.name)

    allowed_exts = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"}
    found_images = []

    # 1. Check folder matching pk or slug
    folder_candidates = [
        os.path.join(coursework_img_dir, pk_str),
        os.path.join(coursework_img_dir, slug_name),
    ]
    for folder in folder_candidates:
        if os.path.isdir(folder):
            folder_name = os.path.basename(folder)
            for fname in sorted(os.listdir(folder)):
                ext = os.path.splitext(fname)[1].lower()
                if ext in allowed_exts:
                    found_images.append({
                        "url": f"/static/img/coursework/{folder_name}/{fname}",
                        "caption": os.path.splitext(fname)[0].replace("-", " ").replace("_", " ").title(),
                    })
            if found_images:
                return found_images

    # 2. Check files directly in static/img/coursework starting with slug or pk
    for fname in sorted(os.listdir(coursework_img_dir)):
        fpath = os.path.join(coursework_img_dir, fname)
        if os.path.isfile(fpath):
            ext = os.path.splitext(fname)[1].lower()
            if ext in allowed_exts:
                name_without_ext = os.path.splitext(fname)[0]
                if name_without_ext.startswith(slug_name) or name_without_ext.startswith(pk_str):
                    caption = name_without_ext.replace(slug_name, "").replace(pk_str, "").strip("-_")
                    found_images.append({
                        "url": f"/static/img/coursework/{fname}",
                        "caption": caption.replace("-", " ").replace("_", " ").title() or course.name,
                    })

    return found_images


def show_coursework_detail(request, pk):
    course = get_object_or_404(Coursework, pk=pk)
    journal_images = get_course_journal_images(course)
    context = {
        "name": "Balqis Raihana",
        "course": course,
        "coursework_list": Coursework.objects.all(),
        "journal_images": journal_images,
        "is_editor": is_editor(request.user),
    }
    return render(request, "coursework_detail.html", context)


def register(request):
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Akun berhasil dibuat. Silakan login.")
        return redirect("main:login")
    context = {
        "name": "Balqis Raihana",
        "form": form,
    }
    return render(request, "register.html", context)


def login_user(request):
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        login(request, user)
        response = redirect("main:show_main")
        response.set_cookie('last_login', datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        return response
    context = {
        "name": "Balqis Raihana",
        "form": form,
    }
    return render(request, "login.html", context)


def logout_user(request):
    logout(request)
    response = redirect("main:show_main")
    response.delete_cookie('last_login')
    return response

