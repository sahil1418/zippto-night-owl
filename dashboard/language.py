"""Turns a plain-English question into the pieces the assistant can compute with.

Pure pattern matching: metric, breakdown, city, store, hours, weeks, group, fee and intent.
"""
import difflib
import re
from collections.abc import Callable
from dataclasses import dataclass

from .data import CITIES  # noqa: F401  (also puts src/ on the path)
from nightowl.formatting import count, inr, money, pct


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    fmt: Callable
    words: str            # regex that names it
    low_is_bad: bool
    formula: str


METRICS = [
    Metric("repeat_pct", "Repeat rate", pct, r"repeat|re-?order|come back|came back|returning", True, "buyers with 2+ orders ÷ buyers with 1+"),
    Metric("refund_pct", "Refund rate", pct, r"refund", False, "refunded GMV ÷ GMV, dated by the original order"),
    Metric("within_10_pct", "Delivered within 10 minutes", pct, r"(within|in|under) (10|ten) min", True, "orders delivered in 10 minutes or less ÷ orders"),
    Metric("on_time_pct", "On-time rate", pct, r"on[- ]?time|late deliver|punctual|\bsla\b|promised|delays?\b|\btard\w*|\bslow\w*|how (fast|quick)", True,
           "orders within promised minutes ÷ orders (15 min at night, 10 by day)"),
    Metric("net_gmv", "Net GMV", money, r"net (gmv|sales|revenue)", True, "GMV − refunds"),
    Metric("unit_margin", "Contribution per order before store cost", inr,
           r"(before|without|excluding) (the )?(store|fixed)|variable (margin|contribution|cm)", True, "(net revenue − rider − packaging) ÷ orders"),
    Metric("cm_per_order", "Contribution per order", inr,
           r"(margin|cm|contribution|profit\w*|loss|lose|losing|money|earn\w*|make)\b.*\b(per|each|every|on an|on each) (night |day )?(order|delivery)"
           r"|per[- ]order|unit economics|margins?\b|\bcm\b", True, "(net revenue − rider − packaging − store cost) ÷ orders"),
    Metric("cm", "Total contribution", money,
           r"\bloses?\b|losing|\blost\b|losses|\bloss\b|profit\w*|contribution|\bmoney\b|\bburn\w*|bleed\w*|unprofitable|\bearn\w*|\bmakes?\b", True,
           "net revenue − rider − packaging − store cost, summed"),
    Metric("aov", "Average order value", inr, r"\baov\b|average (order|basket)|basket|order value|order size|ticket size", True, "GMV ÷ orders"),
    Metric("store_cost", "Store cost", money, r"store costs?|fixed costs?|shift costs?", False, "₹2,300 per enabled store per night"),
    Metric("discount", "Discounts", money, r"discounts?|promo codes?|coupons?", False, "sum of recorded discounts"),
    Metric("fee", "Delivery fees collected", money, r"fees? (collected|earned|revenue|income)|delivery fee revenue", True, "sum of delivery fees"),
    Metric("rider", "Rider cost", money, r"rider costs?|rider spend", False, "rider rate for the hour × orders"),
    Metric("gmv", "GMV", money, r"\bgmv\b|\bsales\b|gross|turnover|revenue", True, "basket value before discounts, summed"),
    Metric("buyers", "Buyers", count, r"\bbuyers?\b|how many (customers|users|people)|unique customers", True, "distinct customers with an order"),
    Metric("orders", "Orders", count, r"\borders?\b|volume|deliver(y|ies)|demand|busiest|busy|quiet\w*", True, "cleaned, delivered orders"),
]
BY = {m.key: m for m in METRICS}

