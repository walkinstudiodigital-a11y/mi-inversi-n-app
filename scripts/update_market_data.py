import json, datetime, urllib.request, urllib.parse, os, time

START = int(datetime.datetime(2025, 6, 20, tzinfo=datetime.timezone.utc).timestamp())
END = int((datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)).timestamp())
SYMBOLS = {"VUAA":"VUAA.DE","AAPL":"AAPL","NVDA":"NVDA","TSLA":"TSLA","MSFT":"MSFT","AMZN":"AMZN","GOOGL":"GOOGL","META":"META","AVGO":"AVGO","AMD":"AMD","NFLX":"NFLX","ORCL":"ORCL","COST":"COST","WMT":"WMT","JPM":"JPM","V":"V","MA":"MA","LLY":"LLY","NVO":"NVO","CRM":"CRM","ADBE":"ADBE","INTC":"INTC","QCOM":"QCOM","DIS":"DIS","UBER":"UBER","SPOT":"SPOT","KO":"KO","PEP":"PEP","BABA":"BABA","SONY":"SONY","SAP":"SAP.DE"}

def get_json(url):
    req=urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 MiInversion/1.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8"))


# Twelve Data is the primary source for US-listed equities. The free Basic plan
# allows 800 credits/day; one daily bar per symbol costs one credit.
TD_SYMBOLS=[t for t in SYMBOLS if t not in ("VUAA","SAP")]
def get_twelve_data_rows(api_key, symbols):
    params=urllib.parse.urlencode({"symbol":",".join(symbols),"interval":"1day","start_date":"2025-06-20","order":"ASC","apikey":api_key})
    url="https://api.twelvedata.com/time_series?"+params
    payload=get_json(url)
    result={}
    if isinstance(payload,dict) and "values" in payload:
        payload={payload.get("meta",{}).get("symbol",symbols[0]):payload}
    for ticker in symbols:
        item=payload.get(ticker) or payload.get(SYMBOLS[ticker]) or {}
        if not isinstance(item,dict) or item.get("status")=="error" or "values" not in item:
            raise RuntimeError(f"Twelve Data no devolvió datos para {ticker}: {item.get('message','respuesta vacía') if isinstance(item,dict) else 'respuesta inválida'}")
        result[ticker]=[{"date":v["datetime"][:10],"close":float(v["close"]),"adjClose":float(v["close"])} for v in reversed(item["values"]) if v.get("close") not in (None,"")]
    return result

def get_stooq_rows(symbol):
    stooq_symbol=symbol.lower()
    url=f"https://stooq.com/q/d/l/?s={urllib.parse.quote(stooq_symbol)}&d1=20250620&d2={datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d')}&i=d"
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 MiInversion/1.0"})
    try:
        with urllib.request.urlopen(req,timeout=25) as r:
            lines=r.read().decode("utf-8").strip().splitlines()
        if len(lines)<2 or not lines[0].lower().startswith("date,"): return []
        rows=[]
        for line in lines[1:]:
            cols=line.split(",")
            if len(cols)>=5 and cols[4] not in ("","N/D"):
                rows.append({"date":cols[0],"close":float(cols[4]),"adjClose":float(cols[4])})
        return rows
    except Exception as e:
        print("Stooq fallback unavailable for",symbol,":",e)
        return []

