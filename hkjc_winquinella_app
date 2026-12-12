import streamlit as st
import requests
import time
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime
from collections import defaultdict
import math

ENDPOINT = "https://info.cld.hkjc.com/graphql/base/"
HEADERS = {
    "Content-Type": "application/json",
    "Origin": "https://bet.hkjc.com",
    "Referer": "https://bet.hkjc.com/",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
}
ODDS_QUERY = "query sp4e_racing_pmPool($date:String$venueCode:String$oddsTypes:[OddsType]$raceNo:Int){raceMeetings(date:$date venueCode:$venueCode){pmPools(oddsTypes:$oddsTypes raceNo:$raceNo){id status sellStatus oddsType lastUpdateTime oddsLastUpdateTime guarantee minTicketCost name_en name_ch leg{number races}cWinSelections{composite name_ch name_en starters}oddsNodes{combString oddsValue hotFavourite oddsDropValue bankerOdds{combString oddsValue}}}}}"

# 簡化版排位表 query（只取馬號與英文名）
CARD_QUERY = """query raceMeetings($date: String, $venueCode: String) {
  raceMeetings(date: $date, venueCode: $venueCode) {
    races {
      no
      runners {
        no
        name_en
      }
    }
  }
}"""

def fetch_odds(race_date, venue, race_no, odds_type):
    variables = {"date": race_date, "venueCode": venue, "oddsTypes": [odds_type], "raceNo": race_no}
    payload = {"operationName": "sp4e_racing_pmPool", "query": ODDS_QUERY, "variables": variables}
    try:
        r = requests.post(ENDPOINT, json=payload, headers=HEADERS, timeout=8)
        data = r.json()
        if "errors" in data or not data.get("data", {}).get("raceMeetings"):
            return None
        pools = data["data"]["raceMeetings"][0].get("pmPools", [])
        for pool in pools:
            if pool.get("oddsType") == odds_type:
                odds = {}
                for node in pool.get("oddsNodes", []):
                    key = node.get("combString")
                    value = node.get("oddsValue")
                    if key and value is not None:
                        odds[key] = float(value)
                return odds
        return None
    except:
        return None

def fetch_horse_names(race_date, venue, race_no):
    variables = {"date": race_date, "venueCode": venue}
    payload = {"query": CARD_QUERY, "variables": variables}
    try:
        r = requests.post(ENDPOINT, json=payload, headers=HEADERS, timeout=8)
        data = r.json()
        meetings = data.get("data", {}).get("raceMeetings", [])
        if not meetings:
            return {}
        for race in meetings[0].get("races", []):
            if race.get("no") == race_no:
                names = {}
                for runner in race.get("runners", []):
                    no = str(runner.get("no")).zfill(2)
                    name_en = runner.get("name_en", "")
                    first_word = name_en.split()[0] if name_en else ""
                    names[no] = first_word
                return names
        return {}
    except:
        return {}

def calculate_scores(history, longshot_divisor=10):
    scores = {}
    late_drifters = set()
    for key, values in history.items():
        if len(values) < 2:
            continue
        probs = [1.0 / v for v in values]
        changes = [probs[j] - probs[j-1] for j in range(1, len(probs))]
        
        start_odds = values[0]
        n = len(changes)
        weighted_sum = 0.0
        weight_total = 0.0
        
        for idx, c in enumerate(changes):
            recency = math.exp((idx - (n - 1)) * 0.3)
            if c > 0:
                base_weight = 1.5 + min(start_odds / longshot_divisor, 3.0)
            else:
                base_weight = 3.0
            w = base_weight * recency
            weighted_sum += c * w
            weight_total += w
            
            if idx >= n - 3 and c < -0.015:
                late_drifters.add(key)
        
        scores[key] = weighted_sum / weight_total if weight_total > 0 else 0
    return scores, late_drifters

st.set_page_config(page_title="HKJC Combined Tracker", layout="wide")
st.title("HKJC WIN + Quinella Combined Tracker")

col1, col2, col3 = st.columns(3)
with col1:
    race_date = st.text_input("Race Date (YYYY-MM-DD)", "2026-12-13")
with col2:
    venue = st.selectbox("Venue", ["ST", "HV"])
with col3:
    race_no = st.number_input("Race No.", 1, 12, 1)

