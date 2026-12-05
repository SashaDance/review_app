import random
from collections import defaultdict

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import LETTERS, ItemForm, UploadForm
from .models import Folder, ImportPreview, Item, Mode, StudyEntry, StudySession
from .workbooks import read_rows, template_response


def get_mode(mode):
    try:
        return Mode(mode)
    except ValueError:
        raise Http404 from None


def leaf_folder(slug):
    folder = get_object_or_404(Folder, pk=slug)
    if folder.children.exists():
        raise Http404
    return folder


def active_items(mode, folder):
    return Item.objects.filter(mode=mode, topic__folder=folder, archived=False)


def context(mode, folder=None, **extra):
    return {"mode": mode, "folder": folder, **extra}


@login_required
def home(request):
    return render(request, "review/home.html")


@login_required
def library(request, mode, slug=None):
    mode = get_mode(mode)
    folder = get_object_or_404(Folder, pk=slug) if slug else None
    if folder is None or folder.children.exists():
        folders = folder.children.all() if folder else Folder.objects.filter(parent=None)
        return render(request, "review/library.html", context(mode, folder, folders=folders, overview=True))

    active_topics = folder.topics.filter(active=True).order_by("code")
    topic = get_object_or_404(active_topics, pk=request.GET["topic"]) if request.GET.get("topic") else None
    topics = list(active_topics)
    items = active_items(mode, folder)
    if topic:
        items = items.filter(topic=topic)
    pending = StudySession.objects.filter(user=request.user, mode=mode, folder=folder, submitted=None).order_by("-pk").first()
    unrated = None
    if mode == Mode.CARDS:
        unrated = StudySession.objects.filter(
            user=request.user, mode=mode, folder=folder, submitted__isnull=False, entries__result__isnull=True
        ).order_by("-pk").first()
    return render(request, "review/library.html", context(
        mode, folder, topics=topics, topic=topic, pending=pending, unrated=unrated,
        items=Paginator(items.select_related("topic", "author").order_by("-pk"), 20).get_page(request.GET.get("page")),
        available=items.count(), edition=topics[0].edition if topics else "",
    ))


def editable_item(request, mode, folder, pk):
    item = get_object_or_404(active_items(mode, folder), pk=pk)
    if item.author_id != request.user.pk and not request.user.is_superuser:
        raise PermissionDenied
    return item


@login_required
def edit_item(request, mode, slug, pk=None):
    mode, folder = get_mode(mode), leaf_folder(slug)
    item = editable_item(request, mode, folder, pk) if pk else None
    initial = {**item.content, "topic_code": item.topic_id} if item else None
    form = ItemForm(mode, folder, request.POST if request.method == "POST" else None, initial=initial)
    if request.method == "POST" and form.is_valid():
        target = item or Item(mode=mode, author=request.user)
        target.topic = form.cleaned_data["topic_code"]
        target.content = form.content()
        target.signature = Item.make_signature(mode, target.topic_id, target.content)
        try:
            if item:
                updated = Item.objects.filter(pk=item.pk, archived=False).update(
                    topic=target.topic, content=target.content, signature=target.signature
                )
                if not updated:
                    raise Http404
            else:
                target.save()
        except IntegrityError:
            form.add_error(None, "This item already exists in the shared library.")
        else:
            messages.success(request, "Item updated." if item else "Item added to the shared library.")
            return redirect("folder", mode, slug)
    return render(request, "review/edit.html", context(mode, folder, form=form, item=item))


@login_required
@require_POST
def archive(request, mode, slug, pk):
    folder = leaf_folder(slug)
    item = editable_item(request, get_mode(mode), folder, pk)
    Item.objects.filter(pk=item.pk).update(archived=True)
    messages.success(request, "Item archived.")
    return redirect("folder", mode, slug)


@login_required
def workbook(request, mode, slug):
    return template_response(get_mode(mode), leaf_folder(slug))


@login_required
def import_items(request, mode, slug):
    mode, folder = get_mode(mode), leaf_folder(slug)
    form = UploadForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )
    preview, errors, rows, skipped = None, [], [], 0
    if request.method == "POST" and form.is_valid():
        try:
            rows, errors, skipped = read_rows(form.cleaned_data["workbook"], mode, folder)
        except ValueError as error:
            form.add_error("workbook", str(error))
        else:
            if rows and not errors:
                ImportPreview.objects.filter(user=request.user, folder=folder, mode=mode).delete()
                preview = ImportPreview.objects.create(user=request.user, folder=folder, mode=mode, rows=rows)
            elif not rows and not errors:
                form.add_error("workbook", "There are no new items to import.")
    return render(request, "review/import.html", context(
        mode, folder, form=form, preview=preview, errors=errors, rows=rows, skipped=skipped,
    ))


