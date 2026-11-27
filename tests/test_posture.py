"""Tests del puntaje de postura de seguridad."""

from __future__ import annotations

from petsec.pet.posture import assess, grade_for, posture_lines


def _services(*risky: bool) -> list[dict]:
    out = []
    for index, has_risk in enumerate(risky):
        service = {"host": f"192.168.1.{index + 1}", "port": 445, "service": "smb"}
        if has_risk:
            service["risk"] = "SMB expuesto a la red"
        out.append(service)
    return out


def test_clean_network_scores_perfectly() -> None:
    posture = assess([{"host": "h", "port": 80, "service": "http"}], [{"ip": "h"}], [])
    assert posture.score == 100
    assert posture.grade == "óptima"
    assert posture.ok is True
    assert posture.findings == ()


def test_risky_service_lowers_the_score() -> None:
    posture = assess(_services(True), [], [])
    assert posture.score == 92
    assert posture.findings[0].code == "risky_service"
    assert posture.findings[0].penalty == 8


def test_unapproved_device_costs_more_than_a_risky_port() -> None:
    risky = assess(_services(True), [], [])
    intruder = assess([], [{"ip": "192.168.1.99", "approved": False}], [])
    assert intruder.score < risky.score


def test_penalty_per_kind_is_capped() -> None:
    posture = assess(_services(*([True] * 10)), [], [])
    assert posture.findings[0].penalty == 24
    assert posture.score == 76


def test_score_never_goes_below_zero() -> None:
    posture = assess(
        _services(*([True] * 10)),
        [{"ip": f"ip{i}", "approved": False} for i in range(10)],
        [{"kind": "service_down", "active": True} for _ in range(10)],
    )
    # 24 (riesgo) + 30 (sin aprobar) + 20 (caídos) = 74 puntos de penalización.
    assert posture.score == 26
    assert posture.grade == "crítica"
    assert posture.ok is False


def test_expired_certificate_costs_more_than_an_expiring_one() -> None:
    expiring = assess([], [], [{"kind": "cert_expiring", "active": True, "days_left": 5}])
    expired = assess([], [], [{"kind": "cert_expiring", "active": True, "days_left": -3}])
    assert expired.score < expiring.score


def test_inactive_alerts_do_not_count() -> None:
    posture = assess([], [], [{"kind": "service_down", "active": False}])
    assert posture.score == 100


def test_grade_scale() -> None:
    assert grade_for(100) == "óptima"
    assert grade_for(80) == "buena"
    assert grade_for(65) == "aceptable"
    assert grade_for(45) == "débil"
    assert grade_for(10) == "crítica"


def test_posture_lines_explain_the_score() -> None:
    lines = posture_lines(assess(_services(True), [], []))
    assert lines[0].startswith("postura: 92/100")
    assert "servicios con riesgo conocido" in lines[1]