interval = st.slider("Interval (seconds)", 2, 10, 3)
rounds = st.slider("Total rounds", 10, 60, 20)

if st.button("Start Combined Tracking", type="primary"):
    progress = st.progress(0)
    status = st.empty()
    
    # 先抓馬名
    horse_names = fetch_horse_names(race_date, venue, race_no)
    
    win_history = defaultdict(list)
    qin_history = defaultdict(list)
    previous_win = None
    previous_qin = None
    
    for i in range(rounds):
        win_odds = fetch_odds(race_date, venue, race_no, "WIN")
        qin_odds = fetch_odds(race_date, venue, race_no, "QIN")
        now = datetime.now().strftime("%H:%M:%S")
        
        if win_odds:
            for h, v in win_odds.items():
                win_history[h].append(v)
            previous_win = win_odds
        elif previous_win:
            for h, v in previous_win.items():
                win_history[h].append(v)
        
        if qin_odds:
            for c, v in qin_odds.items():
                qin_history[c].append(v)
            previous_qin = qin_odds
        elif previous_qin:
            for c, v in previous_qin.items():
                qin_history[c].append(v)
        
        status.text(f"Round {i+1}/{rounds} — {now}")
        progress.progress(min(1.0, (i + 1) / rounds))
        if i < rounds - 1:
            time.sleep(interval)
    
    win_scores, win_late_drifters = calculate_scores(win_history, 10)
    qin_scores, qin_late_drifters = calculate_scores(qin_history, 20)
    
    win_ranked = sorted(win_scores.items(), key=lambda x: x[1], reverse=True)
    qin_ranked = sorted(qin_scores.items(), key=lambda x: x[1], reverse=True)
    
    def is_clear_leader(ranked):
        if len(ranked) < 2:
            return True
        return ranked[0][1] >= ranked[1][1] * 1.5
    
    def get_name(horse_no):
        return horse_names.get(horse_no, "")
    
    st.subheader("WIN Top Scores")
    for rank, (horse, score) in enumerate(win_ranked[:5], 1):
        name = get_name(horse)
        flag = " ⚠️ Late Drifter" if horse in win_late_drifters else ""
        st.write(f"**{rank}. Horse {horse} {name}** — Score **{score:+.4f}**{flag}")
    
    st.subheader("Quinella Top Scores")
    for rank, (comb, score) in enumerate(qin_ranked[:8], 1):
        parts = comb.split("-")
        names = " / ".join(get_name(p) for p in parts)
        flag = " ⚠️ Late Drifter" if comb in qin_late_drifters else ""
        st.write(f"**{rank}. {comb} ({names})** — Score **{score:+.4f}**{flag}")
    
    st.subheader("Betting Suggestion")
    suggestions = []
    
    if win_ranked and is_clear_leader(win_ranked) and win_ranked[0][0] not in win_late_drifters:
        top_win = win_ranked[0][0]
        top_name = get_name(top_win)
        top_win_score = win_ranked[0][1]
        start_odds = win_history[top_win][0] if win_history[top_win] else 0
        
        related_qin = [comb for comb, sc in qin_ranked[:8] if top_win in comb.split("-") and sc > 0]
        
        if related_qin and top_win_score > 0:
            suggestions.append(f"**較有信心買 WIN {top_win} {top_name}** 或相關連贏 {related_qin[0]}")
            if start_odds >= 8:
                suggestions.append(f"（長馬落飛，初始賠率 {start_odds:.1f}，優先考慮）")
        else:
            suggestions.append(f"WIN {top_win} {top_name} 分數領先，但連贏支持較弱，可小注 WIN")
    
    if qin_ranked and is_clear_leader(qin_ranked):
        top_qin = qin_ranked[0][0]
        horses_in_top = top_qin.split("-")
        win_scores_of_pair = [win_scores.get(h, 0) for h in horses_in_top]
        if max(win_scores_of_pair) < (win_ranked[0][1] * 0.6 if win_ranked else 0):
            names = " / ".join(get_name(h) for h in horses_in_top)
            suggestions.append(f"**偏向 Quinella {top_qin} ({names})**（WIN 分數較分散）")
    
    if not suggestions:
        suggestions.append("分數不夠明顯或有晚期回飛，建議觀望或小注。")
    
    for s in suggestions:
        st.success(s)

st.caption("Data source: HKJC GraphQL (personal use only)")