DIMS = {
    "store_id": (r"\bstores?\b|dark stores?|outlets?", "Store"),
    "hr": (r"\bhours?\b|hourly|time of (day|night)|what time|which time", "Hour"),
    "week": (r"\bweeks?\b|weekly|over time|trend\w*", "Week"),
    "arm": (r"\bgroups?\b|\barms?\b|by (assignment|experiment)|(free|treatment) (and|vs|versus|or) (paid|control)|(paid|control) (and|vs|versus|or) (free|treatment)", "Group"),
    "city": (r"\bcity\b|\bcities\b|location|region|market", "City"),
}
ALIASES = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru", "mumbai": "Mumbai", "bombay": "Mumbai",
           "gurugram": "Gurugram", "gurgaon": "Gurugram", "ggn": "Gurugram", "hyderabad": "Hyderabad", "hyd": "Hyderabad"}
ELSEWHERE = (r"\b(delhi|noida|pune|chennai|kolkata|calcutta|ahmedabad|jaipur|lucknow|prayagraj|allahabad|kochi|indore|surat|chandigarh|goa|"
             r"nagpur|bhopal|patna|nashik|thane|navi mumbai|faridabad|ghaziabad|mysuru|mysore|mangaluru|mangalore|coimbatore|madurai|vizag|visakhapatnam|vijayawada|"
             r"warangal|secunderabad|bhubaneswar|ranchi|raipur|guwahati|dehradun|amritsar|ludhiana|agra|varanasi|kanpur|meerut|vadodara|rajkot|jodhpur|udaipur|"
             r"kota|gwalior|jabalpur|trivandrum|thiruvananthapuram|karnataka|maharashtra|telangana|haryana|punjab|kerala|gujarat|tamil nadu|"
             r"dubai|singapore|london|new york)\b")
NOT_PLACES = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december", "monday", "tuesday",
              "wednesday", "thursday", "friday", "saturday", "sunday", "night", "day", "week", "weeks", "zippto", "free", "paid", "control", "india", "all", "both", "total", "each", "every", "the"}
OUT_OF_DATA = [
    (r"competitor|blinkit|zepto|instamart|swiggy|zomato|dunzo|market share", "competitors"),
    (r"weather|\brain|temperature|festival|diwali", "weather or festivals"),
    (r"\b(products?|categor\w+|skus?|items?|groceries|snacks|milk)\b", "products or categories"),
    (r"\b(age|gender|income|demographic\w*|phone|email|names|address\w*)\b", "personal details of customers"),
    (r"which riders?|(best|worst|slowest|fastest) riders?|rider (rating|name|perform\w*)", "individual riders"),
    (r"which customers?|customer ids?|list (of )?(customers|users)|C\d{6}", "individual customers; only aggregates are published"),
    (r"salar(y|ies)|headcount|stock price|\bipo\b|funding|valuation", "company finances outside deliveries"),
]
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "first": 1, "opening": 1, "last": 8, "final": 8}

