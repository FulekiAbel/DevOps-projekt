from datetime import datetime, time

from django import forms
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone

from planner.models import (
    AvailabilityException,
    Course,
    PlannerSettings,
    Task,
    User,
    WeeklyAvailabilityRule,
)


class RegistrationForm(forms.Form):
    email = forms.EmailField(label="E-mail-cím")
    password = forms.CharField(label="Jelszó", widget=forms.PasswordInput)

    def clean_password(self):
        password = self.cleaned_data["password"]
        validate_password(password, User(email=self.cleaned_data.get("email", "")))
        return password


class PasswordChangeForm(forms.Form):
    old_password = forms.CharField(label="Jelenlegi jelszó", widget=forms.PasswordInput)
    new_password = forms.CharField(label="Új jelszó", widget=forms.PasswordInput)

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_old_password(self):
        password = self.cleaned_data["old_password"]
        if not self.user.check_password(password):
            raise forms.ValidationError("A jelenlegi jelszó nem megfelelő.")
        return password

    def clean_new_password(self):
        password = self.cleaned_data["new_password"]
        validate_password(password, self.user)
        return password


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ["name"]
        labels = {"name": "Tantárgy neve"}


class TaskForm(forms.ModelForm):
    accepted_estimate_minutes = forms.IntegerField(
        label="Jóváhagyott becslés (perc, üresen automatikus)",
        required=False,
        min_value=25,
        max_value=2147483647,
        widget=forms.NumberInput(attrs={"min": 25, "max": 2147483647}),
    )

    class Meta:
        model = Task
        fields = [
            "course",
            "title",
            "kind",
            "difficulty",
            "quantity",
            "due_date",
            "due_time",
            "accepted_estimate_minutes",
        ]
        labels = {
            "course": "Tantárgy",
            "title": "Feladat neve",
            "kind": "Típus",
            "difficulty": "Nehézség",
            "quantity": "Terjedelem",
            "due_date": "Határidő",
            "due_time": "Határidő időpontja (nem kötelező)",
        }
        widgets = {
            "due_date": forms.DateInput(attrs={"type": "date"}),
            "due_time": forms.TimeInput(attrs={"type": "time"}),
        }

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.filter(owner=owner, archived=False)
        self.fields["quantity"].min_value = 1
        self.fields["accepted_estimate_minutes"].required = False

    def clean_due_date(self):
        due_date = self.cleaned_data["due_date"]
        if due_date < timezone.localdate() and (
            self.instance.pk is None or due_date != self.instance.due_date
        ):
            raise forms.ValidationError("A határidő nem lehet múltbeli.")
        return due_date

    def clean(self):
        cleaned = super().clean()
        due_date = cleaned.get("due_date")
        if due_date is None or "due_time" not in cleaned:
            return cleaned
        due_time = cleaned["due_time"] or time.max
        deadline_changed = self.instance.pk is None or (
            due_date != self.instance.due_date or cleaned["due_time"] != self.instance.due_time
        )
        deadline = timezone.make_aware(
            datetime.combine(due_date, due_time),
            timezone.get_current_timezone(),
        )
        if deadline_changed and deadline <= timezone.now():
            self.add_error("due_time", "A határidő nem lehet múltbeli.")
        return cleaned


class PlannerSettingsForm(forms.ModelForm):
    class Meta:
        model = PlannerSettings
        fields = ["weekly_target_minutes", "daily_max_minutes", "block_minutes"]
        labels = {
            "weekly_target_minutes": "Heti cél (perc)",
            "daily_max_minutes": "Napi maximum (perc)",
            "block_minutes": "Tanulási blokk (perc)",
        }

    def clean_block_minutes(self):
        value = self.cleaned_data["block_minutes"]
        if value < 25 or value > 120 or value % 5:
            raise forms.ValidationError("25–120 perc közötti érték, 5 perces lépésekben.")
        return value


class WeeklyAvailabilityForm(forms.ModelForm):
    class Meta:
        model = WeeklyAvailabilityRule
        fields = ["weekday", "start_time", "end_time"]
        labels = {
            "weekday": "A hét napja",
            "start_time": "Kezdés",
            "end_time": "Befejezés",
        }

    def __init__(self, *args, owner, **kwargs):
        self.owner = owner
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        if (
            cleaned.get("start_time")
            and cleaned.get("end_time")
            and cleaned["end_time"] <= cleaned["start_time"]
        ):
            self.add_error("end_time", "A befejezés legyen a kezdés után.")
        if (
            cleaned.get("weekday") is not None
            and cleaned.get("start_time")
            and cleaned.get("end_time")
        ):
            overlap = WeeklyAvailabilityRule.objects.filter(
                owner=self.owner,
                weekday=cleaned["weekday"],
                start_time__lt=cleaned["end_time"],
                end_time__gt=cleaned["start_time"],
            )
            if overlap.exists():
                self.add_error(None, "Az idősáv átfed egy már rögzített heti elérhetőséggel.")
        return cleaned


class AvailabilityExceptionForm(forms.ModelForm):
    class Meta:
        model = AvailabilityException
        fields = ["date", "is_closed", "start_time", "end_time"]
        labels = {
            "date": "Dátum",
            "is_closed": "Egész nap zárva",
            "start_time": "Kezdés (nyitott kivételnél)",
            "end_time": "Befejezés (nyitott kivételnél)",
        }
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
        }

    def __init__(self, *args, owner, **kwargs):
        self.owner = owner
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        date = cleaned.get("date")
        closed = cleaned.get("is_closed")
        start = cleaned.get("start_time")
        end = cleaned.get("end_time")
        if date and date < timezone.localdate():
            self.add_error("date", "A kivétel dátuma nem lehet múltbeli.")
        if closed and (start or end):
            self.add_error(None, "Zárt naphoz ne adj meg időpontot.")
        if not closed and (not start or not end or end <= start):
            self.add_error(None, "Nyitott kivételnél érvényes kezdő- és záróidő szükséges.")
        if date and not closed and start and end and end > start:
            if AvailabilityException.objects.filter(
                owner=self.owner, date=date, is_closed=True
            ).exists():
                self.add_error("date", "Ezen a napon már egész napos zárás van.")
            overlap = AvailabilityException.objects.filter(
                owner=self.owner,
                date=date,
                is_closed=False,
                start_time__lt=end,
                end_time__gt=start,
            )
            if overlap.exists():
                self.add_error(None, "A kivétel átfed egy már rögzített idősávval.")
        if (
            date
            and closed
            and AvailabilityException.objects.filter(owner=self.owner, date=date).exists()
        ):
            self.add_error("date", "Erre a napra már van kivétel; előbb töröld az idősávot.")
        return cleaned
