"""Damage bonus and name readings on staging-compatible shared references."""

from django.urls import reverse
from rest_framework.test import APITestCase

from accounts.character_models import CharacterSheet, CharacterSheet6th, CharacterSheet7th
from accounts.models import CustomUser
from accounts.share_serializers import SharedCharacterSheetSerializer


class SharedCharacterReferenceTests(APITestCase):
    def setUp(self):
        self.owner = CustomUser.objects.create_user(username="reference-owner", email="reference@example.test")

    def create_character(self, edition, value):
        sheet = CharacterSheet.objects.create(user=self.owner, edition=edition, access_scope="link")
        model = CharacterSheet6th if edition == "6th" else CharacterSheet7th
        return model.objects.create(
            character_sheet=sheet,
            name="参照確認用の探索者",
            name_kana="さんしょうかくにんようのたんさくしゃ",
            age=25,
            str_value=value,
            con_value=value,
            pow_value=value,
            dex_value=value,
            app_value=value,
            siz_value=value,
            int_value=value,
            edu_value=value,
        )

    def test_shared_damage_bonus_matches_the_owner_detail(self):
        for edition, value, expected in (("6th", 14, "+1D4"), ("7th", 60, "+0"), ("7th", 40, "-1")):
            with self.subTest(edition=edition, value=value):
                sheet = self.create_character(edition, value).character_sheet
                self.client.force_authenticate(self.owner)
                owner = self.client.get(f"/api/accounts/character-sheets/{sheet.pk}/")
                self.assertEqual(owner.status_code, 200)
                self.assertEqual(owner.json()[f"character_{edition}"]["damage_bonus"], expected)
                self.client.force_authenticate(user=None)
                shared = self.client.get(reverse("shared-character-detail", kwargs={"token": str(sheet.share_token)}))
                self.assertEqual(shared.status_code, 200)
                self.assertEqual(shared.json()["damage_bonus"], expected)
                self.assertNotIn("secret_ho_info", shared.json())
                self.assertNotIn("mental_disorder", shared.json())

    def test_reference_shows_reading_above_the_name_when_set(self):
        for edition, value in (("6th", 14), ("7th", 60)):
            with self.subTest(edition=edition):
                detail = self.create_character(edition, value)
                reference = reverse(
                    "fixed-shared-character-view", kwargs={"share_token": detail.character_sheet.share_token}
                )
                self.assertContains(self.client.get(reference), f"<rt>{detail.name_kana}</rt>", html=True)

                detail.name_kana = ""
                detail.save(update_fields=["name_kana"])
                self.assertNotContains(self.client.get(reference), "<rt>")

    def test_missing_edition_detail_has_no_damage_bonus(self):
        for edition in ("6th", "7th"):
            with self.subTest(edition=edition):
                character = CharacterSheet.objects.create(user=self.owner, edition=edition)
                self.assertIsNone(SharedCharacterSheetSerializer().get_damage_bonus(character))
