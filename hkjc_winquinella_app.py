import streamlit as st
import requests
import time
from datetime import datetime
from collections import defaultdict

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
        if "errors" in data:
            return None, f"Error: {data['errors'][0].get('message')}"
        meetings = data.get("data", {}).get("raceMeetings")
        if not meetings:
            return None, "No raceMeetings"
        pools = meetings[0].get("pmPools", [])
        for pool in pools:
            if pool.get("oddsType") == odds_type:
                odds = {node["combString"]: float(node["oddsValue"]) for node in pool.get("oddsNodes", []) if node.get("oddsValue")}
                return odds, f"OK — {len(odds)} items, updated {pool.get('lastUpdateTime')}"
        return None, "Pool not found"
    except Exception as e:
        return None, str(e)

st.set_page_config(page_title="HKJC Debug", layout="wide")
st.title("HKJC Debug — Check Data")

col1, col2, col3 = st.columns(3)
with col1:
    race_date = st.text_input("Date", "2026-12-13")
with col2:
    venue = st.selectbox("Venue", ["ST", "HV"])
with col3:
    race_no = st.number_input("Race", 1, 12, 1)

if st.button("Fetch Once"):
    st.subheader("WIN")
    win, msg = fetch_odds(race_date, venue, race_no, "WIN")
    st.write(msg)
    if win:
        st.json(dict(sorted(win.items())[:10]))

    st.subheader("Quinella")
    qin, msg = fetch_odds(race_date, venue, race_no, "QIN")
    st.write(msg)
    if qin:
        st.json(dict(list(qin.items())[:10]))
