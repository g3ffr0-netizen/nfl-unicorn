"""Pure-Python NRL Betting (0.10x Kelly) and SuperCoach NRL Squad/Round Planner engine.

UI-agnostic and resilient to missing, empty, NaN/Inf, or division-by-zero inputs.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

MARKET_TYPES = (
    "H2H",
    "Line / Handicap",
    "Total Points",
    "Anytime Try Scorer",
    "First Try Scorer",
    "Same Game Multi",
    "Other",
)

BET_STATUSES = ("Pending", "Won", "Lost", "Void")

SC_POSITIONS = ("HOK", "FRF", "2RF", "HLF", "CTR", "FLB")

NRL_TEAMS = (
    "Broncos",
    "Bulldogs",
    "Cowboys",
    "Dolphins",
    "Dragons",
    "Eels",
    "Knights",
    "Panthers",
    "Rabbitohs",
    "Raiders",
    "Roosters",
    "Sea Eagles",
    "Sharks",
    "Storm",
    "Tigers",
    "Titans",
    "Warriors",
)

DEFAULT_SALARY_CAP = 11_700_000
DEFAULT_STATE_FILE = Path(__file__).resolve().parent / ".nrl_supercoach_state.json"

SAMPLE_SC_SQUAD: List[Dict[str, Any]] = [
    {"position": "HOK", "player": "Harry Grant", "team": "Storm", "price": 740000, "breakeven": 62, "projected": 74, "bye_rounds": "12,15", "role": ""},
    {"position": "FRF", "player": "Payne Haas", "team": "Broncos", "price": 780000, "breakeven": 68, "projected": 78, "bye_rounds": "12,18", "role": "VC"},
    {"position": "FRF", "player": "Addin Fonua-Blake", "team": "Sharks", "price": 690000, "breakeven": 59, "projected": 66, "bye_rounds": "13,16", "role": ""},
    {"position": "2RF", "player": "Isaah Yeo", "team": "Panthers", "price": 710000, "breakeven": 60, "projected": 70, "bye_rounds": "12,15", "role": ""},
    {"position": "2RF", "player": "Angus Crichton", "team": "Roosters", "price": 730000, "breakeven": 65, "projected": 72, "bye_rounds": "13,17", "role": ""},
    {"position": "2RF", "player": "Eliesa Katoa", "team": "Storm", "price": 660000, "breakeven": 54, "projected": 68, "bye_rounds": "12,15", "role": ""},
    {"position": "HLF", "player": "Nathan Cleary", "team": "Panthers", "price": 860000, "breakeven": 76, "projected": 88, "bye_rounds": "12,15", "role": "C"},
    {"position": "HLF", "player": "Nicho Hynes", "team": "Sharks", "price": 760000, "breakeven": 70, "projected": 75, "bye_rounds": "13,16", "role": ""},
    {"position": "CTR", "player": "Stephen Crichton", "team": "Bulldogs", "price": 640000, "breakeven": 52, "projected": 63, "bye_rounds": "14,17", "role": ""},
    {"position": "CTR", "player": "Herbie Farnworth", "team": "Dolphins", "price": 650000, "breakeven": 55, "projected": 64, "bye_rounds": "13,18", "role": ""},
    {"position": "CTR", "player": "Valentine Holmes", "team": "Dragons", "price": 610000, "breakeven": 49, "projected": 58, "bye_rounds": "14,16", "role": ""},
    {"position": "CTR", "player": "Bradman Best", "team": "Knights", "price": 590000, "breakeven": 46, "projected": 57, "bye_rounds": "12,17", "role": ""},
    {"position": "FLB", "player": "Kalyn Ponga", "team": "Knights", "price": 790000, "breakeven": 64, "projected": 80, "bye_rounds": "12,17", "role": ""},
    {"position": "FLB", "player": "Scott Drinkwater", "team": "Cowboys", "price": 720000, "breakeven": 58, "projected": 71, "bye_rounds": "13,16", "role": ""},
]


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None or isinstance(value, bool):
        return default
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    return num if math.isfinite(num) else default


def _safe_int(value: Any, default: int = 0) -> int:
    return int(round(_safe_float(value, float(default))))


def parse_bye_rounds(raw: Any) -> set[int]:
    """Parse comma/space-separated bye rounds (e.g. '12, 15' or [12, 15]) into a set of ints."""
    if raw is None:
        return set()
    if isinstance(raw, (list, tuple, set)):
        out = set()
        for item in raw:
            n = _safe_int(item, -1)
            if 1 <= n <= 27:
                out.add(n)
        return out
    out = set()
    for tok in str(raw).replace(";", ",").replace(" ", ",").split(","):
        tok = tok.strip()
        if tok.isdigit():
            n = int(tok)
            if 1 <= n <= 27:
                out.add(n)
    return out


# ---------------------------------------------------------------------------
# 1. NRL Betting Calculator & Ledger
# ---------------------------------------------------------------------------

def calculate_bet_metrics(
    decimal_odds: Any,
    win_prob_pct: Any,
    *,
    bankroll: Any = 1000.0,
    kelly_fraction: Any = 0.10,
    max_bet_pct: Any = 2.0,
    max_bet_dollar: Any = None,
    min_edge_pct: Any = 0.0,
    stake_override: Any = None,
) -> Dict[str, Any]:
    """Compute implied probability, fair odds, Edge%, EV%, and capped fractional Kelly stake.

    Defaults to conservative 0.10x Kelly with a max-bet cap (% of bankroll and optional $ cap)
    and $0.00 recommended stake whenever EV% <= min_edge_pct or inputs are invalid.
    """
    odds = _safe_float(decimal_odds, float("nan"))
    prob_pct = _safe_float(win_prob_pct, float("nan"))
    bank = max(0.0, _safe_float(bankroll, 0.0))
    k_frac = max(0.0, _safe_float(kelly_fraction, 0.10))
    cap_pct = max(0.0, _safe_float(max_bet_pct, 2.0))
    min_ev = _safe_float(min_edge_pct, 0.0)
    cap_dollar = _safe_float(max_bet_dollar, float("nan")) if max_bet_dollar is not None else float("nan")
    override = _safe_float(stake_override, 0.0) if stake_override is not None else 0.0

    invalid_res = {
        "valid": False,
        "implied_prob_pct": 0.0,
        "fair_odds": 0.0,
        "edge_pct": 0.0,
        "ev_pct": 0.0,
        "full_kelly_pct": 0.0,
        "rec_stake_pct": 0.0,
        "rec_stake": 0.0,
        "final_stake": round(max(0.0, override), 2),
        "capped": False,
        "is_plus_ev": False,
    }
    if not (math.isfinite(odds) and odds > 1.0 and math.isfinite(prob_pct) and 0.0 < prob_pct < 100.0):
        return invalid_res

    p = prob_pct / 100.0
    implied_p = 1.0 / odds
    implied_prob_pct = implied_p * 100.0
    fair_odds = 1.0 / p
    edge_pct = (p - implied_p) * 100.0
    ev = (p * odds) - 1.0
    ev_pct = ev * 100.0

    b = odds - 1.0
    full_kelly = max(0.0, ((b * p) - (1.0 - p)) / b) if b > 1e-9 else 0.0
    is_plus_ev = ev_pct > min_ev and edge_pct > 0.0

    rec_stake = 0.0
    rec_stake_pct = 0.0
    capped = False
    if is_plus_ev and bank > 0.0 and k_frac > 0.0:
        raw_frac = full_kelly * k_frac
        pct_cap_frac = cap_pct / 100.0
        eff_max_dollar = bank * pct_cap_frac
        if math.isfinite(cap_dollar) and cap_dollar > 0.0:
            eff_max_dollar = min(eff_max_dollar, cap_dollar)
        raw_dollar = bank * raw_frac
        if raw_dollar > eff_max_dollar:
            rec_stake = round(eff_max_dollar, 2)
            capped = True
        else:
            rec_stake = round(raw_dollar, 2)
        rec_stake_pct = (rec_stake / bank) * 100.0 if bank > 0.0 else 0.0

    final_stake = round(override, 2) if override > 0.0 else rec_stake
    return {
        "valid": True,
        "implied_prob_pct": round(implied_prob_pct, 2),
        "fair_odds": round(fair_odds, 2),
        "edge_pct": round(edge_pct, 2),
        "ev_pct": round(ev_pct, 2),
        "full_kelly_pct": round(full_kelly * 100.0, 2),
        "rec_stake_pct": round(rec_stake_pct, 2),
        "rec_stake": rec_stake,
        "final_stake": final_stake,
        "capped": capped,
        "is_plus_ev": is_plus_ev,
    }


def settle_bet_pnl(stake: Any, decimal_odds: Any, status: str) -> float:
    """Return realized profit/loss for a bet row."""
    st_val = max(0.0, _safe_float(stake, 0.0))
    odds = _safe_float(decimal_odds, 0.0)
    norm_status = str(status or "Pending").strip().title()
    if norm_status == "Won" and odds > 1.0:
        return round(st_val * (odds - 1.0), 2)
    if norm_status == "Lost":
        return round(-st_val, 2)
    return 0.0


def summarize_bets(bets: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate P&L, ROI, hit rate, and exposure across a slate of NRL bets."""
    total_bets = len(bets)
    pending = won = lost = void = 0
    settled_staked = 0.0
    pending_exposure = 0.0
    realized_pnl = 0.0
    ev_vals: List[float] = []

    for bet in bets:
        status = str(bet.get("status", "Pending")).strip().title()
        stake = max(0.0, _safe_float(bet.get("stake"), 0.0))
        odds = _safe_float(bet.get("odds"), 0.0)
        ev_v = _safe_float(bet.get("ev_pct"), float("nan"))
        if math.isfinite(ev_v):
            ev_vals.append(ev_v)

        if status == "Won":
            won += 1
            settled_staked += stake
            realized_pnl += settle_bet_pnl(stake, odds, status)
        elif status == "Lost":
            lost += 1
            settled_staked += stake
            realized_pnl += settle_bet_pnl(stake, odds, status)
        elif status == "Void":
            void += 1
        else:
            pending += 1
            pending_exposure += stake

    decided = won + lost
    roi_pct = (realized_pnl / settled_staked * 100.0) if settled_staked > 0.0 else 0.0
    hit_rate_pct = (won / decided * 100.0) if decided > 0 else 0.0
    avg_ev_pct = (sum(ev_vals) / len(ev_vals)) if ev_vals else 0.0

    return {
        "total_bets": total_bets,
        "pending_count": pending,
        "won_count": won,
        "lost_count": lost,
        "void_count": void,
        "settled_staked": round(settled_staked, 2),
        "pending_exposure": round(pending_exposure, 2),
        "realized_pnl": round(realized_pnl, 2),
        "roi_pct": round(roi_pct, 2),
        "hit_rate_pct": round(hit_rate_pct, 1),
        "avg_ev_pct": round(avg_ev_pct, 2),
    }