# Order matters: the first match wins, so specific intents sit above general ones.
INTENTS = [(name, re.compile(rx)) for name, rx in [
    ("help", r"^(hi|hello|hey|help|thanks|thank you)\b|what can (you|i) (do|ask)|how do(es)? (this|you) work"),
    ("definition", r"what (does|is|do you mean by) .*(mean|definition)|\bdefine\b|how (is|are|was|do you|did you) .*(calculat|defin|measur|comput)\w*|formula|what counts as"),
    ("daytime", r"cannibal|(order|buy|spend)\w* (more|less|extra) (by|in the|during the|during) day|day(time)? orders? (instead|displac|replac|shift)"
                r"|(steal|displac|replac|eat)\w* .*day|halo|spill ?over|shift\w* .*day"),
    ("stores", r"which stores?.*(investigat|look|worry|watch|fix|clos|shut|attention|problem|focus|review)|stores? .*(investigat|concern|attention)|(clos|shut|consolidat|merg)\w*.*which stores?"),
    ("late", r"(clos|shut|stop|end|reduc|cut|shorten)\w* .*(\d ?am\b|earl|\bhours)|shorter (shift|hours)|operating hours"),
    ("consolidate", r"consolidat|\bmerg\w+|(halv|cut|reduc|clos|shut|run|keep|with|only)\w*.*\b(one|two|three|half|\d) (of the |of its )?(night |dark )?stores?|fewer (night )?stores"
                    r"|(clos|shut|stop|exit|end|kill)\w* (down )?(night )?(service |delivery )?(in |at )?(hyderabad|hyd|gurugram|gurgaon|mumbai|bombay|bengaluru|bangalore|everything|everywhere)"
                    r"|(clos|shut|stop|exit|end|kill)\w* (down )?(the )?night (delivery|service|shift)"),
    ("breakeven", r"break[- ]?even|(how many|what) orders.*(need|require|profit)|(need|require)\w* .*(profitable|cover)|(be|become) profitable"),
    ("fee", r"(charg|fee|pric)\w*.*(₹|\d)|₹\d+ .*(fee|charg|deliver)|what (if|happens).*(fee|charg|free|waiver|promo\w*)|(remov|stop|end|restor|drop|scrap|cancel)\w*.*(free|waiver|promo\w*|fee)"
            r"|free (delivery )?for (everyone|all)"),
    ("waiver_cost", r"(lose|lost|cost|wast|burn|spen[dt])\w*.*(because of|due to|from|on|through|by|with) .*(free|waiver|promo\w*|experiment)|cost of (the )?(free|waiver|promo\w*)"
                    r"|(free delivery|waiver|promo\w*).*(cost|worth|pay|profitable|roi|los(e|ing))|\broi\b"),
    ("novelty", r"novelty|\bfad(e|ed|es|ing)\b|wear\w* off|(lift|effect).*(week|over time|last|trend|fall|drop|declin|decay)|week.*(lift|effect)|(still|continue) (work|have an effect)"),
    ("habit", r"habit|lasting|sticky|stick(ing)? around|retention|retain|loyal|long[- ]term"),
    ("conversion", r"conver(t|sion|ted)|new (buyers|customers|users)|attract"),
    ("lift", r"\blift\b|uplift|treatment effect|experiment (result|work|show|find|conclude)|(did|does|is|was) (the )?(experiment|promotion|promo|free delivery|waiver|offer|campaign).*"
             r"(work|increas|help|effective|success|rais|boost|significant)|a/b|statistical\w* significan|p[- ]?value|confidence interval"),
    ("randomisation", r"random\w*|balanced? (check|group|arm)|sample ratio|\bsrm\b|fair (test|experiment)|trust the (experiment|test)|bias(ed)?"),
    ("forecast", r"forecast|predict\w*|next (month|four weeks|4 weeks|week|quarter)|expect\w*|future|coming weeks|projection"),
    ("recommend", r"recommend\w*|what should (we|zippto|i|the cfo|management)|should (we|zippto|the cfo) |advice|decision|who is right|cfo or growth|growth or cfo|settle"
                  r"|summar(y|ise|ize)|key (finding|takeaway|insight)s?|\bexpan(d|sion)"),
    ("quality", r"duplicat\w*|\butc\b|timestamps?|clean(ed|ing)|test orders|raw rows|data quality|cancel+ed"),
    ("why", r"\bwhy (is|are|do|does|did)?|reason|what (drives|causes|explains)|driver"),
]]


def intent(q):
    return next((name for name, rx in INTENTS if rx.search(q)), "")


def clean(q):
    q = q.lower().replace("’", "'").replace("–", "-").replace("—", "-")
    q = re.sub(r"(\brs\.?|\binr|₹)\s*(?=\d)", "₹", q)
    q = re.sub(r"[^\w\s₹%.\-'?&/:]", " ", q)
    vocab = ["bengaluru", "bangalore", "mumbai", "gurugram", "gurgaon", "hyderabad", "conversion", "contribution", "forecast", "profitability"]

    def fix(w):
        core = w.strip("?.,':")
        if len(core) >= 6 and core not in vocab:
            hit = difflib.get_close_matches(core, vocab, 1, .82)
            if hit and core[:5] != hit[0][:5] or (hit and hit[0] in ALIASES):
                return w.replace(core, hit[0])
        return w
    return " ".join(fix(w) for w in q.split())


