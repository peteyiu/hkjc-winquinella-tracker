import streamlit as st
import requests
import time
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

def fetch_odds(race_date, venue, race_no, odds_type):
    variables = {"date": race_date, "venueCode": venue, "oddsTypes": [odds_type], "raceNo": race_no}
    payload = {"operationName": "sp4e_racing_pmPool", "query": ODDS_QUERY, "variables": variables}
    try:
        r = requests.post(ENDPOINT, json=payload, headers=HEADERS, timeout=10)
        data = r.json()
        if "errors" in data or not data.get("data", {}).get("raceMeetings"):
            return None
        pools = data["data"]["raceMeetings"][0].get("pmPools", [])
        for pool in pools:
            if pool.get("oddsType") == odds_type:
                return {node["combString"]: float(node["oddsValue"]) for node in pool.get("oddsNodes", []) if node.get("oddsValue")}
        return None
    except:
        return None

def calculate_scores(history, longshot_divisor=10):
    scores = {}
    late_drifters = set()
    for key, values in history.items():
        if len(values) < 2:
            continue
        probs = [1.0 / max(v, 0.1) for v in values]
        changes = [probs[j] - probs[j-1] for j in range(1, len(probs))]
        start_odds = values[0]
        n = len(changes)
        weighted_sum = 0.0
        weight_total = 0.0
        for idx, c in enumerate(changes):
            recency = math.exp((idx - (n - 1)) * 0.3)
            base_weight = (1.5 + min(start_odds / longshot_divisor, 3.0)) if c > 0 else 3.0
            w = base_weight * recency
            weighted_sum += c * w
            weight_total += w
            if idx >= n - 3 and c < -0.01:
                late_drifters.add(key)
        scores[key] = weighted_sum / weight_total if weight_total else 0
    return scores, late_drifters

st.set_page_config(page_title="HKJC Combined", layout="wide")
st.title("HKJC WIN + Quinella Tracker")

c1, c2, c3 = st.columns(3)
with c1:
    race_date = st.text_input("Date", "2026-12-13")
with c2:
    venue = st.selectbox("Venue", ["ST", "HV"])
with c3:
    race_no = st.number_input("Race", 1, 12, 1)

interval = st.slider("Interval (s)", 2, 10, 3)
rounds = st.slider("Rounds", 10, 40, 15)

if st.button("Start Tracking", type="primary"):
    prog = st.progress(0)
    status = st.empty()
    win_hist = defaultdict(list)
    qin_hist = defaultdict(list)
    prev_w = None
    prev_q = None

    for i in range(rounds):
        w = fetch_odds(race_date, venue, race_no, "WIN")
        q = fetch_odds(race_date, venue, race_no, "QIN")
        if w:
            for k, v in w.items():
                win_hist[k].append(v)
            prev_w = w
        elif prev_w:
            for k, v in prev_w.items():
                win_hist[k].append(v)
        if q:
            for k, v in q.items():
                qin_hist[k].append(v)
            prev_q = q
        elif prev_q:
            for k, v in prev_q.items():
                qin_hist[k].append(v)
        status.text(f"Round {i+1}/{rounds}")
        prog.progress(min(1.0, (i+1)/rounds))
        if i < rounds - 1:
            time.sleep(interval)

    win_scores, win_late = calculate_scores(win_hist, 10)
    qin_scores, qin_late = calculate_scores(qin_hist, 20)
    win_ranked = sorted(win_scores.items(), key=lambda x: x[1], reverse=True)
    qin_ranked = sorted(qin_scores.items(), key=lambda x: x[1], reverse=True)

    st.subheader("Latest WIN Odds")
    if prev_w:
        st.json(dict(sorted(prev_w.items())[:12]))

    st.subheader("WIN Top Scores")
    for r, (h, s) in enumerate(win_ranked[:5], 1):
        flag = " ⚠️" if h in win_late else ""
        st.write(f"**{r}. Horse {h}** — {s:+.4f}{flag}")

    st.subheader("Quinella Top Scores")
    for r, (c, s) in enumerate(qin_ranked[:8], 1):
        flag = " ⚠️" if c in qin_late else ""
        st.write(f"**{r}. {c}** — {s:+.4f}{flag}")

    st.subheader("Suggestion")
    if win_ranked and win_ranked[0][1] > 0 and (len(win_ranked) < 2 or win_ranked[0][1] >= win_ranked[1][1] * 1.5):
        top = win_ranked[0][0]
        related = [c for c, sc in qin_ranked[:6] if top in c.replace(",", "-").split("-") and sc > 0]
        if related:
            st.success(f"較有信心：WIN {top} 或連贏 {related[0]}")
        else:
            st.info(f"WIN {top} 領先，可小注")
    elif qin_ranked and qin_ranked[0][1] > 0:
        st.success(f"偏向連贏 {qin_ranked[0][0]}")
    else:
        st.warning("變動不明顯，建議觀望")

st.caption("Personal use only")