# ---------------------------------------------------------------------------
# 2. SuperCoach NRL Squad & Round Planner
# ---------------------------------------------------------------------------

def summarize_squad(
    squad: Sequence[Dict[str, Any]],
    *,
    current_round: int = 1,
    salary_cap: int = DEFAULT_SALARY_CAP,
) -> Dict[str, Any]:
    """Compute squad salary cap, projected round points (with C/VC doubling), and bye coverage."""
    cur_rnd = max(1, _safe_int(current_round, 1))
    cap = max(0, _safe_int(salary_cap, DEFAULT_SALARY_CAP))

    total_value = 0
    playing_count = 0
    bye_count = 0
    base_points = 0.0
    pos_counts: Dict[str, int] = {pos: 0 for pos in SC_POSITIONS}

    captain: Optional[Dict[str, Any]] = None
    vice_captain: Optional[Dict[str, Any]] = None
    price_risers: List[str] = []

    for row in squad:
        name = str(row.get("player") or "").strip()
        if not name:
            continue
        pos = str(row.get("position") or "").strip().upper()
        if pos in pos_counts:
            pos_counts[pos] += 1
        price = max(0, _safe_int(row.get("price"), 0))
        be = _safe_float(row.get("breakeven"), 0.0)
        proj = max(0.0, _safe_float(row.get("projected"), 0.0))
        byes = parse_bye_rounds(row.get("bye_rounds"))
        role = str(row.get("role") or "").strip().upper()

        total_value += price
        on_bye = cur_rnd in byes
        if on_bye:
            bye_count += 1
        else:
            playing_count += 1
            base_points += proj
            if proj > be:
                price_risers.append(name)

        entry = {"player": name, "projected": proj, "on_bye": on_bye}
        if role == "C" and captain is None:
            captain = entry
        elif role == "VC" and vice_captain is None:
            vice_captain = entry

    # Captain doubles score if playing; otherwise Vice-Captain steps in automatically
    captain_bonus = 0.0
    captain_note = "No Captain selected"
    if captain is not None:
        if not captain["on_bye"]:
            captain_bonus = captain["projected"]
            captain_note = f"C: {captain['player']} (+{captain['projected']:.0f} bonus)"
        elif vice_captain is not None and not vice_captain["on_bye"]:
            captain_bonus = vice_captain["projected"]
            captain_note = f"C ({captain['player']}) ON BYE -> VC {vice_captain['player']} (+{vice_captain['projected']:.0f} bonus)"
        else:
            captain_note = f"⚠️ C ({captain['player']}) ON BYE and no active VC!"
    elif vice_captain is not None and not vice_captain["on_bye"]:
        captain_note = f"VC set ({vice_captain['player']}) — assign a Captain (C) for 2x points"

    return {
        "player_count": playing_count + bye_count,
        "total_value": total_value,
        "cap_remaining": cap - total_value,
        "playing_count": playing_count,
        "bye_count": bye_count,
        "projected_points": round(base_points + captain_bonus, 1),
        "captain_bonus": round(captain_bonus, 1),
        "captain_note": captain_note,
        "position_counts": pos_counts,
        "price_risers_count": len(price_risers),
    }


