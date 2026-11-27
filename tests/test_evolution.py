"""Tests de la progresión evolutiva: etapas, ramas y animación."""

from __future__ import annotations

from pathlib import Path

from petsec.pet.state import PetState
from petsec.pet.xp import (
    BRANCH_LEVEL,
    FINAL_LEVEL,
    FORM_ORDER,
    PATH_ANALYST,
    PATH_SENTINEL,
    STAGES,
    evaluate_achievements,
    evolution_message,
    form_for_level,
    form_title,
    level_for_xp,
    path_from_points,
    xp_for_level,
    xp_to_next_form,
)
from petsec.ui.widgets.pet import EVOLVE_FRAMES, SPRITES


def test_every_form_has_a_sprite() -> None:
    assert set(SPRITES) == set(FORM_ORDER)


def test_sprites_are_ascii_only() -> None:
    for frames in SPRITES.values():
        for frame in frames:
            assert "\n".join(frame).isascii()


def test_evolution_starts_as_an_egg() -> None:
    assert form_for_level(1) == "egg"
    assert form_for_level(2) == "egg"


def test_egg_cracks_before_hatching() -> None:
    assert form_for_level(3) == "cracked_egg"
    assert form_for_level(4) == "hatchling"
    assert form_for_level(5) == "juvenile"


def test_branch_depends_on_the_chosen_path() -> None:
    assert form_for_level(BRANCH_LEVEL, PATH_SENTINEL) == "sentinel"
    assert form_for_level(BRANCH_LEVEL, PATH_ANALYST) == "analyst"


def test_both_paths_converge_in_the_final_form() -> None:
    assert form_for_level(FINAL_LEVEL, PATH_SENTINEL) == "guardian"
    assert form_for_level(FINAL_LEVEL, PATH_ANALYST) == "guardian"


def test_path_from_points_prefers_the_majority_and_breaks_ties_to_sentinel() -> None:
    assert path_from_points({PATH_SENTINEL: 3, PATH_ANALYST: 1}) == PATH_SENTINEL
    assert path_from_points({PATH_SENTINEL: 1, PATH_ANALYST: 4}) == PATH_ANALYST
    assert path_from_points({PATH_SENTINEL: 2, PATH_ANALYST: 2}) == PATH_SENTINEL


def test_approving_devices_pushes_towards_sentinel() -> None:
    pet = PetState()
    pet.record_path_action("approve")
    pet.record_path_action("approve")
    assert pet.current_path() == PATH_SENTINEL


def test_talking_to_the_brain_pushes_towards_analyst() -> None:
    pet = PetState()
    pet.record_path_action("chat")
    pet.record_path_action("explanation")
    pet.record_path_action("report")
    assert pet.current_path() == PATH_ANALYST


def test_unknown_actions_do_not_change_the_path() -> None:
    pet = PetState()
    pet.record_path_action("mirar-la-pantalla")
    assert pet.path_points == {PATH_SENTINEL: 0, PATH_ANALYST: 0}


def test_sync_evolution_reports_the_new_form() -> None:
    pet = PetState()
    assert pet.sync_evolution() is None
    pet.xp = xp_for_level(3)
    assert pet.sync_evolution() == "cracked_egg"
    pet.xp = xp_for_level(4)
    assert pet.sync_evolution() == "hatchling"


def test_path_is_frozen_once_the_branch_stage_is_reached() -> None:
    pet = PetState()
    pet.record_path_action("approve")
    pet.xp = xp_for_level(BRANCH_LEVEL)
    pet.sync_evolution()
    assert pet.path_choice == PATH_SENTINEL
    assert pet.form == "sentinel"
    # Después de elegir ruta, cambiar de hábitos no la modifica.
    pet.record_path_action("chat")
    pet.record_path_action("chat")
    pet.xp = xp_for_level(FINAL_LEVEL)
    pet.sync_evolution()
    assert pet.path_choice == PATH_SENTINEL
    assert pet.form == "guardian"


def test_analyst_path_can_be_reached_behind_the_branch() -> None:
    pet = PetState()
    for _ in range(3):
        pet.record_path_action("chat")
    pet.xp = xp_for_level(BRANCH_LEVEL)
    pet.sync_evolution()
    assert pet.path_choice == PATH_ANALYST
    assert pet.form == "analyst"


def test_path_and_points_survive_a_reload(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    pet = PetState(xp=xp_for_level(7))
    pet.record_path_action("chat")
    pet.sync_evolution()
    pet.save(path)
    loaded = PetState.load(path)
    assert loaded.path_points[PATH_ANALYST] == 1
    assert loaded.path_choice == PATH_ANALYST
    assert loaded.form == "analyst"


def test_xp_to_next_form_points_at_the_next_stage() -> None:
    missing, total, title = xp_to_next_form(xp_for_level(1))
    assert title == "Huevo agrietado"
    assert total > 0
    assert missing <= total


def test_xp_to_next_form_at_the_last_stage_is_empty() -> None:
    missing, total, title = xp_to_next_form(xp_for_level(FINAL_LEVEL))
    assert (missing, total, title) == (0, 0, "")


def test_stages_are_ordered_and_cover_every_form() -> None:
    levels = [stage.level for stage in STAGES]
    assert levels == sorted(levels)
    covered = {form for stage in STAGES for form in stage.forms}
    assert covered == set(FORM_ORDER)


def test_evolution_message_names_both_forms() -> None:
    message = evolution_message("egg", "cracked_egg")
    assert "Huevo" in message
    assert "Huevo agrietado" in message


def test_crack_and_hatch_animations_exist() -> None:
    assert "cracked_egg" in EVOLVE_FRAMES
    assert "hatchling" in EVOLVE_FRAMES
    assert len(EVOLVE_FRAMES["cracked_egg"]) >= 2


def test_form_titles_are_human_readable() -> None:
    assert form_title("sentinel") == "Centinela"
    assert form_title("analyst") == "Analista"
    assert form_title("guardian") == "Guardián"


def test_level_and_form_stay_consistent_with_xp() -> None:
    pet = PetState(xp=xp_for_level(5))
    pet.sync_evolution()
    assert pet.level == level_for_xp(pet.xp)
    assert pet.form == "juvenile"


def test_hatching_achievement_unlocks_after_evolution() -> None:
    stats = {"level": 4, "form": "hatchling"}
    assert "hatched" in evaluate_achievements(stats)
    assert "hatched" not in evaluate_achievements({"level": 2, "form": "egg"})
