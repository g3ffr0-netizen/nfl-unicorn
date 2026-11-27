#!/usr/bin/env python3
"""Apex NRL Betting (0.10x Kelly) + SuperCoach NRL Squad & Round Planner (Streamlit Cloud entry point)."""

from __future__ import annotations

import copy
import re
from datetime import datetime

import pandas as pd
import streamlit as st

import nrl_supercoach_engine as eng


def render_save_widget(default_filename: str, data_content: str, file_extension: str = ".csv") -> None:
    """Universal save/download widget (preserved for backwards compatibility with sibling apps)."""
    st.markdown("---")
    st.subheader("💾 Export & Save Data")
    col1, col2 = st.columns([2, 1])
    with col1:
        f_name = st.text_input("Export File Name", default_filename, key=f"save_name_{default_filename}")
    with col2:
        f_ext = st.selectbox(
            "Format",
            [".csv", ".txt", ".json", ".md", ".py"],
            index=0,
            key=f"save_ext_{default_filename}",
        )
    if f_name.strip() and data_content.strip():
        ext = f_ext if f_ext.startswith(".") else f".{f_ext}"
        clean_name = re.sub(r'[<>:"/\\|?*]', "_", f_name).strip() or "export_data"
        filename = f"{clean_name}{ext}"
        mime_map = {
            ".csv": "text/csv",
            ".txt": "text/plain",
            ".json": "application/json",
            ".md": "text/markdown",
            ".py": "text/x-python",
        }
        st.download_button(
            label=f"📥 Download {filename}",
            data=data_content,
            file_name=filename,
            mime=mime_map.get(ext, "text/plain"),
        )


def _init_state() -> None:
    if "nrl_state" not in st.session_state:
        st.session_state.nrl_state = eng.load_workspace_state()


def _save() -> None:
    try:
        eng.save_workspace_state(st.session_state.nrl_state)
    except OSError:
        pass


