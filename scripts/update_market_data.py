import json, datetime, urllib.request, urllib.parse, os, time

START = int(datetime.datetime(2025, 6, 20, tzinfo=datetime.timezone.utc).timestamp())
END = int((datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)).timestamp())
SYMBOLS = {"VUAA":"VUAA.DE","AAPL":"AAPL","NVDA":"NVDA","TSLA":"TSLA","MSFT":"MSFT","AMZN":"AMZN","GOOGL":"GOOGL","META":"META","AVGO":"AVGO","AMD":"AMD","NFLX":"NFLX","ORCL":"ORCL","COST":"COST","WMT":"WMT","JPM":"JPM","V":"V","MA":"MA","LLY":"LLY","NVO":"NVO","CRM":"CRM","ADBE":"ADBE","INTC":"INTC","QCOM":"QCOM","DIS":"DIS","UBER":"UBER","SPOT":"SPOT","KO":"KO","PEP":"PEP","BABA":"BABA","SONY":"SONY","SAP":"SAP.DE"}

def get_json(url):
    req=urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 MiInversion/1.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8"))

out={"updatedAt":datetime.datetime.now(datetime.timezone.utc).isoformat(),"currency":"EUR","assets":{},"fx":{}}
for ticker,symbol in SYMBOLS.items():
    url=f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?period1={START}&period2={END}&interval=1d&events=div%2Csplits&includeAdjustedClose=true&_={time.time_ns()}"
    raw=get_json(url)["chart"]["result"][0]
    q=raw["indicators"]["quote"][0]
    adj=raw["indicators"].get("adjclose",[{}])[0].get("adjclose",[])
    rows=[]
    for i,ts in enumerate(raw.get("timestamp",[])):
        close=(q.get("close") or [None]*len(raw["timestamp"]))[i]
        if close is None: continue
        rows.append({"date":datetime.datetime.fromtimestamp(ts,datetime.timezone.utc).date().isoformat(),"close":close,"adjClose":(adj[i] if i<len(adj) else close)})
    events=raw.get("events",{})
    out["assets"][ticker]={"symbol":symbol,"currency":"EUR" if ticker in ("VUAA","SAP") else "USD","prices":rows,
      "dividends":[{"date":datetime.datetime.fromtimestamp(int(k),datetime.timezone.utc).date().isoformat(),"amount":v["amount"]} for k,v in events.get("dividends",{}).items()],
      "splits":[{"date":datetime.datetime.fromtimestamp(int(k),datetime.timezone.utc).date().isoformat(),"numerator":v["numerator"],"denominator":v["denominator"]} for k,v in events.get("splits",{}).items()]}
    time.sleep(1)
fxurl="https://api.frankfurter.app/2025-06-20.."+datetime.datetime.now(datetime.timezone.utc).date().isoformat()+"?from=EUR&to=USD"
fx=get_json(fxurl)
out["fx"]={d:{"USD":v["USD"]} for d,v in fx.get("rates",{}).items()}
os.makedirs("data",exist_ok=True)
with open("data/market-data.json","w",encoding="utf-8") as f: json.dump(out,f,separators=(",",":"))
print("Updated",sum(len(v["prices"]) for v in out["assets"].values()),"daily price observations")