def cities(q):
    hits = sorted((m.start(), ALIASES[a]) for a in ALIASES for m in re.finditer(rf"\b{a}\b", q))
    return tuple(dict.fromkeys(c for _, c in hits))


def unknown_place(question):
    """A capitalised name after in, at, from or for that is not one of the four cities, such as 'in Shimla'."""
    for w in re.findall(r"\b(?:in|at|from|for|near)\s+([A-Z][a-z]{2,})\b", question):
        if w.lower() not in NOT_PLACES and not cities(clean(w)):
            return w
    return ""


def weeks(q):
    n = r"([1-8]|one|two|three|four|five|six|seven|eight)"

    def val(s):
        return int(s) if s.isdigit() else WORDS[s]
    if m := re.search(rf"\b(first|last|final|opening) {n} weeks\b", q):
        k = val(m[2])
        return (1, k) if m[1] in ("first", "opening") else (9 - k, 8)
    if m := re.search(rf"\bweeks? {n}\s*(?:-|to|through|and|until)\s*(?:week )?{n}\b", q):
        return tuple(sorted((val(m[1]), val(m[2]))))
    if m := re.search(rf"\bweek[- ]?{n}\b|\bw([1-8])\b", q):
        return (val(m[1] or m[2]),) * 2
    if m := re.search(r"\b(first|opening|last|final) week\b", q):
        return (WORDS[m[1]],) * 2
    return None


def hours(q):
    def h(n, ap):
        return int(n) % 12 + (12 if ap == "pm" else 0)
    if m := re.search(r"\b(\d{1,2})\s*(am|pm)?\s*(?:-|to|and)\s*(\d{1,2})\s*(am|pm)\b", q):
        a, b = h(m[1], m[2] or m[4]), h(m[3], m[4])
        return tuple(range(a, b)) if a < b else None
    if m := re.search(r"\b(\d{1,2})\s*(am|pm)\b", q):
        return (h(m[1], m[2]),)
    if m := re.search(r"\b([01]\d|2[0-3]):00\b", q):
        return (int(m[1]),)
    return None


def band(q):
    for w, b in [(r"morning", "Morning 04-12"), (r"afternoon", "Afternoon 12-16"), (r"late[- ]evening", "Late 20-24"), (r"evening", "Evening 16-20")]:
        if re.search(w, q):
            return b
    if re.search(r"all (hours|day)|24[- ]?h|overall business|day and night|night and day combined", q) and "compar" not in q:
        return "All hours"
    night, day = re.search(r"\bnight\w*|midnight", q), re.search(r"\bday\b|\bdays\b|day-?time", q)
    if night and day:
        return "both"
    return "Night 00-04" if night else "Day 04-24" if day else None


def arms(q):
    who = r"(group|arm|customers|users|buyers|orders)"
    f = re.search(rf"free[- ]delivery {who}|\b(free|treated|treatment|waived) {who}", q)
    p = re.search(rf"\b(control|paid|paying)( delivery)? {who}|\bcontrol\b", q)
    return ("free_delivery",) if f and not p else ("control",) if p and not f else None


def fee(q):
    m = re.search(r"₹(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:rupees?|rs\b|inr)"
                  r"|(?:fee|charge|charging|price)\D{0,18}?(\d+(?:\.\d+)?)\b(?!\s*(?:%|stores?|weeks?|percent|am|pm))", q)
    return float(next(g for g in m.groups() if g)) if m else None


def rank(q):
    for word, rx in [("worst", r"worst|weakest|poorest"), ("best", r"best|strongest"), ("low", r"lowest|least|fewest|smallest|minimum|bottom|quietest"),
                     ("high", r"most|highest|largest|biggest|greatest|maximum|top|busiest|more")]:
        if re.search(rf"\b({rx})\b", q):
            return word
    return ""


def metric(q):
    return next((m.key for m in METRICS if re.search(m.words, q)), "")


def dims(q):
    return [d for d, (rx, _) in DIMS.items() if re.search(rx, q)]
