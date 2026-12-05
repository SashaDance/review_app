from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from .models import Folder, ImportPreview, Item, Mode, StudyEntry, StudySession, Topic


class ReviewFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        accounts = get_user_model().objects
        cls.author = accounts.create_user("author")
        cls.member = accounts.create_user("member")
        cls.organizer = accounts.create_superuser("organizer")
        cls.folder = "general-education"
        cls.topic = "GE-02"

    def setUp(self):
        self.client.force_login(self.author)

    def route(self, name, mode=Mode.CARDS, *args):
        return reverse(name, args=[mode, self.folder, *args])

    def add_card(self, front="Ano ang wika?", back="Sistema ng komunikasyon."):
        response = self.client.post(self.route("add"), {
            "topic_code": self.topic, "front": front, "back": back,
        })
        self.assertRedirects(response, self.route("folder"))
        return Item.objects.get(content__front=front)

    def add_question(self):
        response = self.client.post(self.route("add", Mode.QUESTIONS), {
            "topic_code": self.topic, "question": "Alin ang halimbawa ng pormal na wika?",
            "option_a": "Sulat sa tanggapan", "option_b": "Usapang barkada",
            "option_c": "Biruan", "option_d": "Balbal",
            "correct_option": "A", "rationale": "Ang sulat sa tanggapan ay pormal.",
        })
        self.assertRedirects(response, self.route("folder", Mode.QUESTIONS))
        return Item.objects.get(mode=Mode.QUESTIONS)

    def start(self, mode=Mode.CARDS, size=1, **fields):
        response = self.client.post(self.route("start", mode), {"size": size, **fields})
        session = StudySession.objects.latest("pk")
        self.assertRedirects(response, reverse("study", args=[session.pk]))
        return session

    def step(self, session, position, step, **data):
        return self.client.post(reverse("study-step", args=[session.pk]), {
            "position": position, "step": step, **data,
        })

    def upload(self, mode, rows):
        response = self.client.get(self.route("workbook", mode))
        workbook = load_workbook(BytesIO(b"".join(response.streaming_content)))
        self.assertIn(self.topic, {row[0].value for row in workbook["Topic codes"].iter_rows()})
        self.assertEqual(workbook["Items"].freeze_panes, "B2")
        for row in rows:
            workbook["Items"].append(row)
        file = BytesIO()
        workbook.save(file)
        return self.client.post(self.route("import", mode), {
            "workbook": SimpleUploadedFile("review.xlsx", file.getvalue()),
        })

    def test_blueprint_and_folder_navigation(self):
        self.assertEqual(Folder.objects.get(pk="majoring").children.count(), 5)
        self.assertEqual(Topic.objects.count(), 99)
        self.assertContains(self.client.get(reverse("home")), "Practice Questions")
        self.assertContains(self.client.get(reverse("folder", args=[Mode.CARDS, "majoring"])), "General Science")
        self.assertContains(self.client.get(reverse("folder-progress", args=["professional-education"])), "2022 Secondary")
        self.assertEqual(self.client.get(reverse("add", args=[Mode.CARDS, "majoring"])).status_code, 404)
        response = self.client.post(self.route("add"), {"topic_code": "ENG-01", "front": "Front", "back": "Back"})
        self.assertContains(response, "Select a valid choice")

    def test_shared_library_permissions_and_private_study(self):
        card = self.add_card()
        session = self.start()
        self.client.force_login(self.member)
        self.assertContains(self.client.get(self.route("folder")), card.content["front"])
        self.assertEqual(self.client.get(self.route("edit", Mode.CARDS, card.pk)).status_code, 403)
        self.assertEqual(self.client.post(self.route("archive", Mode.CARDS, card.pk)).status_code, 403)
        self.assertEqual(self.client.get(reverse("study", args=[session.pk])).status_code, 404)
        outsider = self.client.get(reverse("folder-progress", args=[self.folder]))
        self.assertContains(outsider, "Unstudied")
        self.client.force_login(self.organizer)
        self.assertEqual(self.client.get(self.route("edit", Mode.CARDS, card.pk)).status_code, 200)
        self.assertEqual(self.client.get(reverse("study", args=[session.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("admin:auth_user_add")).status_code, 200)

    def test_flashcard_session_reveal_rating_and_history(self):
        self.add_card()
        card = self.add_card("Ikalawang tanong", "Mahalagang sagot")
        session = self.start(size=2, topic=self.topic)
        entries = list(session.entries.all())
        self.assertEqual(len({entry.item_id for entry in entries}), 2)
        study_url = reverse("study", args=[session.pk])
        results_url = reverse("results", args=[session.pk])
        self.assertRedirects(self.client.get(results_url), study_url)
        self.assertNotContains(self.client.get(study_url), entries[0].snapshot["back"])
        self.step(session, 0, "next")
        self.assertContains(self.client.get(study_url), entries[1].snapshot["front"])
        self.assertNotContains(self.client.get(study_url), entries[1].snapshot["back"])
        self.assertRedirects(self.step(session, 1, "submit"), results_url)
        self.assertContains(self.client.get(results_url), card.content["back"])
        rate = reverse("rate", args=[session.pk, entries[0].pk])
        self.client.post(rate, {"rating": "yes"})
        self.client.post(rate, {"rating": "no"})
        entries[0].refresh_from_db()
        self.assertTrue(entries[0].result)
        self.assertContains(self.client.get(reverse("folder-progress", args=[self.folder])), "1 of 2 covered")
        self.client.post(self.route("archive", Mode.CARDS, card.pk))
        self.assertNotContains(self.client.get(self.route("folder")), card.content["front"])
        self.assertContains(self.client.get(results_url), card.content["back"])
        self.assertContains(self.client.get(reverse("progress")), results_url)

    def test_question_submission_preserves_answers_and_is_idempotent(self):
        question = self.add_question()
        session = self.start(Mode.QUESTIONS)
        study_url = reverse("study", args=[session.pk])
        self.assertNotContains(self.client.get(study_url), question.content["rationale"])
        self.assertRedirects(self.step(session, 0, "submit"), study_url)
        result_url = reverse("results", args=[session.pk])
        self.assertRedirects(self.step(session, 0, "submit", answer="A"), result_url)
        self.assertContains(self.client.get(result_url), "1 of 1 correct")
        self.assertRedirects(self.step(session, 0, "submit", answer="B"), result_url)
        self.assertEqual(StudyEntry.objects.get(session=session).answer, "A")
        self.assertContains(self.client.get(result_url), question.content["rationale"])
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(result_url).status_code, 404)
        self.assertNotContains(self.client.get(reverse("progress")), result_url)

    def test_questions_can_be_revisited_before_submission(self):
        self.add_question()
        data = {
            "topic_code": self.topic, "question": "Ikalawang tanong?", "option_a": "Oo",
            "option_b": "Hindi", "option_c": "Marahil", "option_d": "Wala", "correct_option": "B",
        }
        self.assertRedirects(self.client.post(self.route("add", Mode.QUESTIONS), data), self.route("folder", Mode.QUESTIONS))
        session = self.start(Mode.QUESTIONS, size=2)
        self.step(session, 0, "next", answer="D")
        self.step(session, 1, "back", answer="C")
        active = self.client.get(reverse("study", args=[session.pk]))
        self.assertContains(active, 'value="D" checked')
        self.step(session, 0, "next", answer="A")
        self.step(session, 1, "submit", answer="B")
        self.assertEqual(list(session.entries.values_list("answer", flat=True)), ["A", "B"])

    def test_excel_preview_duplicate_and_corrected_import(self):
        card = [self.topic, "Talinghaga", "Di-tuwirang pagpapahayag."]
        invalid = self.upload(Mode.CARDS, [card, ["ENG-01", "Mali", "Hindi tugma"]])
        self.assertContains(invalid, "Row 3")
        self.assertFalse(ImportPreview.objects.exists())
        self.assertFalse(Item.objects.exists())
        # The blank row in the workbook is ignored.
        good = self.upload(Mode.CARDS, [card, [None, None, None], card])
        self.assertContains(good, "1 duplicates skipped")
        preview = ImportPreview.objects.get()
        confirm = self.route("confirm-import", Mode.CARDS, preview.pk)
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(confirm).status_code, 404)
        self.client.force_login(self.author)
        self.assertRedirects(self.client.post(confirm), self.route("folder"))
        self.assertEqual(self.client.post(confirm).status_code, 404)
        self.assertContains(self.client.get(self.route("folder")), "Talinghaga")
        self.assertContains(self.upload(Mode.CARDS, [card]), "There are no new items to import.")

    def test_excel_question_format_and_validation(self):
        row = [self.topic, "Kailan?", "Ngayon", "Bukas", "Kahapon", "Sa susunod", "B", "Isang paliwanag."]
        self.assertContains(self.upload(Mode.QUESTIONS, [row]), "Import 1 item")
        preview = ImportPreview.objects.get()
        self.assertRedirects(
            self.client.post(self.route("confirm-import", Mode.QUESTIONS, preview.pk)),
            self.route("folder", Mode.QUESTIONS),
        )
        self.assertEqual(Item.objects.get().content["rationale"], "Isang paliwanag.")
        row[6] = "E"
        self.assertContains(self.upload(Mode.QUESTIONS, [row]), "Row 2")

    def test_empty_folder_and_session_size(self):
        response = self.client.get(self.route("folder"))
        self.assertContains(response, "No items here yet")
        self.client.post(self.route("start"), {"size": 1})
        self.assertFalse(StudySession.objects.exists())
        self.add_card()
        self.client.post(self.route("start"), {"size": 2})
        self.assertFalse(StudySession.objects.exists())
