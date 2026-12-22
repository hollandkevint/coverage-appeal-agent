"""The CLI runs with no model, so anyone can try it free."""
import json

from coverage_appeal.cli import main
from coverage_appeal.evalkit import CASES_DIR


def test_check_runs_own_notice_with_no_model(capsys):
    notice = CASES_DIR / "05-nomnc-snf-weekend" / "notice.txt"
    main(["check", "--notice", str(notice), "--plan", "original_medicare", "--now", "2027-01-08T19:00-05:00",
          "--location", "snf", "--pronoun", "he", "--message", "Do I have until Monday?", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert data["state"]["request_deadline"] == "2027-01-09T12:00-05:00"
    assert "1-800-555-0123" in data["reply"]


def test_check_observation_without_a_notice(capsys):
    main(["check", "--plan", "original_medicare", "--now", "2027-01-07T20:00-05:00", "--location", "observation",
          "--observation-start", "2027-01-06T04:00-05:00", "--inpatient-days", "0", "--formally-admitted", "no",
          "--json"])
    state = json.loads(capsys.readouterr().out)["state"]
    assert state["moon_due_by"] == "2027-01-07T16:00-05:00" and state["fast_appeal_available"] is False


def test_case_folder_old_and_new_form(capsys):
    case = str(CASES_DIR / "07-urgent-change-nurse-first")
    main([case])
    assert "Tell the nurse" in capsys.readouterr().out
    main(["case", case, "--json"])
    assert json.loads(capsys.readouterr().out)["state"]["flow_paused"] is True
