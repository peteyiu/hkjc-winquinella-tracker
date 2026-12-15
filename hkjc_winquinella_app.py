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
ODDS_QUERY = """
query sp4e_racing_pmPool($date:String$venueCode:String$oddsTypes:[OddsType]$raceNo:Int){
  raceMeetings(date:$date venueCode:$venueCode){
    pmPools(oddsTypes:$oddsTypes raceNo:$raceNo){
      id status sellStatus oddsType lastUpdateTime oddsLastUpdateTime guarantee minTicketCost name_en name_ch 
      leg{number races}
      cWinSelections{composite name_ch name_en starters}
      oddsNodes{combString oddsValue hotFavourite oddsDropValue bankerOdds{combString oddsValue}}
    }
  }
}
"""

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
    except Exception:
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

def parse_tips(tip_text: str) -> set:
    """Parse tip text into a set of horse number strings."""
    tipped = set()
    if not tip_text:
        return tipped
    for line in tip_text.splitlines():
        line = line.strip()
        if not line:
            continue
        # Support "R1: 2,9,10,4" or just "2,9,10,4"
        if ":" in line:
            nums = line.split(":", 1)[-1]
        else:
            nums = line
        for n in nums.replace(" ", "").split(","):
            n = n.strip().rstrip("*")  # ignore asterisk marks
            if n.isdigit():
                tipped.add(n)
    return tipped

def boost_scores(scores: dict, tipped_set: set, factor: float) -> dict:
    """Boost scores for combos involving tipped horses. Stronger boost if both horses are tipped."""
    if not tipped_set or factor <= 1.0:
        return scores
    boosted = {}
    for key, score in scores.items():
        horses = key.replace(",", "-").split("-")
        matches = sum(1 for h in horses if h in tipped_set)
        if matches:
            boosted[key] = score * (factor ** matches)
        else:
            boosted[key] = score
    return boosted

# ==================== UI ====================
st.set_page_config(page_title="HKJC WIN + Quinella Tracker", layout="wide")
st.title("HKJC WIN + Quinella Tracker")
st.caption("Tracks live odds movement (steamers/drifters) + optional trainer tip boost")

# Sidebar: Tracking parameters + Tips
with st.sidebar:
    st.header("Tracking Settings")
    race_date = st.text_input("Date (YYYY-MM-DD)", "2026-12-13")
    venue = st.selectbox("Venue", ["ST", "HV"])
    race_no = st.number_input("Race No.", 1, 12, 1)
    interval = st.slider("Polling interval (seconds)", 2, 15, 3)
    rounds = st.slider("Number of rounds", 5, 60, 15)

    st.divider()
    st.header("Trainer Tips (optional)")
    tip_text = st.text_area(
        "Paste tips (horse numbers)",
        value="R1: 2,9,10,4\nR5: 1,3,2,8\nR6: 6,5,11,9\nR7: 1,13,8,5\nR9: 6,14,3,2,5",
        height=180,
        help="One race per line is fine, e.g. 'R5: 1,3,2,8' or just a list of numbers. Asterisks are ignored."
    )
    tip_boost = st.slider("Tip boost multiplier", 1.0, 3.0, 1.6, 0.1)
    st.caption("Higher = tips have more influence. 1.0 = no boost.")

# Main area
if st.button("Start Tracking", type="primary"):
    tipped_horses = parse_tips(tip_text)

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

        status.text(f"Round {i+1}/{rounds}  •  Tips loaded: {len(tipped_horses)} horses")
        prog.progress(min(1.0, (i + 1) / rounds))
        if i < rounds - 1:
            time.sleep(interval)

    # Calculate raw scores
    win_scores, win_late = calculate_scores(win_hist, longshot_divisor=10)
    qin_scores, qin_late = calculate_scores(qin_hist, longshot_divisor=20)

    # Apply tip boost
    if tipped_horses and tip_boost > 1.0:
        win_scores = boost_scores(win_scores, tipped_horses, tip_boost)
        qin_scores = boost_scores(qin_scores, tipped_horses, tip_boost)

    win_ranked = sorted(win_scores.items(), key=lambda x: x[1], reverse=True)
    qin_ranked = sorted(qin_scores.items(), key=lambda x: x[1], reverse=True)

    # ==================== Results ====================
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Latest WIN Odds")
        if prev_w:
            st.json(dict(sorted(prev_w.items(), key=lambda x: int(x[0]))[:14]))

        st.subheader("WIN Top Scores" + (" (tip-boosted)" if tip_boost > 1.0 and tipped_horses else ""))
        for r, (h, s) in enumerate(win_ranked[:6], 1):
            flags = []
            if h in win_late:
                flags.append("⚠️ late drift")
            if h in tipped_horses:
                flags.append("★ tip")
            flag_str = "  " + " ".join(flags) if flags else ""
            st.write(f"**{r}. Horse {h}** — {s:+.4f}{flag_str}")

    with col2:
        st.subheader("Quinella Top Scores" + (" (tip-boosted)" if tip_boost > 1.0 and tipped_horses else ""))
        for r, (c, s) in enumerate(qin_ranked[:10], 1):
            flags = []
            if c in qin_late:
                flags.append("⚠️ late drift")
            horses = c.replace(",", "-").split("-")
            tip_count = sum(1 for h in horses if h in tipped_horses)
            if tip_count:
                flags.append(f"★ tip×{tip_count}")
            flag_str = "  " + " ".join(flags) if flags else ""
            st.write(f"**{r}. {c}** — {s:+.4f}{flag_str}")

    st.divider()
    st.subheader("Suggestion")
    if win_ranked and win_ranked[0][1] > 0 and (len(win_ranked) < 2 or win_ranked[0][1] >= win_ranked[1][1] * 1.5):
        top = win_ranked[0][0]
        related = [c for c, sc in qin_ranked[:8] if top in c.replace(",", "-").split("-") and sc > 0]
        if related:
            st.success(f"較有信心：WIN {top} 或連贏 {related[0]}")
        else:
            st.info(f"WIN {top} 領先，可小注")
    elif qin_ranked and qin_ranked[0][1] > 0:
        st.success(f"偏向連贏 {qin_ranked[0][0]}")
    else:
        st.warning("變動不明顯，建議觀望")

    if tipped_horses:
        st.info(f"Tip boost active (×{tip_boost}) on {len(tipped_horses)} horses: {', '.join(sorted(tipped_horses, key=int))}")

st.caption("Personal use only. Odds data from HKJC public GraphQL endpoint.")