def evaluate_trade(
    out_player: Dict[str, Any],
    in_price: Any,
    in_projected: Any,
    in_breakeven: Any,
    cap_remaining: int,
) -> Dict[str, Any]:
    """Evaluate a 1-for-1 SuperCoach trade for salary-cap legality and weekly points impact."""
    out_price = max(0, _safe_int(out_player.get("price"), 0))
    out_proj = _safe_float(out_player.get("projected"), 0.0)
    out_be = _safe_float(out_player.get("breakeven"), 0.0)

    new_price = max(0, _safe_int(in_price, 0))
    new_proj = max(0.0, _safe_float(in_projected, 0.0))
    new_be = _safe_float(in_breakeven, 0.0)

    net_cost = new_price - out_price
    new_cap = int(cap_remaining) - net_cost
    return {
        "net_cost": net_cost,
        "new_cap_remaining": new_cap,
        "cap_legal": new_cap >= 0,
        "points_delta": round(new_proj - out_proj, 1),
        "breakeven_delta": round(new_be - out_be, 1),
    }


# ---------------------------------------------------------------------------
# 3. Safe Local JSON Persistence
# ---------------------------------------------------------------------------

def default_workspace_state(*, include_sample_squad: bool = True) -> Dict[str, Any]:
    return {
        "settings": {
            "bankroll": 1000.0,
            "kelly_fraction": 0.10,
            "max_bet_pct": 2.0,
            "max_bet_dollar": 0.0,
            "min_edge_pct": 2.0,
            "current_round": 1,
            "salary_cap": DEFAULT_SALARY_CAP,
        },
        "bets": [],
        "squad": [dict(p) for p in SAMPLE_SC_SQUAD] if include_sample_squad else [],
    }


def load_workspace_state(path: Path = DEFAULT_STATE_FILE) -> Dict[str, Any]:
    """Load persisted NRL betting + SuperCoach state safely, falling back to clean defaults."""
    p = Path(path)
    base = default_workspace_state(include_sample_squad=True)
    if not p.exists():
        return base
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return base
        merged = dict(base)
        if isinstance(raw.get("settings"), dict):
            merged["settings"] = {**base["settings"], **raw["settings"]}
        if isinstance(raw.get("bets"), list):
            merged["bets"] = raw["bets"]
        if isinstance(raw.get("squad"), list):
            merged["squad"] = raw["squad"]
        return merged
    except Exception:
        return base


def save_workspace_state(state: Dict[str, Any], path: Path = DEFAULT_STATE_FILE) -> None:
    """Atomically write workspace state to JSON so crashes never corrupt saved data."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.replace(tmp, p)