out={"updatedAt":datetime.datetime.now(datetime.timezone.utc).isoformat(),"currency":"EUR","assets":{},"fx":{}}
for ticker,symbol in SYMBOLS.items():
    query=f"/v8/finance/chart/{urllib.parse.quote(symbol)}?period1={START}&period2={END}&interval=1d&events=div%2Csplits&includeAdjustedClose=true&_={time.time_ns()}"
    raw=None
    errors=[]
    # Try both public Yahoo chart hosts and keep the freshest daily response.
    for host in ("query2.finance.yahoo.com","query1.finance.yahoo.com"):
        try:
            payload=get_json("https://"+host+query)
            results=(payload.get("chart") or {}).get("result") or []
            if results:
                candidate=results[0]
                candidate_dates=candidate.get("timestamp") or []
                if raw is None or (candidate_dates and candidate_dates[-1] > (raw.get("timestamp") or [0])[-1]):
                    raw=candidate
        except Exception as e:
            errors.append(f"{host}: {e}")
    if raw is None:
        raise RuntimeError(f"No se pudo descargar {ticker}: {'; '.join(errors)}")
    q=raw["indicators"]["quote"][0]
    adj=raw["indicators"].get("adjclose",[{}])[0].get("adjclose",[])
    rows=[]
    for i,ts in enumerate(raw.get("timestamp",[])):
        close=(q.get("close") or [None]*len(raw["timestamp"]))[i]
        if close is None: continue
        rows.append({"date":datetime.datetime.fromtimestamp(ts,datetime.timezone.utc).date().isoformat(),"close":close,"adjClose":(adj[i] if i<len(adj) else close)})
    events=raw.get("events",{})
    stooq_rows=get_stooq_rows(symbol)
    if stooq_rows and (not rows or stooq_rows[-1]["date"]>rows[-1]["date"]):
        merged={x["date"]:x for x in rows}
        merged.update({x["date"]:x for x in stooq_rows})
        rows=[merged[d] for d in sorted(merged)]
        print("Used newer Stooq close for",ticker,rows[-1]["date"])
    if ticker not in ("VUAA","SAP"):
        # Merge Market History's consolidated close into the full Yahoo history.
        # The free preview has a 30-second per-IP limit and returns the newest 100 days.
        mh_url=f"https://getmarkethistory.com/api/v1/bars/stocks/us/{urllib.parse.quote(ticker)}/1d?format=jsonl"
        req=urllib.request.Request(mh_url,headers={"User-Agent":"Mozilla/5.0 MiInversion/1.0","Accept":"application/x-ndjson"})
        try:
            with urllib.request.urlopen(req,timeout=40) as response:
                lines=response.read().decode("utf-8").strip().splitlines()
            mh_rows=[]
            for line in lines:
                if not line.strip(): continue
                bar=json.loads(line)
                stamp=bar.get("timestamp")
                close=bar.get("close")
                if stamp and close is not None:
                    mh_rows.append({"date":stamp[:10],"close":float(close),"adjClose":float(close)})
            if mh_rows:
                merged={x["date"]:x for x in rows}
                for item in mh_rows:
                    previous=merged.get(item["date"],{})
                    merged[item["date"]]={"date":item["date"],"close":item["close"],"adjClose":previous.get("adjClose",item["close"])}
                rows=[merged[d] for d in sorted(merged)]
                print("Market History consolidated close:",ticker,mh_rows[-1]["date"])
            else:
                print("Market History returned no bars for",ticker)
        except Exception as e:
            print("Market History unavailable for",ticker,":",e)
        time.sleep(30.5)
    out["assets"][ticker]={"symbol":symbol,"currency":"EUR" if ticker in ("VUAA","SAP") else "USD","prices":rows,
      "dividends":[{"date":datetime.datetime.fromtimestamp(int(k),datetime.timezone.utc).date().isoformat(),"amount":v["amount"]} for k,v in events.get("dividends",{}).items()],
      "splits":[{"date":datetime.datetime.fromtimestamp(int(k),datetime.timezone.utc).date().isoformat(),"numerator":v["numerator"],"denominator":v["denominator"]} for k,v in events.get("splits",{}).items()]}
    time.sleep(1)
fxurl="https://api.frankfurter.app/2025-06-20.."+datetime.datetime.now(datetime.timezone.utc).date().isoformat()+"?from=EUR&to=USD"
fx=get_json(fxurl)
out["fx"]={d:{"USD":v["USD"]} for d,v in fx.get("rates",{}).items()}
td_key=os.environ.get("TWELVE_DATA_API_KEY","").strip()
if td_key:
    td_rows=get_twelve_data_rows(td_key,TD_SYMBOLS)
    for ticker,rows in td_rows.items():
        if rows:
            out["assets"][ticker]["prices"]=rows
            print("Twelve Data:",ticker,rows[-1]["date"])
else:
    print("TWELVE_DATA_API_KEY not configured; publishing available Yahoo/Stooq data without failing deployment.")
os.makedirs("data",exist_ok=True)
with open("data/market-data.json","w",encoding="utf-8") as f: json.dump(out,f,separators=(",",":"))
print("Updated",sum(len(v["prices"]) for v in out["assets"].values()),"daily price observations")
