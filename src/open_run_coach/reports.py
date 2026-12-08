# Author: Thiago Rondon
"""Feedback and period reviews. Missing data remains explicitly unknown."""

from datetime import timedelta

from .data import CoachError, digest
from .engine import day


def debrief(activity, *, rpe, pain, fatigue, sleep_hours=None, notes=""):
    if isinstance(rpe, bool) or not isinstance(rpe, int) or not 1 <= rpe <= 10:
        raise CoachError("RPE must be an integer from 1 to 10.")
    if pain not in ("none", "mild", "moderate", "severe"):
        raise CoachError("Pain must be none/mild/moderate/severe.")
    if fatigue not in ("fresh", "tired", "exhausted"):
        raise CoachError("Fatigue must be fresh/tired/exhausted.")
    if sleep_hours is not None and not 0 <= sleep_hours <= 24:
        raise CoachError("Sleep hours must be between 0 and 24.")
    if len(notes) > 2000:
        raise CoachError("Notes are limited to 2000 characters.")
    decision, reason = (
        "maintain",
        "No automatic intensity increase; review consistency and recovery.",
    )
    if rpe >= 8 or fatigue == "exhausted" or (sleep_hours is not None and sleep_hours < 6):
        decision, reason = "reduce", "For 7 days, reduce easy volume 20% and omit quality sessions."
    if pain != "none":
        decision, reason = (
            "pause",
            "Pain reported: stop automatic prescriptions; assess before resuming.",
        )
    feedback = {
        "activity_id": activity["id"],
        "date": activity["date"],
        "rpe": rpe,
        "pain": pain,
        "fatigue": fatigue,
        "sleep_hours": sleep_hours,
        "notes": notes,
        "session_rpe_load": round(activity["duration_s"] / 60 * rpe, 2),
        "decision": decision,
        "reason": reason,
        "lap_comparison": activity.get("lap_comparison", []),
        "limitations": [
            "Session RPE is descriptive load, not an injury risk score.",
            "No automatic pace recalibration from a single activity.",
        ],
    }
    feedback["id"] = "f-" + digest(feedback)
    return feedback


def review(planned, activities, feedback, *, as_of, days=30):
    if not 1 <= days <= 366:
        raise CoachError("Review days must be between 1 and 366.")
    end = day(as_of)
    start = end - timedelta(days=days - 1)

    def in_period(item):
        return start <= day(item["date"]) <= end

    ps, acts, fs = (list(filter(in_period, rows)) for rows in (planned, activities, feedback))
    matched = {a.get("workout_id") for a in acts if a.get("workout_id")}
    planned_ids = {p["id"] for p in ps}
    weeks = {}
    for a in acts:
        d = day(a["date"])
        week = (d - timedelta(days=d.weekday())).isoformat()
        weeks[week] = round(weeks.get(week, 0) + a["distance_m"] / 1000, 3)
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "activities": len(acts),
        "planned_due": len(ps),
        "matched_workouts": len(matched & planned_ids),
        "adherence": round(len(matched & planned_ids) / len(ps), 3) if ps else None,
        "distance_km": round(sum(a["distance_m"] for a in acts) / 1000, 3),
        "timer_minutes": round(sum(a["duration_s"] for a in acts) / 60, 2),
        "longest_m": max((a["distance_m"] for a in acts), default=None),
        "weekly_km": dict(sorted(weeks.items())),
        "feedback_count": len(fs),
        "session_rpe_load": round(sum(f["session_rpe_load"] for f in fs), 2),
        "limitations": [
            "Adherence means manually linked completed sessions, not pace compliance.",
            "No physiological improvement claim from unmatched terrain, weather or effort.",
            "Missing imports are unknown completion, not proof that a workout was skipped.",
        ],
    }


ANSWERS = {
    "pace": {
        "answer_pt": "As faixas de pace são estimativas a partir de um 5 km dos últimos 90 dias. Leve: referência +60 a +120 s/km; tiros: -10 a +10 s/km. Não são limiares medidos. Sem referência recente, só treinos leves sem alvo de pace, em esforço de conversa.",
        "answer_en": "Pace bands are heuristics from a 5k within 90 days: easy +60 to +120 s/km; intervals -10 to +10 s/km. They are not measured thresholds. Without a recent reference, only easy open-target sessions are available.",
        "evidence": ["HIIT-2017"],
    },
    "recovery": {
        "answer_pt": "Registre RPE, dor, cansaço e sono após correr. RPE >=8, exaustão ou sono <6 h reduzem a carga leve em 20% por 7 dias e retiram intensidade. Dor pausa prescrições. Esses limites são heurísticas conservadoras.",
        "answer_en": "Record RPE, pain, fatigue and sleep. RPE >=8, exhaustion or sleep <6h reduces easy volume 20% for 7 days and removes intensity. Pain pauses prescriptions. These cutoffs are conservative heuristics.",
        "evidence": ["FOSTER-2001"],
    },
    "intervals": {
        "answer_pt": "Tiros combinam esforço e recuperação. O MVP limita a uma sessão de qualidade em 7 dias e exige referência recente de 5 km; iniciantes usam corrida leve/caminhada. Não são sprints máximos.",
        "answer_en": "Intervals combine work and recovery. MVP allows one quality session per 7 days with a recent 5k; beginners use easy/run-walk sessions. These are not all-out sprints.",
        "evidence": ["HIIT-2017", "SEILER-2006"],
    },
    "garmin": {
        "answer_pt": "Exporte FIT Workout ou use a integração oficial opcional com o calendário. Execute garmin status; a ativação exige aplicação aprovada e contrato conferido no portal. Veja docs/garmin-connect.md. O USB continua disponível em GARMIN/NewFiles.",
        "answer_en": "Export a FIT Workout or use the optional official calendar connector. Run garmin status; live publishing requires approval and a portal-verified contract. See docs/garmin-connect.md. USB to GARMIN/NewFiles remains available.",
        "evidence": [],
    },
    "privacy": {
        "answer_pt": "Perfil e histórico ficam fora do repositório em ORC_HOME ou ~/.local/share/open-run-coach. O núcleo é offline; comandos Garmin transferem dados somente quando acionados. Ao fornecer dados a uma IA, valem as condições desse serviço. Os arquivos locais não são criptografados.",
        "answer_en": "Profile/history live outside the repository in ORC_HOME or ~/.local/share/open-run-coach. The core is offline; explicit Garmin commands transfer data when invoked. Sharing with an AI is subject to that service's terms. Local files are not encrypted.",
        "evidence": [],
    },
}


def ask(question):
    q = question.lower()
    aliases = {
        "pace": ("pace", "ritmo", "devagar", "slow"),
        "recovery": ("recovery", "recuper", "sono", "sleep", "dor", "cansa"),
        "intervals": ("interval", "tiro"),
        "garmin": ("garmin", "usb", "fit"),
        "privacy": ("privacy", "privaci", "dados", "data"),
    }
    topic = next((t for t, keys in aliases.items() if any(k in q for k in keys)), None)
    if topic is None:
        return {
            "topic": None,
            "supported_topics": list(ANSWERS),
            "answer_pt": "O modo local responde tópicos limitados. Escolha pace, recovery, intervals, garmin ou privacy; uma IA com a skill pode conduzir a conversa.",
        }
    return {"topic": topic, **ANSWERS[topic], "rule_type": "coach_heuristic"}
