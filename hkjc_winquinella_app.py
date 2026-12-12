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
st.title("HKJC WIN 