@login_required
@require_POST
@transaction.atomic
def confirm_import(request, mode, slug, pk):
    folder = leaf_folder(slug)
    preview = get_object_or_404(ImportPreview, pk=pk, user=request.user, folder=folder, mode=get_mode(mode))
    valid_topics = set(folder.topics.filter(active=True).values_list("pk", flat=True))
    existing = set(active_items(mode, folder).values_list("signature", flat=True))
    if any(row["topic_id"] not in valid_topics for row in preview.rows):
        preview.delete()
        messages.error(request, "The topic catalog changed. Download a fresh template and try again.")
        return redirect("import", mode, slug)
    added = Item.objects.bulk_create([
        Item(mode=mode, author=request.user, **row)
        for row in preview.rows if row["signature"] not in existing
    ])
    preview.delete()
    messages.success(request, f"Imported {len(added)} new items.")
    return redirect("folder", mode, slug)


@login_required
@require_POST
@transaction.atomic
def start(request, mode, slug):
    mode, folder = get_mode(mode), leaf_folder(slug)
    items = active_items(mode, folder).select_related("topic")
    topic = request.POST.get("topic")
    if topic:
        get_object_or_404(folder.topics.filter(active=True), pk=topic)
        items = items.filter(topic_id=topic)
    choices = list(items)
    try:
        size = int(request.POST.get("size", ""))
        sample = random.sample(choices, size) if size > 0 else []
        if not sample:
            raise ValueError
    except ValueError:
        messages.error(request, "Choose an item count within the available range.")
        url = redirect("folder", mode, slug)
        if topic:
            url["Location"] += f"?topic={topic}"
        return url
    study = StudySession.objects.create(user=request.user, mode=mode, folder=folder)
    StudyEntry.objects.bulk_create([
        StudyEntry(session=study, item=item, position=index, snapshot=item.snapshot())
        for index, item in enumerate(sample)
    ])
    return redirect("study", study.pk)


def choices(snapshot):
    return [(letter, snapshot[f"option_{letter.lower()}"]) for letter in LETTERS]


@login_required
@never_cache
def study(request, pk):
    session = get_object_or_404(StudySession, pk=pk, user=request.user)
    if session.submitted:
        return redirect("results", pk)
    entry = session.entries.get(position=session.position)
    total = session.entries.count()
    options = choices(entry.snapshot) if session.mode == Mode.QUESTIONS else []
    return render(request, "review/study.html", context(
        Mode(session.mode), session.folder, study=session, entry=entry, total=total,
        options=options, prompt=entry.snapshot.get("question", entry.snapshot.get("front")),
        last=entry.position + 1 == total,
    ))


@login_required
@require_POST
@transaction.atomic
def study_step(request, pk):
    session = get_object_or_404(StudySession, pk=pk, user=request.user)
    if session.submitted:
        return redirect("results", pk)
    if request.POST.get("position") != str(session.position):
        return redirect("study", pk)
    entry = session.entries.get(position=session.position)
    step = request.POST.get("step")
    if step not in {"back", "next", "submit"}:
        return HttpResponseBadRequest("Unknown study action.")
    if session.mode == Mode.QUESTIONS:
        answer = request.POST.get("answer", "")
        if answer and answer not in tuple(LETTERS):
            return HttpResponseBadRequest("Choose a valid answer.")
        if answer:
            entry.answer = answer
            entry.save(update_fields=["answer"])
        elif step != "back":
            messages.error(request, "Choose an answer before continuing.")
            return redirect("study", pk)
    if step == "back":
        session.position = max(session.position - 1, 0)
    elif step == "next":
        session.position = min(session.position + 1, session.entries.count() - 1)
    else:
        entries = list(session.entries.all())
        if session.position != len(entries) - 1:
            return redirect("study", pk)
        if session.mode == Mode.QUESTIONS:
            now = timezone.now()
            for item in entries:
                if not item.answer:
                    session.position = item.position
                    session.save(update_fields=["position"])
                    messages.error(request, "Answer each question before submitting.")
                    return redirect("study", pk)
                item.result = item.answer == item.snapshot["correct_option"]
                item.rated_at = now
            StudyEntry.objects.bulk_update(entries, ["result", "rated_at"])
        session.submitted = timezone.now()
        session.save(update_fields=["submitted"])
        return redirect("results", pk)
    session.save(update_fields=["position"])
    return redirect("study", pk)


