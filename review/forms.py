from django import forms

from .models import Mode, Topic

LETTERS = "ABCD"
CARD_FIELDS = ("front", "back")
QUESTION_FIELDS = ("question", "option_a", "option_b", "option_c", "option_d", "correct_option", "rationale")


def text_field(label, *, required=True, short=False):
    return forms.CharField(
        label=label, required=required, max_length=4000,
        widget=forms.TextInput if short else forms.Textarea(attrs={"rows": 3}),
    )


class ItemForm(forms.Form):
    topic_code = forms.ModelChoiceField(label="TOS topic", queryset=Topic.objects.none())

    def __init__(self, mode, folder, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["topic_code"].queryset = folder.topics.filter(active=True).order_by("code")
        if mode == Mode.CARDS:
            self.fields.update(front=text_field("Front"), back=text_field("Back"))
        else:
            self.fields["question"] = text_field("Question")
            for letter in LETTERS:
                self.fields[f"option_{letter.lower()}"] = text_field(f"Choice {letter}", short=True)
            self.fields["correct_option"] = forms.ChoiceField(
                label="Correct choice", choices=[("", "Choose an answer"), *((letter, letter) for letter in LETTERS)]
            )
            self.fields["rationale"] = text_field("Rationale (optional)", required=False)

    def content(self):
        return {key: self.cleaned_data[key] for key in self.fields if key != "topic_code"}

    def clean(self):
        cleaned = super().clean()
        if all(key in cleaned for key in QUESTION_FIELDS):
            choices = [cleaned[f"option_{letter.lower()}"].casefold() for letter in LETTERS]
            if len(set(choices)) != len(choices):
                raise forms.ValidationError("Enter four distinct choices.")
        return cleaned


class UploadForm(forms.Form):
    workbook = forms.FileField(label="Excel workbook", widget=forms.ClearableFileInput(attrs={"accept": ".xlsx"}))

    def clean_workbook(self):
        workbook = self.cleaned_data["workbook"]
        if not workbook.name.lower().endswith(".xlsx") or workbook.size > 2 * 1024 * 1024:
            raise forms.ValidationError("Choose an .xlsx workbook up to 2 MB.")
        return workbook
