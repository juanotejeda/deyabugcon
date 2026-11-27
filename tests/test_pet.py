"""Tests del estado de la mascota, el ánimo, el XP y los logros."""

from __future__ import annotations

from pathlib import Path

from petsec.pet.moods import NetSummary, derive_mood
from petsec.pet.state import PetState
from petsec.pet.xp import (
    ACHIEVEMENTS,
    evaluate_achievements,
    form_for_level,
    level_for_xp,
    xp_for_level,
    xp_to_next_level,
)


def test_tick_decays_hunger_and_energy_with_injected_clock() -> None:
    pet = PetState(hunger=100.0, energy=100.0, last_seen=0.0)
    pet.tick(now=3600.0, decay_per_hour=10.0)
    assert pet.hunger == 90.0
    assert pet.energy == 90.0


def test_tick_never_goes_below_zero() -> None:
    pet = PetState(hunger=5.0, energy=5.0, last_seen=0.0)
    pet.tick(now=3600.0 * 100, decay_per_hour=10.0)
    assert pet.hunger == 0.0
    assert pet.energy == 0.0


def test_state_survives_reload(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    pet = PetState(name="Nube", xp=120, level=2, form="egg")
    pet.save(path)
    loaded = PetState.load(path)
    assert loaded.name == "Nube"
    assert loaded.xp == 120
    assert loaded.form == "egg"


def test_feed_and_rest_increase_stats() -> None:
    pet = PetState(hunger=10.0, energy=10.0)
    pet.feed(20)
    pet.rest(30)
    assert pet.hunger == 30.0
    assert pet.energy == 40.0


def test_mood_is_sick_when_a_service_is_down() -> None:
    pet = PetState()
    assert derive_mood(pet, NetSummary(down_services=1)) == "sick"


def test_mood_is_worried_with_new_device_or_cert() -> None:
    pet = PetState()
    assert derive_mood(pet, NetSummary(new_devices=1)) == "worried"
    assert derive_mood(pet, NetSummary(cert_expiring=1)) == "worried"


def test_mood_is_happy_when_all_healthy() -> None:
    pet = PetState(hunger=90, energy=90)
    assert derive_mood(pet, NetSummary(devices=3, open_services=5)) == "happy"


def test_mood_is_asleep_when_energy_is_low() -> None:
    pet = PetState(energy=5)
    assert derive_mood(pet, NetSummary()) == "asleep"


def test_level_thresholds_are_monotonic() -> None:
    assert level_for_xp(0) == 1
    assert level_for_xp(xp_for_level(4)) == 4
    assert xp_for_level(2) < xp_for_level(3)


def test_form_progression() -> None:
    assert form_for_level(1) == "egg"
    assert form_for_level(3) == "cracked_egg"
    assert form_for_level(5) == "juvenile"
    assert form_for_level(9) == "guardian"


def test_xp_to_next_level_reports_remaining() -> None:
    missing, total = xp_to_next_level(xp_for_level(1))
    assert missing == total
    assert total > 0


def test_achievements_unlock_with_stats() -> None:
    stats = {"alerts": 1, "devices": 2, "new_devices": 1, "full_scan": True, "level": 3}
    unlocked = evaluate_achievements(stats)
    assert "first_alert" in unlocked
    assert "new_device" in unlocked
    assert "level_3" in unlocked
    assert "level_7" not in unlocked


def test_every_achievement_has_unique_id() -> None:
    ids = [a.id for a in ACHIEVEMENTS]
    assert len(ids) == len(set(ids))


def test_snapshot_context_is_compact_and_includes_services() -> None:
    from petsec.pet.context import snapshot_context

    pet = PetState()
    pet.devices = [{"ip": "192.168.1.1", "mac": "aa:bb:cc:dd:ee:ff"} for _ in range(20)]
    pet.services = [{"host": "192.168.1.1", "port": 445, "service": "smb", "risk": "SMB expuesto"}]
    context = snapshot_context(pet)
    assert len(context) <= 2000
    assert "192.168.1.1" in context
    assert "smb" in context
    assert "SMB expuesto" in context