def main() -> None:
    st.set_page_config(page_title="NRL Betting + SuperCoach Command Centre", page_icon="🏉", layout="wide")
    _init_state()
    state = st.session_state.nrl_state
    cfg = state["settings"]

    st.title("🏉 NRL Betting & SuperCoach NRL Command Centre")
    st.caption("0.10x Fractional Kelly Staking · Slate P&L Ledger · SuperCoach Salary Cap, Bye & Captain Planner")

    # ------------------------------------------------------------------ Sidebar Controls
    with st.sidebar:
        st.header("Bankroll & Staking")
        bankroll = st.number_input("Bankroll ($)", min_value=10.0, value=float(cfg.get("bankroll", 1000.0)), step=100.0)
        kelly_frac = st.slider("Kelly Multiplier", min_value=0.05, max_value=0.50, value=float(cfg.get("kelly_fraction", 0.10)), step=0.05)
        max_bet_pct = st.slider("Max Bet Cap (% Bankroll)", min_value=0.5, max_value=10.0, value=float(cfg.get("max_bet_pct", 2.0)), step=0.5)
        max_bet_dollar = st.number_input(
            "Optional Dollar Cap ($; 0 = off)",
            min_value=0.0,
            value=float(cfg.get("max_bet_dollar", 0.0)),
            step=10.0,
        )
        min_edge_pct = st.slider("Min EV% Threshold", min_value=0.0, max_value=15.0, value=float(cfg.get("min_edge_pct", 2.0)), step=0.5)

        st.divider()
        st.header("SuperCoach Round")
        current_round = int(st.number_input("Current NRL Round", min_value=1, max_value=27, value=int(cfg.get("current_round", 1)), step=1))
        salary_cap = int(st.number_input("Salary Cap ($)", min_value=1_000_000, max_value=20_000_000, value=int(cfg.get("salary_cap", eng.DEFAULT_SALARY_CAP)), step=100_000))

        new_cfg = {
            "bankroll": float(bankroll),
            "kelly_fraction": float(kelly_frac),
            "max_bet_pct": float(max_bet_pct),
            "max_bet_dollar": float(max_bet_dollar),
            "min_edge_pct": float(min_edge_pct),
            "current_round": current_round,
            "salary_cap": salary_cap,
        }
        if new_cfg != cfg:
            state["settings"] = new_cfg
            _save()

        st.divider()
        if st.button("🧹 Full Reset (Clear Slate & Restore Sample Squad)", use_container_width=True):
            st.session_state.nrl_state = eng.default_workspace_state(include_sample_squad=True)
            _save()
            st.rerun()

    tab_bet, tab_sc = st.tabs(["💰 NRL Betting & Kelly Tracker", "🏆 SuperCoach NRL Planner"])

    # ================================================================== TAB 1: NRL BETTING
    with tab_bet:
        st.subheader(f"Round {current_round} Bet Calculator")
        c1, c2, c3 = st.columns([2, 1.3, 1.7])
        matchup = c1.text_input("Matchup", placeholder="e.g. Panthers vs Storm", key="nrl_matchup")
        market = c2.selectbox("Market Type", eng.MARKET_TYPES, key="nrl_market")
        selection = c3.text_input("Selection", placeholder="e.g. Panthers -3.5 / Cleary ATS", key="nrl_selection")

        d1, d2, d3 = st.columns(3)
        dec_odds = d1.number_input("Decimal Odds", min_value=1.01, max_value=200.0, value=2.10, step=0.05, key="nrl_odds")
        win_prob = d2.number_input("Est. Win Prob (%)", min_value=0.5, max_value=99.5, value=52.0, step=0.5, key="nrl_prob")
        stake_override = d3.number_input("Stake Override ($; 0 = use Kelly)", min_value=0.0, max_value=100_000.0, value=0.0, step=5.0, key="nrl_override")

        calc = eng.calculate_bet_metrics(
            dec_odds,
            win_prob,
            bankroll=bankroll,
            kelly_fraction=kelly_frac,
            max_bet_pct=max_bet_pct,
            max_bet_dollar=max_bet_dollar if max_bet_dollar > 0 else None,
            min_edge_pct=min_edge_pct,
            stake_override=stake_override if stake_override > 0 else None,
        )

        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Implied Prob", f"{calc['implied_prob_pct']:.1f}%", f"Fair ${calc['fair_odds']:.2f}", delta_color="off")
        m2.metric("Edge %", f"{calc['edge_pct']:+.2f}%")
        m3.metric("Expected Value", f"{calc['ev_pct']:+.2f}%")
        cap_note = "CAPPED" if calc["capped"] else f"{calc['rec_stake_pct']:.2f}% bank"
        m4.metric(f"{kelly_frac:.2f}x Kelly Stake", f"${calc['rec_stake']:.2f}", cap_note, delta_color="off")
        m5.metric("Final Bet Stake", f"${calc['final_stake']:.2f}", "Override" if stake_override > 0 else ("+EV" if calc["is_plus_ev"] else "Pass"), delta_color="off")

        if st.button("➕ Add Bet to Round Slate", type="primary"):
            if not matchup.strip() or not selection.strip():
                st.warning("Enter both a Matchup and a Selection before adding to the slate.")
            else:
                state["bets"].append(
                    {
                        "id": f"B{len(state['bets']) + 1}_{datetime.now().strftime('%H%M%S')}",
                        "round": current_round,
                        "matchup": matchup.strip(),
                        "market": market,
                        "selection": selection.strip(),
                        "odds": round(float(dec_odds), 2),
                        "win_prob_pct": round(float(win_prob), 1),
                        "edge_pct": calc["edge_pct"],
                        "ev_pct": calc["ev_pct"],
                        "stake": calc["final_stake"],
                        "status": "Pending",
                    }
                )
                _save()
                st.success(f"Added {selection.strip()} @ ${dec_odds:.2f} (${calc['final_stake']:.2f}) to Round {current_round} slate.")
                st.rerun()

        st.divider()
        st.subheader("Slate Tracker & Profit/Loss")
        bets = state["bets"]
        summary = eng.summarize_bets(bets)

        s1, s2, s3, s4, s5 = st.columns(5)
        s1.metric("Slate Bets", summary["total_bets"], f"{summary['pending_count']} pending", delta_color="off")
        s2.metric("Realized P&L", f"${summary['realized_pnl']:+,.2f}", f"ROI {summary['roi_pct']:+.1f}%", delta_color="off")
        s3.metric("Hit Rate", f"{summary['hit_rate_pct']:.1f}%", f"{summary['won_count']}W-{summary['lost_count']}L-{summary['void_count']}V", delta_color="off")
        s4.metric("Pending Exposure", f"${summary['pending_exposure']:,.2f}")
        s5.metric("Avg Slate EV%", f"{summary['avg_ev_pct']:+.2f}%")

        if bets:
            df_bets = pd.DataFrame(bets)
            df_bets["pnl"] = [eng.settle_bet_pnl(r["stake"], r["odds"], r["status"]) for r in bets]
            st.dataframe(df_bets, use_container_width=True)

            # Quick Status Settlement
            q1, q2, q3 = st.columns([2.5, 1.2, 1.3])
            bet_labels = [f"#{i + 1} R{b['round']} | {b['matchup']} — {b['selection']} @ {b['odds']} (${b['stake']:.2f}) [{b['status']}]" for i, b in enumerate(bets)]
            sel_i = q1.selectbox("Select Bet to Update", range(len(bets)), format_func=lambda i: bet_labels[i])
            new_st = q2.selectbox("New Status", eng.BET_STATUSES, index=eng.BET_STATUSES.index(bets[sel_i]["status"]) if bets[sel_i]["status"] in eng.BET_STATUSES else 0)
            if q3.button("Update Status", use_container_width=True):
                state["bets"][sel_i]["status"] = new_st
                _save()
                st.rerun()

            b_exp, b_clr = st.columns([1.5, 1])
            b_exp.download_button(
                "📥 Export Bet Slate CSV",
                data=df_bets.to_csv(index=False).encode("utf-8"),
                file_name=f"nrl_bet_slate_r{current_round}.csv",
                mime="text/csv",
                use_container_width=True,
            )
            if b_clr.button("🗑️ Clear Bet Slate", use_container_width=True):
                state["bets"] = []
                _save()
                st.rerun()
        else:
            st.info("No bets logged yet — use the calculator above to add your Round plays.")

    # ================================================================== TAB 2: SUPERCOACH NRL
    with tab_sc:
        squad = state["squad"]
        sc_sum = eng.summarize_squad(squad, current_round=current_round, salary_cap=salary_cap)

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Squad Value", f"${sc_sum['total_value']:,}", f"{sc_sum['player_count']} players", delta_color="off")
        k2.metric("Cap Remaining", f"${sc_sum['cap_remaining']:,}", "Legal" if sc_sum["cap_remaining"] >= 0 else "OVER CAP!", delta_color="off")
        k3.metric(f"Proj Round {current_round} Pts", f"{sc_sum['projected_points']:.1f}", sc_sum["captain_note"], delta_color="off")
        k4.metric("Round Bye Coverage", f"{sc_sum['playing_count']} Playing", f"{sc_sum['bye_count']} on bye · {sc_sum['price_risers_count']} risers", delta_color="off")

        pos_str = " · ".join(f"**{p}**: {cnt}" for p, cnt in sc_sum["position_counts"].items())
        st.caption(f"Position Split: {pos_str}")

        st.subheader("Squad Builder & C / VC Editor")
        df_sq = pd.DataFrame(squad) if squad else pd.DataFrame(
            columns=["position", "player", "team", "price", "breakeven", "projected", "bye_rounds", "role"]
        )
        edited_df = st.data_editor(
            df_sq,
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "position": st.column_config.SelectboxColumn("Pos", options=list(eng.SC_POSITIONS), required=True),
                "player": st.column_config.TextColumn("Player", required=True),
                "team": st.column_config.SelectboxColumn("Team", options=list(eng.NRL_TEAMS)),
                "price": st.column_config.NumberColumn("Price ($)", min_value=0, step=10000, format="$%d"),
                "breakeven": st.column_config.NumberColumn("BE", step=1),
                "projected": st.column_config.NumberColumn("Proj", min_value=0, step=1),
                "bye_rounds": st.column_config.TextColumn("Byes (e.g. 12,15)"),
                "role": st.column_config.SelectboxColumn("C/VC", options=["", "C", "VC"]),
            },
            key="sc_squad_editor",
        )

        act1, act2, act3, act4 = st.columns(4)
        if act1.button("💾 Save Squad Changes", type="primary", use_container_width=True):
            cleaned = [r for r in edited_df.fillna("").to_dict(orient="records") if str(r.get("player", "")).strip()]
            state["squad"] = cleaned
            _save()
            st.success(f"Saved {len(cleaned)} players.")
            st.rerun()
        if act2.button("📋 Load Sample Squad", use_container_width=True):
            state["squad"] = copy.deepcopy(eng.SAMPLE_SC_SQUAD)
            _save()
            st.rerun()
        if act3.button("🗑️ Clear Squad", use_container_width=True):
            state["squad"] = []
            _save()
            st.rerun()
        act4.download_button(
            "📥 Export Squad CSV",
            data=edited_df.to_csv(index=False).encode("utf-8"),
            file_name=f"supercoach_nrl_squad_r{current_round}.csv",
            mime="text/csv",
            use_container_width=True,
        )

        # Quick Trade & Captain Planner
        st.divider()
        st.subheader("Quick Trade & Captaincy Planner")
        if squad:
            t1, t2, t3, t4 = st.columns([2, 1.2, 1, 1])
            out_idx = t1.selectbox("Trade Out", range(len(squad)), format_func=lambda i: f"{squad[i]['position']} {squad[i]['player']} (${eng._safe_int(squad[i].get('price')):,}, Proj {squad[i].get('projected', 0)})")
            in_price = t2.number_input("Trade In Price ($)", min_value=150_000, max_value=1_500_000, value=650_000, step=10_000)
            in_proj = t3.number_input("Trade In Proj", min_value=0.0, max_value=150.0, value=72.0, step=1.0)
            in_be = t4.number_input("Trade In BE", min_value=-50.0, max_value=150.0, value=45.0, step=1.0)

            tr = eng.evaluate_trade(squad[out_idx], in_price, in_proj, in_be, sc_sum["cap_remaining"])
            status_txt = "✅ CAP LEGAL" if tr["cap_legal"] else "🛑 OVER SALARY CAP"
            st.info(
                f"**{status_txt}** · Net Cost: `${tr['net_cost']:+,}` · New Bank: `${tr['new_cap_remaining']:,}` · "
                f"Weekly Points Delta: `{tr['points_delta']:+.1f} pts` · Breakeven Shift: `{tr['breakeven_delta']:+.1f}`"
            )


if __name__ == "__main__":
    main()
