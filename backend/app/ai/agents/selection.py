"""Fail-closed recommendation selection from this turn's verified catalog evidence."""
import json
import math
import re

MAX_CARDS = 5
# Budget text is whitespace-normalized before matching. Optional spaces are
# bounded, so a run of input whitespace cannot cause quadratic backtracking.
_CURRENCY = r"(?:₹ ?|rs\.? ?|inr ?)"
_AMOUNT = r"([0-9][0-9,]*(?:\.[0-9]+)?) ?(k\b)?"
MAX_BUDGET = re.compile(
    r"(?:\b(?:under|below|up to|less than|maximum|max|budget(?: of| is)?|within) ?[:=]? ?"
    + _CURRENCY + r"?|" + _CURRENCY + r")" + _AMOUNT, re.I
)
BARE_BUDGET = re.compile(_AMOUNT, re.I)
STOP = set("i me my we you a an the to for of in at on is are am want need looking look find show give suggest recommend best good top some any product products items stuff something options please would like with under below up less than maximum max budget within rs inr rupees cheap affordable price prices compare which what how much about more other ones one it them those these available stock only quality buy purchase can could tell do have".split())
ALIASES = {"mice":"mouse","mouse":"mouse","headphones":"headphone","earphones":"earphone","earbuds":"earbud","routers":"router","keyboards":"keyboard","laptops":"laptop","chargers":"charger","monitors":"monitor","speakers":"speaker","cables":"cable","watches":"watch","smartwatches":"smartwatch","cookware":"kitchen","cooking":"kitchen","kitchens":"kitchen"}
# Distinct explicit product/topic nouns; all requested nouns matter unless comparison asks for alternatives.
TOPICS=set("kitchen cookware cooking refrigerator fridge mixer blender stove cookware pan kettle toaster clothes clothing dress shoes groceries grocery book furniture sofa bed toy camera mouse keyboard headphone earphone earbud speaker router extender charger cable monitor laptop webcam ssd storage gaming smartwatch watch networking printer microphone tablet phone smartphone powerbank adapter backpack bulb lighting".split())
RELATED={"headphone":{"headphone","earphone","earbud","headset"},"earphone":{"earphone","earbud","headphone","neckband","headset"},"earbud":{"earbud","earphone","headphone"},"gaming":{"gaming","game","rgb"},"kitchen":{"kitchen","cookware","cooking"},"smartwatch":{"smartwatch","watch"},"router":{"router"}}

def words(text):
    tokens=re.findall(r"[a-z][a-z0-9]*",str(text).casefold())
    return {ALIASES.get(x,x[:-1] if len(x)>4 and x.endswith("s") and not x.endswith("ss") else x) for x in tokens if x not in STOP and not re.fullmatch(r"k",x)}

def prior_user_text(history):
    for step in reversed(history or []):
        if step.get("type")=="user_input":
            for item in step.get("content",[]):
                if item.get("type")=="text" and isinstance(item.get("text"),str):
                    yield item["text"]

def budget_of(message,history=()):
    for source in [message,*prior_user_text(history)]:
        source = " ".join(source.split())
        match = MAX_BUDGET.search(source) or BARE_BUDGET.fullmatch(source)
        if match:
            try:
                result=float(match.group(1).replace(",",""))*(1000 if match.group(2) else 1)
                if math.isfinite(result) and result>=0:return result
            except ValueError:pass
    return None

def focus_of(message,history=()):
    current=words(message)
    # Preserve explicit topic on short follow-ups ("under 1000", "cheaper", "more").
    if current & TOPICS:return current | ({"__alternatives__"} if re.search(r"\b(compare|or|versus|vs)\b",message,re.I) else set())
    if not current or current <= {"cheaper","expensive","cheapest","cheaper","similar","another","different","instead","yes","no","okay","ok","actually","alternative"}:
        for text in prior_user_text(history):
            if words(text):return words(text)
    return current

def relevant(row,focus):
    text=" ".join(str(row.get(k) or "") for k in ("name","description","category","brand","sku"))
    corpus=words(text)
    explicit=focus & TOPICS
    if explicit:
        # Gaming is an adjective when a product type is specified.
        if len(explicit)>1:explicit=explicit-{"gaming"}
        matches=[bool(corpus & RELATED.get(t,{t})) for t in explicit]
        return any(matches) if "__alternatives__" in focus else all(matches)
    # Natural phrasing can be ambiguous: require at least one meaningful match when provided.
    return not focus or bool(focus & corpus)

def catalog_rows(result):
    value=getattr(result,"structuredContent",None)
    if isinstance(value,dict) and "result" in value:value=value["result"]
    if isinstance(value,dict):value=[value]
    if not isinstance(value,list):return []
    return [r for r in value if isinstance(r,dict) and type(r.get("id")) is int and r.get("name") and isinstance(r.get("price"),(int,float))]

def clean_text(value,limit):
    if not isinstance(value,str):return ""
    value=value.strip().split("Catalog results from shopping.db:",1)[0].strip()
    return value[:limit]

def select(raw, candidates, focus, budget, searched):
    """Model selects IDs explicitly; never blindly forward all MCP results."""
    raw=(raw or "").strip()
    if raw.startswith("```"):
        raw=re.sub(r"^\x60{3}(?:json)?\s*|\s*\x60{3}$","",raw,flags=re.I)
    try:obj=json.loads(raw)
    except (ValueError,TypeError):
        # Plain-text fallback is allowed for short conversational responses only.
        # Never display a raw catalog listing, invalid JSON, or ungrounded product cards.
        plain=clean_text(raw,1000)
        if searched:
            return ("I could not produce a verified recommendation for that request. Try narrowing your search.",[])
        return (plain if plain and not plain.startswith(("{","[")) else "Could you clarify what you are looking for?",[])
    if not isinstance(obj,dict):return ("Could you clarify what you are looking for?",[])
    summary=clean_text(obj.get("message"),800)
    chosen=[]
    ids=set()
    requested=obj.get("recommendations")
    for item in requested if isinstance(requested,list) else []:
        if not isinstance(item,dict) or type(item.get("product_id")) is not int:continue
        pid=item["product_id"];row=candidates.get(pid)
        if pid in ids or not row or not relevant(row,focus):continue
        if budget is not None and row["price"]>budget:continue
        if row.get("stock",0)<=0:continue
        reason=clean_text(item.get("reason"),420)
        if not reason:reason=clean_text(row.get("description"),240) or "Matches your catalog search."
        ids.add(pid);chosen.append({**row,"reason":reason})
        if len(chosen)>=MAX_CARDS:break
    if searched and not chosen:
        if any(relevant(row,focus) and row.get("stock",0)>0 and (budget is None or row["price"]<=budget) for row in candidates.values()):
            return ("I found possible catalog matches, but couldn't verify a recommendation. Please refine your request.",[])
        return ("I couldn't find matching products in our catalog within your requirements. Would you like to try another category or budget?",[])
    return (summary or ("Here are relevant products from our catalog." if chosen else "How can I help with your shopping?"),chosen)