@login_required
@never_cache
def results(request, pk):
    session = get_object_or_404(StudySession, pk=pk, user=request.user)
    if not session.submitted:
        return redirect("study", pk)
    entries = list(session.entries.all())
    if session.mode == Mode.QUESTIONS:
        for entry in entries:
            options = dict(choices(entry.snapshot))
            entry.correct_text = options[entry.snapshot["correct_option"]]
            entry.answer_text = options[entry.answer]
    return render(request, "review/results.html", context(
        Mode(session.mode), session.folder, study=session, entries=entries,
        successes=sum(entry.result is True for entry in entries),
        rated=sum(entry.result is not None for entry in entries),
    ))


@login_required
@require_POST
def rate(request, pk, entry_pk):
    entry = get_object_or_404(StudyEntry, pk=entry_pk, session_id=pk, session__user=request.user,
                              session__mode=Mode.CARDS, session__submitted__isnull=False)
    rating = request.POST.get("rating")
    if rating not in {"yes", "no"}:
        return HttpResponseBadRequest("Choose a valid rating.")
    StudyEntry.objects.filter(pk=entry.pk, result__isnull=True).update(result=rating == "yes", rated_at=timezone.now())
    return redirect(f"{reverse('results', args=[pk])}#entry-{entry.pk}")


def metrics(total, outcomes):
    reviewed = len(outcomes)
    successes = sum(outcomes)
    return {"total": total, "reviewed": reviewed, "successes": successes,
            "rate": round(100 * successes / reviewed) if reviewed else None}


@login_required
@never_cache
def progress(request, slug=None):
    selected = get_object_or_404(Folder, pk=slug) if slug else None
    folders = list(Folder.objects.all())
    by_folder = defaultdict(list)
    for folder in folders:
        by_folder[folder.parent_id].append(folder)

    totals = defaultdict(int)
    outcomes = defaultdict(list)
    latest = {}
    entries = StudyEntry.objects.filter(
        session__user=request.user, session__submitted__isnull=False, result__isnull=False, item__archived=False
    ).order_by("-rated_at", "-pk")
    for entry in entries:
        latest.setdefault(entry.item_id, entry)
    for item in Item.objects.filter(archived=False).select_related("topic__folder"):
        topic = item.topic
        keys = [topic.code, topic.folder_id]
        if topic.folder.parent_id:
            keys.append(topic.folder.parent_id)
        entry = latest.get(item.pk)
        for key in keys:
            totals[key, item.mode] += 1
            if entry and entry.snapshot["signature"] == item.signature:
                outcomes[key, item.mode].append(entry.result)

    def report(key, name, folder_url=None, topic=None):
        return {"name": name, "folder": folder_url,
                "source": f"{topic.source}#page={topic.page}" if topic else "",
                "edition": topic.edition if topic else "", "modes": [
            {"label": label, **metrics(totals[key, mode], outcomes[key, mode])}
            for mode, label in [(Mode.CARDS, "Recall"), (Mode.QUESTIONS, "Accuracy")]
        ]}

    if selected is None or by_folder[selected.pk]:
        summaries = [report(folder.pk, folder.name, folder.pk) for folder in by_folder[slug]]
    else:
        summaries = [
            report(topic.pk, topic.name, topic=topic)
            for topic in selected.topics.filter(active=True).order_by("code")
        ]
    overall = report(selected.pk, selected.name) if selected else None
    priorities, strengths = [], []
    if selected and not by_folder[selected.pk]:
        for index, label in enumerate(["Recall", "Accuracy"]):
            observed = [row for row in summaries if row["modes"][index]["rate"] is not None]
            if observed:
                lowest = min(row["modes"][index]["rate"] for row in observed)
                highest = max(row["modes"][index]["rate"] for row in observed)
                if lowest < 100:
                    priorities.append((label, lowest, [row["name"] for row in observed if row["modes"][index]["rate"] == lowest]))
                if highest > lowest or highest == 100:
                    strengths.append((label, highest, [row["name"] for row in observed if row["modes"][index]["rate"] == highest]))
    history = StudySession.objects.filter(user=request.user, submitted__isnull=False)
    if selected:
        history = history.filter(folder__in=by_folder[selected.pk] or [selected])
    return render(request, "review/progress.html", {
        "folder": selected, "summaries": summaries, "overall": overall,
        "priorities": priorities, "strengths": strengths,
        "is_leaf": selected is not None and not by_folder[selected.pk],
        "history": Paginator(history.select_related("folder").order_by("-submitted", "-pk"), 10)
        .get_page(request.GET.get("page")),
    })
